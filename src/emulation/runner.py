"""Run real Linux kernel TCP experiments in Mininet with ss -tin polling and pcap capture."""

import argparse
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from mininet.link import TCLink
from mininet.net import Mininet
from mininet.node import OVSBridge

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.emulation.parser import count_pcap_events, enable_bbr, parse_iperf3, parse_ss
from src.emulation.topo import DumbbellTopo
from src.experiments.common import CONFIGS_DIR, write_csv, write_json
from src.experiments.config import load_experiment_config
from src.experiments.run_all import load_flat_yaml
from src.metrics.collector import MetricsCollector

BASE_PORT = 5201


def _chown_to_sudo_user(path: Path) -> None:
    uid = os.environ.get('SUDO_UID')
    gid = os.environ.get('SUDO_GID')
    if uid is None or gid is None or not path.exists():
        return
    owner_uid, owner_gid = int(uid), int(gid)
    os.chown(path, owner_uid, owner_gid)
    if path.is_dir():
        for child in path.rglob('*'):
            os.chown(child, owner_uid, owner_gid)


def _start_capture(switch, interface_name: str, pcap_path: Path, duration_s: int):
    if pcap_path.exists():
        pcap_path.unlink()
    cmd = [
        'tcpdump', '-Z', 'root', '-i', interface_name, '-s', '96',
        '-G', str(duration_s + 2), '-W', '1', '-w', str(pcap_path),
    ]
    return switch.popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _stop_capture(proc) -> None:
    if proc is None:
        return
    try:
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=5)
    except PermissionError:
        # Ubuntu AppArmor confines tcpdump and blocks SIGTERM; wait for -G rotation exit
        proc.wait(timeout=15)


def _poll_socket_stats(host,
                       flow_id: int,
                       target_port: int,
                       start_time: float,
                       stop_event: threading.Event,
                       interval_s: float,
                       output_rows: List[Dict[str, Any]]) -> None:
    while not stop_event.is_set():
        raw = host.cmd('ss -tinH state established')
        elapsed = time.monotonic() - start_time
        for record in parse_ss(raw, elapsed, target_port=target_port):
            record['flow_id'] = flow_id
            output_rows.append(record)
        stop_event.wait(interval_s)


def _start_iperf_servers(receivers: list) -> list:
    server_procs = []
    for index, receiver in enumerate(receivers):
        port = BASE_PORT + index
        server_procs.append(
            receiver.popen(
                ['iperf3', '-s', '-p', str(port), '-1'],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        )
    time.sleep(0.5)
    return server_procs


def _run_iperf_clients(scenario_name: str,
                       senders: list,
                       receivers: list,
                       algos: List[str],
                       duration_s: int,
                       poll_interval_s: float) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    start_time = time.monotonic()
    stop_event = threading.Event()
    poll_threads = []
    client_procs = []
    ss_rows: List[Dict[str, Any]] = []
    flow_outputs: List[Dict[str, Any]] = []

    for index, (sender, receiver) in enumerate(zip(senders, receivers)):
        port = BASE_PORT + index
        thread = threading.Thread(
            target=_poll_socket_stats,
            args=(sender, index, port, start_time, stop_event, poll_interval_s, ss_rows),
            daemon=True,
        )
        thread.start()
        poll_threads.append(thread)

        client_procs.append(
            sender.popen(
                [
                    'iperf3', '-c', receiver.IP(),
                    '-p', str(port),
                    '-t', str(duration_s),
                    '-C', algos[index],
                    '-J',
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        )

    for index, proc in enumerate(client_procs):
        stdout_bytes, stderr_bytes = proc.communicate(timeout=duration_s + 30)
        if proc.returncode != 0:
            error_msg = stderr_bytes.decode('utf-8', errors='replace').strip()
            raise RuntimeError(f'[{scenario_name}] iperf3 flow {index} failed ({proc.returncode}): {error_msg}')
        flow_outputs.append(parse_iperf3(json.loads(stdout_bytes.decode('utf-8'))))

    stop_event.set()
    for thread in poll_threads:
        thread.join(timeout=2.0)

    ss_rows.sort(key=lambda row: (row['flow_id'], row['time_s']))
    return flow_outputs, ss_rows


def _build_summary(scenario_name: str,
                   config: Dict[str, Any],
                   flow_outputs: List[Dict[str, Any]],
                   ss_count: int,
                   pcap_path: Path,
                   skip_pcap: bool) -> Dict[str, Any]:
    delays = config['access_delays_ms']
    flows_summary = [
        {
            'flow_id': index,
            'algo': config['algos'][index],
            'base_rtt_ms': 2.0 * (config['delay_ms'] + delays[index]),
            'throughput_mbps': parsed['throughput_mbps'],
            'goodput_mbps': parsed['goodput_mbps'],
            'retransmits': parsed['retransmits'],
            'avg_rtt_ms': parsed['mean_rtt_ms'],
            'max_snd_cwnd_bytes': parsed['max_snd_cwnd_bytes'],
            'intervals': parsed['intervals'],
        }
        for index, parsed in enumerate(flow_outputs)
    ]

    throughputs = [flow['throughput_mbps'] for flow in flows_summary]
    fairness = MetricsCollector().compute_jains_fairness(throughputs) if len(flows_summary) > 1 else 1.0
    pcap_stats = count_pcap_events(pcap_path) if not skip_pcap else None

    return {
        'scenario': scenario_name,
        'config': config,
        'flows': flows_summary,
        'total_throughput_mbps': sum(throughputs),
        'utilization_pct': (sum(throughputs) / config['bw_mbps']) * 100.0,
        'jains_fairness': fairness,
        'ss_sample_count': ss_count,
        'pcap_file': str(pcap_path.relative_to(PROJECT_ROOT)) if not skip_pcap else None,
        'pcap_stats': pcap_stats,
    }


def run_scenario(name: str,
                 num_flows: int,
                 bw_mbps: float,
                 delay_ms: float,
                 loss_pct: float,
                 queue_pkts: int,
                 duration_s: int,
                 algos: List[str],
                 results_dir: Path,
                 traces_dir: Path,
                 access_delays_ms: Optional[List[float]] = None,
                 poll_interval_s: float = 0.05,
                 skip_pcap: bool = False) -> Dict[str, Any]:
    """Run one Mininet Dumbbell scenario, collect ss/iperf3 metrics, and capture pcap."""
    print(f'Running [{name}] ({duration_s}s, flows={num_flows}, algos={",".join(algos)})...', flush=True)
    topo = DumbbellTopo(
        num_flows=num_flows,
        bw_mbps=bw_mbps,
        delay_ms=delay_ms,
        loss_pct=loss_pct,
        queue_pkts=queue_pkts,
        access_delays_ms=access_delays_ms,
    )
    net = Mininet(topo=topo, link=TCLink, switch=OVSBridge, controller=None, autoSetMacs=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    traces_dir.mkdir(parents=True, exist_ok=True)

    pcap_path = traces_dir / f'{name}.pcap'
    capture_proc = None
    server_procs = []

    net.start()
    try:
        senders = [net.get(f'h{i + 1}') for i in range(num_flows)]
        receivers = [net.get(f'r{i + 1}') for i in range(num_flows)]
        s1 = net.get('s1')
        s2 = net.get('s2')

        # Resolve ARP before measurement so the initial SYN/ACK does not incur ARP delay
        for sender, receiver in zip(senders, receivers):
            sender.cmd(f'ping -c 1 -W 1 {receiver.IP()} >/dev/null 2>&1')

        if not skip_pcap:
            links = s1.connectionsTo(s2)
            bottleneck_intf = links[0][0].name if links else 's1-eth1'
            capture_proc = _start_capture(s1, bottleneck_intf, pcap_path, duration_s)
            time.sleep(0.5)

        server_procs = _start_iperf_servers(receivers)
        flow_outputs, ss_rows = _run_iperf_clients(
            name, senders, receivers, algos, duration_s, poll_interval_s
        )
    finally:
        try:
            _stop_capture(capture_proc)
            for proc in server_procs:
                if proc.poll() is None:
                    proc.terminate()
        finally:
            net.stop()

    write_csv(results_dir / f'{name}_ss.csv', ss_rows)
    scenario_config = {
        'num_flows': num_flows,
        'bw_mbps': bw_mbps,
        'delay_ms': delay_ms,
        'loss_pct': loss_pct,
        'queue_pkts': queue_pkts,
        'duration_s': duration_s,
        'algos': algos,
        'access_delays_ms': access_delays_ms or [0.0] * num_flows,
    }
    summary = _build_summary(name, scenario_config, flow_outputs, len(ss_rows), pcap_path, skip_pcap)
    write_json(results_dir / f'{name}_summary.json', summary)

    print(
        f'[{name}] flows={num_flows} algos={",".join(algos)} '
        f'total_tp={summary["total_throughput_mbps"]:.3f} Mbps '
        f'jain={summary["jains_fairness"]:.4f} ss_samples={len(ss_rows)}'
    )
    for flow in summary['flows']:
        rtt_text = f'{flow["avg_rtt_ms"]:.1f} ms' if flow['avg_rtt_ms'] is not None else 'n/a'
        print(
            f'  flow {flow["flow_id"]} ({flow["algo"]}): tp={flow["throughput_mbps"]:.3f} Mbps, '
            f'gp={flow["goodput_mbps"]:.3f} Mbps, rtt={rtt_text}, retrans={flow["retransmits"]}'
        )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description='Run TCP Congestion Control experiments in Mininet.')
    parser.add_argument(
        '--scenarios',
        nargs='+',
        default=['light', 'medium', 'rtt_unfairness', 'variants'],
        choices=['light', 'medium', 'rtt_unfairness', 'variants'],
        help='Scenarios to execute.',
    )
    parser.add_argument('--duration', type=int, default=20, help='Duration per scenario in seconds.')
    parser.add_argument('--skip-pcap', action='store_true', help='Disable tcpdump pcap recording.')
    parser.add_argument('--results-dir', type=Path, default=PROJECT_ROOT / 'results' / 'mininet')
    parser.add_argument('--traces-dir', type=Path, default=PROJECT_ROOT / 'demo' / 'traces')
    args = parser.parse_args()

    if os.geteuid() != 0:
        sys.exit('Run with sudo: sudo python3 src/emulation/runner.py')

    available_algos = enable_bbr()
    print(f'Linux TCP algorithms available: {", ".join(available_algos)}')

    experiment_cfg = load_experiment_config()
    summaries = []

    for base_name in ['light', 'medium']:
        if base_name not in args.scenarios:
            continue
        scenario_cfg = load_flat_yaml(CONFIGS_DIR / f'scenario_{base_name}.yaml')
        duration = min(args.duration, int(scenario_cfg['duration'])) if base_name == 'light' else args.duration
        summaries.append(run_scenario(
            name=base_name,
            num_flows=scenario_cfg['num_flows'],
            bw_mbps=scenario_cfg['bandwidth_mbps'],
            delay_ms=scenario_cfg['propagation_delay_ms'],
            loss_pct=scenario_cfg['packet_loss_rate'] * 100.0,
            queue_pkts=scenario_cfg['queue_size_packets'],
            duration_s=duration,
            algos=['reno'] * scenario_cfg['num_flows'],
            results_dir=args.results_dir,
            traces_dir=args.traces_dir,
            skip_pcap=args.skip_pcap,
        ))

    if 'rtt_unfairness' in args.scenarios:
        unfair_cfg = experiment_cfg['fairness']['rtt_unfairness']
        shared_delay_ms = 10.0
        access_delays = [flow_cfg['propagation_delay_ms'] - shared_delay_ms for flow_cfg in unfair_cfg['flow_configs']]
        summaries.append(run_scenario(
            name='rtt_unfairness',
            num_flows=unfair_cfg['num_flows'],
            bw_mbps=unfair_cfg['bandwidth_mbps'],
            delay_ms=shared_delay_ms,
            loss_pct=unfair_cfg['packet_loss_rate'] * 100.0,
            queue_pkts=unfair_cfg['queue_size_packets'],
            duration_s=args.duration,
            algos=['reno'] * unfair_cfg['num_flows'],
            access_delays_ms=access_delays,
            results_dir=args.results_dir,
            traces_dir=args.traces_dir,
            skip_pcap=args.skip_pcap,
        ))

    if 'variants' in args.scenarios:
        variant_list = [algo for algo in ['reno', 'cubic', 'bbr'] if algo in available_algos]
        benchmarks = {item['name']: item for item in experiment_cfg['variants']['benchmarks']}
        for algo in variant_list:
            for benchmark_key, output_prefix in [('high_bdp', 'variant_high_bdp'), ('moderate_loss', 'variant_loss1pct')]:
                benchmark = benchmarks[benchmark_key]
                summaries.append(run_scenario(
                    name=f'{output_prefix}_{algo}',
                    num_flows=benchmark['num_flows'],
                    bw_mbps=benchmark['bandwidth_mbps'],
                    delay_ms=benchmark['propagation_delay_ms'],
                    loss_pct=benchmark['packet_loss_rate'] * 100.0,
                    queue_pkts=benchmark['queue_size_packets'],
                    duration_s=args.duration,
                    algos=[algo] * benchmark['num_flows'],
                    results_dir=args.results_dir,
                    traces_dir=args.traces_dir,
                    skip_pcap=args.skip_pcap,
                ))

    flat_rows = [
        {
            'scenario': summary['scenario'],
            'flow_id': flow['flow_id'],
            'algo': flow['algo'],
            'base_rtt_ms': flow['base_rtt_ms'],
            'throughput_mbps': flow['throughput_mbps'],
            'goodput_mbps': flow['goodput_mbps'],
            'avg_rtt_ms': flow['avg_rtt_ms'],
            'retransmits': flow['retransmits'],
            'jains_fairness': summary['jains_fairness'],
        }
        for summary in summaries
        for flow in summary['flows']
    ]
    write_csv(args.results_dir / 'mininet_summary.csv', flat_rows)
    _chown_to_sudo_user(args.results_dir)
    if not args.skip_pcap:
        _chown_to_sudo_user(args.traces_dir)


if __name__ == '__main__':
    main()

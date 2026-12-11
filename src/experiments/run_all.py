"""Run the three baseline scenarios (light, medium, heavy) from configs/*.yaml."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))

from src.constants import MSS_BYTES
from src.experiments.common import CONFIGS_DIR, RESULTS_DIR, write_csv, write_json
from src.metrics.theory import compute_bdp_segments
from src.simulator.simulation import Simulation


def load_flat_yaml(path: Path) -> dict:
    """Parse flat key: value scenario YAML using the standard library."""
    config = {}
    int_keys = {'queue_size_packets', 'num_flows', 'seed'}
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        key, raw_val = [part.strip() for part in line.split(':', 1)]
        config[key] = int(raw_val) if key in int_keys else float(raw_val)
    return config


def run_scenario(name: str, config: dict, results_dir: Path) -> list[dict]:
    """Execute one scenario and export summary JSON, timeseries JSON, and CSV rows."""
    sim = Simulation(
        num_flows=config['num_flows'],
        bandwidth_mbps=config['bandwidth_mbps'],
        propagation_delay_ms=config['propagation_delay_ms'],
        queue_size_packets=config['queue_size_packets'],
        packet_loss_rate=config['packet_loss_rate'],
        seed=config['seed'],
        variant='reno',
    )
    sim.run(duration=config['duration'])
    results = sim.get_results()

    base_rtt_ms = 2.0 * config['propagation_delay_ms']
    bdp_segs = compute_bdp_segments(config['bandwidth_mbps'], base_rtt_ms / 1000.0, MSS_BYTES)

    summary = {
        'config': config,
        'base_rtt_ms': base_rtt_ms,
        'bdp_segments': bdp_segs,
        'flows': [
            {
                'flow_id': flow['flow_id'],
                'variant': flow['variant'],
                'avg_rtt_ms': flow['avg_rtt_ms'],
                'throughput_mbps': flow['throughput_mbps'],
                'goodput_mbps': flow['goodput_mbps'],
                'total_bytes_sent': flow['total_bytes_sent'],
                'total_bytes_acked': flow['total_bytes_acked'],
                'timeout_count': flow['timeout_count'],
                'fast_retransmit_count': flow['fast_retransmit_count'],
            }
            for flow in results['flows']
        ],
        'link': {
            'packets_dropped': results['link']['packets_dropped'],
            'queue_drops': results['link']['queue_drops'],
            'random_drops': results['link']['random_drops'],
            'packets_sent': results['link']['packets_sent'],
            'utilization': results['link']['utilization'],
        },
    }
    if 'jains_fairness' in results:
        summary['jains_fairness'] = results['jains_fairness']

    write_json(results_dir / f'{name}_summary.json', summary)

    timeseries = {
        f'flow_{flow["flow_id"]}': {
            'cwnd': flow['cwnd_history'],
            'ssthresh': flow['ssthresh_history'],
            'rtt': flow['rtt_history'],
        }
        for flow in results['flows']
    }
    write_json(results_dir / f'{name}_timeseries.json', timeseries)

    print(
        f'[{name}] flows={config["num_flows"]} base_rtt={base_rtt_ms:.0f}ms '
        f'bdp={bdp_segs:.1f}seg util={summary["link"]["utilization"] * 100:.1f}% '
        f'drops(q={summary["link"]["queue_drops"]}, r={summary["link"]["random_drops"]})'
    )
    csv_rows = []
    for flow in summary['flows']:
        print(
            f'  flow {flow["flow_id"]}: tp={flow["throughput_mbps"]:.3f} Mbps, '
            f'gp={flow["goodput_mbps"]:.3f} Mbps, avg_rtt={flow["avg_rtt_ms"]:.1f} ms, '
            f'fr={flow["fast_retransmit_count"]}, to={flow["timeout_count"]}'
        )
        csv_rows.append({
            'scenario': name,
            'flow_id': flow['flow_id'],
            'num_flows': config['num_flows'],
            'bandwidth_mbps': config['bandwidth_mbps'],
            'base_rtt_ms': base_rtt_ms,
            'packet_loss_rate': config['packet_loss_rate'],
            'throughput_mbps': flow['throughput_mbps'],
            'goodput_mbps': flow['goodput_mbps'],
            'avg_rtt_ms': flow['avg_rtt_ms'],
            'fast_retransmit_count': flow['fast_retransmit_count'],
            'timeout_count': flow['timeout_count'],
            'link_utilization': summary['link']['utilization'],
            'jains_fairness': summary.get('jains_fairness', 1.0),
        })
    if 'jains_fairness' in summary:
        print(f'  jains_fairness={summary["jains_fairness"]:.4f}')
    return csv_rows


def main() -> None:
    all_rows = []
    for name in ['scenario_light', 'scenario_medium', 'scenario_heavy']:
        cfg_path = CONFIGS_DIR / f'{name}.yaml'
        if cfg_path.exists():
            all_rows.extend(run_scenario(name, load_flat_yaml(cfg_path), RESULTS_DIR))
    write_csv(RESULTS_DIR / 'scenario_summaries.csv', all_rows)


if __name__ == '__main__':
    main()

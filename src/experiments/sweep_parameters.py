"""Multi-seed sweep across bandwidth, RTT, packet loss rate, and flow count."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))

from src.experiments.common import RESULTS_DIR, aggregate_samples, run_multiseed, write_csv, write_json
from src.experiments.config import load_experiment_config


def run_sweep_point(sim_cfg: dict, seeds: list[int], duration: float) -> dict:
    run = run_multiseed(sim_cfg, seeds, duration)
    agg = aggregate_samples(run['samples'])
    num_flows = sim_cfg['num_flows']
    return {
        'num_flows': num_flows,
        'bandwidth_mbps': sim_cfg['bandwidth_mbps'],
        'base_rtt_ms': 2.0 * sim_cfg['propagation_delay_ms'],
        'packet_loss_rate': sim_cfg['packet_loss_rate'],
        'throughput_mbps_mean': agg['total_throughput']['mean'],
        'throughput_mbps_std': agg['total_throughput']['std'],
        'throughput_mbps_ci95': agg['total_throughput']['ci95'],
        'per_flow_throughput_mbps_mean': agg['total_throughput']['mean'] / num_flows,
        'goodput_mbps_mean': agg['total_goodput']['mean'],
        'utilization_pct_mean': agg['utilization']['mean'] * 100.0,
        'avg_rtt_ms_mean': agg['avg_rtt_ms']['mean'],
        'jains_fairness_mean': agg['fairness']['mean'],
        'jains_fairness_std': agg['fairness']['std'],
    }


def main() -> None:
    cfg = load_experiment_config()
    seeds = cfg['seeds']
    sweep_cfg = cfg['sweep']
    duration = sweep_cfg['duration']

    sweeps: dict[str, list[dict]] = {
        'bandwidth_noloss': [],
        'bandwidth': [],
        'rtt': [],
        'loss': [],
        'flows': [],
    }
    all_rows = []

    param_map = [
        ('bandwidth_noloss', 'bandwidth_mbps'),
        ('bandwidth', 'bandwidth_mbps'),
        ('rtt', 'propagation_delay_ms'),
        ('loss', 'packet_loss_rate'),
        ('flows', 'num_flows'),
    ]

    for sweep_name, param_key in param_map:
        spec = sweep_cfg[sweep_name]
        base = {k: v for k, v in spec.items() if k != 'values'}
        print(f'[sweep:{sweep_name}]')
        for val in spec['values']:
            row = run_sweep_point({**base, param_key: val, 'variant': 'reno'}, seeds, duration)
            sweeps[sweep_name].append(row)
            all_rows.append({'sweep': sweep_name, **row})
            print(
                f'  {param_key}={val} -> tp={row["throughput_mbps_mean"]:.3f} '
                f'+/- {row["throughput_mbps_std"]:.3f} Mbps, util={row["utilization_pct_mean"]:.1f}%, '
                f'fairness={row["jains_fairness_mean"]:.4f}'
            )

    write_json(RESULTS_DIR / 'sweep_4params.json', {'seeds': seeds, 'sweeps': sweeps})
    write_csv(RESULTS_DIR / 'sweep_4params.csv', all_rows)


if __name__ == '__main__':
    main()

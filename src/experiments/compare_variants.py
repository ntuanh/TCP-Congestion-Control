"""Compare TCP Tahoe, TCP Reno (RFC 5681), and TCP CUBIC (RFC 9438) across 5 seeds."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))

from src.experiments.common import RESULTS_DIR, aggregate_samples, run_multiseed, write_csv, write_json
from src.experiments.config import load_experiment_config


def main() -> None:
    cfg = load_experiment_config()
    seeds = cfg['seeds']
    var_cfg = cfg['variants']
    variants = var_cfg['variants']

    rows = []
    for bm in var_cfg['benchmarks']:
        print(f'[{bm["name"]}]')
        sim_cfg = {
            'num_flows': bm['num_flows'],
            'bandwidth_mbps': bm['bandwidth_mbps'],
            'propagation_delay_ms': bm['propagation_delay_ms'],
            'queue_size_packets': bm['queue_size_packets'],
            'packet_loss_rate': bm['packet_loss_rate'],
        }
        for variant in variants:
            run = run_multiseed({**sim_cfg, 'variant': variant}, seeds, bm['duration'])
            agg = aggregate_samples(run['samples'])
            row = {
                'benchmark': bm['name'],
                'variant': variant,
                'tp_mean_mbps': agg['total_throughput']['mean'],
                'tp_std_mbps': agg['total_throughput']['std'],
                'tp_ci95_mbps': agg['total_throughput']['ci95'],
                'gp_mean_mbps': agg['total_goodput']['mean'],
                'utilization_mean': agg['utilization']['mean'],
                'fairness_mean': agg['fairness']['mean'],
                'fairness_std': agg['fairness']['std'],
                'mean_fast_retransmits': agg['fast_retransmits']['mean'],
                'mean_timeouts': agg['timeouts']['mean'],
            }
            rows.append(row)
            print(
                f'  {variant:5s}: tp={row["tp_mean_mbps"]:6.3f} +/- {row["tp_std_mbps"]:5.3f} Mbps, '
                f'gp={row["gp_mean_mbps"]:6.3f} Mbps, fair={row["fairness_mean"]:.4f}, '
                f'fr={row["mean_fast_retransmits"]:4.1f}, to={row["mean_timeouts"]:4.1f}'
            )

    write_json(RESULTS_DIR / 'compare_variants.json', {'seeds': seeds, 'results': rows})
    write_csv(RESULTS_DIR / 'compare_variants.csv', rows)


if __name__ == '__main__':
    main()

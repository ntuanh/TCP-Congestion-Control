"""Compare TCP Tahoe, TCP Reno (RFC 5681), and TCP CUBIC (RFC 9438) across 5 seeds."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))

from src.experiments.common import RESULTS_DIR, aggregate_samples, run_multiseed, write_csv, write_json
from src.experiments.config import load_experiment_config


def main() -> None:
    cfg = load_experiment_config()
    seeds = cfg['seeds']
    variant_cfg = cfg['variants']
    variants = variant_cfg['variants']

    rows = []
    for benchmark in variant_cfg['benchmarks']:
        print(f'[{benchmark["name"]}]')
        sim_cfg = {
            'num_flows': benchmark['num_flows'],
            'bandwidth_mbps': benchmark['bandwidth_mbps'],
            'propagation_delay_ms': benchmark['propagation_delay_ms'],
            'queue_size_packets': benchmark['queue_size_packets'],
            'packet_loss_rate': benchmark['packet_loss_rate'],
        }
        for variant in variants:
            run = run_multiseed({**sim_cfg, 'variant': variant}, seeds, benchmark['duration'])
            agg = aggregate_samples(run['samples'])
            row = {
                'benchmark': benchmark['name'],
                'variant': variant,
                'throughput_mbps_mean': agg['total_throughput']['mean'],
                'throughput_mbps_std': agg['total_throughput']['std'],
                'throughput_mbps_ci95': agg['total_throughput']['ci95'],
                'goodput_mbps_mean': agg['total_goodput']['mean'],
                'utilization_pct_mean': agg['utilization']['mean'] * 100.0,
                'jains_fairness_mean': agg['fairness']['mean'],
                'jains_fairness_std': agg['fairness']['std'],
                'fast_retransmits_mean': agg['fast_retransmits']['mean'],
                'timeouts_mean': agg['timeouts']['mean'],
            }
            rows.append(row)
            print(
                f'  {variant:5s}: tp={row["throughput_mbps_mean"]:6.3f} +/- {row["throughput_mbps_std"]:5.3f} Mbps, '
                f'gp={row["goodput_mbps_mean"]:6.3f} Mbps, fair={row["jains_fairness_mean"]:.4f}, '
                f'fr={row["fast_retransmits_mean"]:4.1f}, to={row["timeouts_mean"]:4.1f}'
            )

    write_json(RESULTS_DIR / 'compare_variants.json', {'seeds': seeds, 'results': rows})
    write_csv(RESULTS_DIR / 'compare_variants.csv', rows)


if __name__ == '__main__':
    main()

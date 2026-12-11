"""Validate simulated TCP Reno throughput against Mathis (1997) and Padhye (1998)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))

from src.constants import MSS_BYTES
from src.experiments.common import RESULTS_DIR, aggregate_samples, run_multiseed, write_csv, write_json
from src.experiments.config import load_experiment_config
from src.metrics.theory import mathis_throughput_mbps, padhye_throughput_mbps, relative_error_pct


def main() -> None:
    cfg = load_experiment_config()
    seeds = cfg['seeds']
    val_cfg = cfg['theory_validation']

    base_sim_cfg = {
        'num_flows': val_cfg['num_flows'],
        'bandwidth_mbps': val_cfg['bandwidth_mbps'],
        'propagation_delay_ms': val_cfg['propagation_delay_ms'],
        'queue_size_packets': val_cfg['queue_size_packets'],
        'rto_min': val_cfg['rto_min'],
        'variant': val_cfg['variant'],
    }
    duration = val_cfg['duration']
    rto_min = val_cfg['rto_min']

    rows = []
    print('Theory validation: Simulation (5 seeds) vs Mathis (1997) vs Padhye (1998)')
    print(f'{"loss":>6}  {"sim_mbps":>16}  {"mathis":>8}  {"err_m":>6}  {"padhye":>8}  {"err_p":>6}  {"timeouts":>8}')

    for p in val_cfg['packet_loss_rate']:
        run = run_multiseed({**base_sim_cfg, 'packet_loss_rate': p}, seeds, duration)
        agg = aggregate_samples(run['samples'])
        mean_rtt_s = agg['avg_rtt_ms']['mean'] / 1000.0 if agg['avg_rtt_ms']['mean'] > 0 else 0.1

        t_mathis = mathis_throughput_mbps(rtt_s=mean_rtt_s, loss_rate=p, mss=MSS_BYTES, b=1)
        t_padhye = padhye_throughput_mbps(rtt_s=mean_rtt_s, loss_rate=p, rto_s=rto_min, mss=MSS_BYTES, b=1)
        err_mathis = relative_error_pct(agg['total_throughput']['mean'], t_mathis)
        err_padhye = relative_error_pct(agg['total_throughput']['mean'], t_padhye)

        row = {
            'loss_rate': p,
            'sim_tp_mean_mbps': agg['total_throughput']['mean'],
            'sim_tp_std_mbps': agg['total_throughput']['std'],
            'sim_tp_ci95_mbps': agg['total_throughput']['ci95'],
            'sim_gp_mean_mbps': agg['total_goodput']['mean'],
            'mean_rtt_ms': agg['avg_rtt_ms']['mean'],
            'mean_timeouts': agg['timeouts']['mean'],
            'mathis_mbps': t_mathis,
            'mathis_err_pct': err_mathis,
            'padhye_mbps': t_padhye,
            'padhye_err_pct': err_padhye,
        }
        rows.append(row)
        print(
            f'{p:6.3f}  {row["sim_tp_mean_mbps"]:6.3f} +/- {row["sim_tp_std_mbps"]:5.3f}  '
            f'{t_mathis:8.3f}  {err_mathis:5.1f}%  {t_padhye:8.3f}  {err_padhye:5.1f}%  '
            f'{row["mean_timeouts"]:8.1f}'
        )

    write_json(RESULTS_DIR / 'validation_mathis_padhye.json', {'config': val_cfg, 'seeds': seeds, 'results': rows})
    write_csv(RESULTS_DIR / 'validation_mathis_padhye.csv', rows)


if __name__ == '__main__':
    main()

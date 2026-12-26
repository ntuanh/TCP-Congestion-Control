"""Fairness and convergence experiments: staggered join and RTT unfairness."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))

from src.experiments.common import RESULTS_DIR, run_multiseed, write_csv, write_json
from src.experiments.config import load_experiment_config
from src.metrics.collector import compute_mean_std_ci
from src.metrics.theory import rtt_unfairness_analysis
from src.simulator.simulation import Simulation


def run_staggered_aimd(staggered_cfg: dict, duration: float, seed: int) -> dict:
    bin_size = 0.5
    sim = Simulation(**staggered_cfg, seed=seed)
    sim.run(duration=duration)
    res = sim.get_results()

    return {
        'bandwidth_mbps': staggered_cfg['bandwidth_mbps'],
        'duration': duration,
        'bin_size': bin_size,
        'flow_0_goodput_series': sim.metrics.compute_windowed_goodput(0, duration, bin_size=bin_size),
        'flow_1_goodput_series': sim.metrics.compute_windowed_goodput(1, duration, bin_size=bin_size),
        'flow_0_tp_mbps': res['flows'][0]['throughput_mbps'],
        'flow_1_tp_mbps': res['flows'][1]['throughput_mbps'],
        'jains_fairness': res['jains_fairness'],
    }


def run_rtt_unfairness(rtt_cfg: dict, duration: float, seeds: list[int]) -> dict:
    run = run_multiseed(rtt_cfg, seeds, duration)
    tp0s, tp1s, ratios, alphas, fairness_vals = [], [], [], [], []
    sample_timeseries = None

    for seed, res in zip(run['seeds'], run['samples']):
        f0, f1 = res['flows'][0], res['flows'][1]
        tp0s.append(f0['throughput_mbps'])
        tp1s.append(f1['throughput_mbps'])
        fairness_vals.append(res['jains_fairness'])

        analysis = rtt_unfairness_analysis(
            f0['throughput_mbps'],
            f1['throughput_mbps'],
            f0['avg_rtt_ms'] / 1000.0,
            f1['avg_rtt_ms'] / 1000.0,
        )
        ratios.append(analysis['observed_tp_ratio'])
        alphas.append(analysis['effective_alpha'])

        if seed == seeds[0]:
            sample_timeseries = {
                'flow_0_cwnd': f0['cwnd_history'],
                'flow_1_cwnd': f1['cwnd_history'],
                'flow_0_avg_rtt_ms': f0['avg_rtt_ms'],
                'flow_1_avg_rtt_ms': f1['avg_rtt_ms'],
            }

    return {
        'seeds': seeds,
        'flow_0_base_rtt_ms': 2.0 * rtt_cfg['flow_configs'][0]['propagation_delay_ms'],
        'flow_1_base_rtt_ms': 2.0 * rtt_cfg['flow_configs'][1]['propagation_delay_ms'],
        'flow_0_tp': compute_mean_std_ci(tp0s),
        'flow_1_tp': compute_mean_std_ci(tp1s),
        'tp_ratio': compute_mean_std_ci(ratios),
        'effective_alpha': compute_mean_std_ci(alphas),
        'jains_fairness': compute_mean_std_ci(fairness_vals),
        'sample_timeseries': sample_timeseries,
    }


def main() -> None:
    cfg = load_experiment_config()
    seeds = cfg['seeds']
    fair_cfg = cfg['fairness']
    duration = fair_cfg['duration']

    staggered = run_staggered_aimd(fair_cfg['staggered'], duration, seeds[0])
    print(
        f'[staggered_join] flow0={staggered["flow_0_tp_mbps"]:.3f} Mbps, '
        f'flow1={staggered["flow_1_tp_mbps"]:.3f} Mbps, jain={staggered["jains_fairness"]:.4f}'
    )

    rtt_unfair = run_rtt_unfairness(fair_cfg['rtt_unfairness'], duration, seeds)
    print(
        f'[rtt_unfairness] flow0={rtt_unfair["flow_0_tp"]["mean"]:.3f} +/- {rtt_unfair["flow_0_tp"]["std"]:.3f} Mbps, '
        f'flow1={rtt_unfair["flow_1_tp"]["mean"]:.3f} +/- {rtt_unfair["flow_1_tp"]["std"]:.3f} Mbps, '
        f'ratio={rtt_unfair["tp_ratio"]["mean"]:.2f} (alpha={rtt_unfair["effective_alpha"]["mean"]:.2f}), '
        f'jain={rtt_unfair["jains_fairness"]["mean"]:.4f}'
    )

    write_json(RESULTS_DIR / 'fairness_study.json', {'staggered_aimd': staggered, 'rtt_unfairness': rtt_unfair})
    write_csv(RESULTS_DIR / 'fairness_rtt_unfairness.csv', [{
        'flow_0_base_rtt_ms': rtt_unfair['flow_0_base_rtt_ms'],
        'flow_1_base_rtt_ms': rtt_unfair['flow_1_base_rtt_ms'],
        'flow_0_tp_mean_mbps': rtt_unfair['flow_0_tp']['mean'],
        'flow_0_tp_std_mbps': rtt_unfair['flow_0_tp']['std'],
        'flow_1_tp_mean_mbps': rtt_unfair['flow_1_tp']['mean'],
        'flow_1_tp_std_mbps': rtt_unfair['flow_1_tp']['std'],
        'tp_ratio_mean': rtt_unfair['tp_ratio']['mean'],
        'effective_alpha_mean': rtt_unfair['effective_alpha']['mean'],
        'fairness_mean': rtt_unfair['jains_fairness']['mean'],
        'fairness_std': rtt_unfair['jains_fairness']['std'],
    }])


if __name__ == '__main__':
    main()

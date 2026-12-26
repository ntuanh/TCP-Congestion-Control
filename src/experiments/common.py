import csv
import json
from pathlib import Path
from typing import Any

from src.metrics.collector import compute_mean_std_ci
from src.simulator.simulation import Simulation

PROJECT_ROOT = Path(__file__).parents[2]
RESULTS_DIR = PROJECT_ROOT / 'results'
CONFIGS_DIR = PROJECT_ROOT / 'configs'


def write_json(path: Path, payload: Any) -> None:
    """Write JSON payload with trailing newline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8') as handle:
        json.dump(payload, handle, indent=2)
        handle.write('\n')


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    """Write list of flat dicts to a CSV file."""
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0])
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def run_multiseed(config: dict[str, Any], seeds: list[int], duration: float) -> dict[str, Any]:
    """Run identical simulation config across multiple RNG seeds."""
    sim_kwargs = {k: v for k, v in config.items() if k != 'duration'}
    samples = []
    for seed in seeds:
        sim = Simulation(**sim_kwargs, seed=seed)
        sim.run(duration=duration)
        samples.append(sim.get_results())
    return {'samples': samples, 'seeds': seeds}


def aggregate_samples(samples: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute mean, std, and 95% CI across multi-seed simulation outputs."""
    total_tp = [sum(flow['throughput_mbps'] for flow in sample['flows']) for sample in samples]
    total_gp = [sum(flow['goodput_mbps'] for flow in sample['flows']) for sample in samples]
    fairness = [sample.get('jains_fairness', 1.0) for sample in samples]
    timeouts = [sum(flow['timeout_count'] for flow in sample['flows']) for sample in samples]
    fast_retransmits = [sum(flow['fast_retransmit_count'] for flow in sample['flows']) for sample in samples]
    utilization = [sample['link']['utilization'] for sample in samples]
    rtts = [
        sum(f['avg_rtt_ms'] for f in sample['flows'] if f['avg_rtt_ms'] > 0)
        / max(1, sum(1 for f in sample['flows'] if f['avg_rtt_ms'] > 0))
        for sample in samples
    ]
    return {
        'total_throughput': compute_mean_std_ci(total_tp),
        'total_goodput': compute_mean_std_ci(total_gp),
        'fairness': compute_mean_std_ci(fairness),
        'timeouts': compute_mean_std_ci(timeouts),
        'fast_retransmits': compute_mean_std_ci(fast_retransmits),
        'utilization': compute_mean_std_ci(utilization),
        'avg_rtt_ms': compute_mean_std_ci(rtts),
    }

"""Compare Mininet Linux kernel TCP measurements against the Python simulator and theory."""

import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.constants import MSS_BYTES, RTO_MIN_S
from src.experiments.common import write_csv
from src.metrics.theory import padhye_throughput_mbps, relative_error_pct


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding='utf-8'))


def _read_ss_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    with path.open(encoding='utf-8', newline='') as handle:
        for row in csv.DictReader(handle):
            rows.append({
                'flow_id': int(row['flow_id']),
                'time_s': float(row['time_s']),
                'cwnd': int(row['cwnd']),
                'ssthresh': int(row['ssthresh']) if row.get('ssthresh') else None,
                'rtt_ms': float(row['rtt_ms']) if row.get('rtt_ms') else None,
            })
    return rows


def _lookup_variant_throughput(python_variants: Optional[Dict[str, Any]],
                               benchmark_name: str,
                               algo: str) -> Optional[float]:
    if not python_variants:
        return None
    for item in python_variants.get('results', []):
        if item['benchmark'] == benchmark_name and item['variant'] == algo:
            return item['throughput_mbps_mean']
    return None


def build_comparison_rows(python_dir: Path, mininet_dir: Path) -> List[Dict[str, Any]]:
    """Pair matching Mininet and Python simulator scenarios with analytical bounds."""
    rows: List[Dict[str, Any]] = []

    python_light = _read_json(python_dir / 'scenario_light_summary.json')
    mininet_light = _read_json(mininet_dir / 'light_summary.json')
    if mininet_light:
        python_tp = python_light['flows'][0]['throughput_mbps'] if python_light else None
        mininet_tp = mininet_light['total_throughput_mbps']
        rows.append({
            'scenario': 'light (1 flow, 10M, 0% loss)',
            'metric': 'throughput',
            'unit': 'Mbps',
            'python_sim': python_tp,
            'mininet_linux': mininet_tp,
            'theory': 10.0,
            'diff_py_vs_mn_pct': relative_error_pct(python_tp, mininet_tp) if python_tp is not None else None,
        })

    python_medium = _read_json(python_dir / 'scenario_medium_summary.json')
    mininet_medium = _read_json(mininet_dir / 'medium_summary.json')
    if mininet_medium:
        python_tp = sum(flow['throughput_mbps'] for flow in python_medium['flows']) if python_medium else None
        mininet_tp = mininet_medium['total_throughput_mbps']
        padhye_two_flows = 2.0 * padhye_throughput_mbps(0.10, 0.01, RTO_MIN_S, MSS_BYTES, b=1)
        rows.append({
            'scenario': 'medium (2 flows, 10M, 1% loss)',
            'metric': 'throughput',
            'unit': 'Mbps',
            'python_sim': python_tp,
            'mininet_linux': mininet_tp,
            'theory': padhye_two_flows,
            'diff_py_vs_mn_pct': relative_error_pct(python_tp, mininet_tp) if python_tp is not None else None,
        })

    python_variants = _read_json(python_dir / 'compare_variants.json')
    for benchmark_key, file_prefix, loss_rate, label_suffix in [
        ('high_bdp', 'variant_high_bdp', 0.001, '50M, 0.1%'),
        ('moderate_loss', 'variant_loss1pct', 0.01, '10M, 1%'),
    ]:
        for algo in ['reno', 'cubic', 'bbr']:
            mininet_summary = _read_json(mininet_dir / f'{file_prefix}_{algo}_summary.json')
            if not mininet_summary:
                continue
            python_tp = _lookup_variant_throughput(python_variants, benchmark_key, algo)
            theory_tp = padhye_throughput_mbps(0.10, loss_rate, RTO_MIN_S, MSS_BYTES, b=1) if algo == 'reno' else None
            mininet_tp = mininet_summary['total_throughput_mbps']
            rows.append({
                'scenario': f'{benchmark_key}_{algo} (1 flow, {label_suffix})',
                'metric': 'throughput',
                'unit': 'Mbps',
                'python_sim': python_tp,
                'mininet_linux': mininet_tp,
                'theory': theory_tp,
                'diff_py_vs_mn_pct': relative_error_pct(python_tp, mininet_tp) if python_tp is not None else None,
            })

    mininet_unfair = _read_json(mininet_dir / 'rtt_unfairness_summary.json')
    python_fairness = _read_json(python_dir / 'fairness_study.json')
    if mininet_unfair and len(mininet_unfair.get('flows', [])) >= 2:
        flow_0_tp = mininet_unfair['flows'][0]['throughput_mbps']
        flow_1_tp = mininet_unfair['flows'][1]['throughput_mbps']
        mininet_ratio = flow_0_tp / flow_1_tp if flow_1_tp > 0 else 0.0
        python_ratio = python_fairness['rtt_unfairness']['tp_ratio']['mean'] if python_fairness else None
        rows.append({
            'scenario': 'rtt_unfairness T0/T1 (40ms vs 160ms)',
            'metric': 'throughput_ratio',
            'unit': 'ratio',
            'python_sim': python_ratio,
            'mininet_linux': mininet_ratio,
            'theory': 4.0,
            'diff_py_vs_mn_pct': relative_error_pct(python_ratio, mininet_ratio) if python_ratio is not None else None,
        })

    return rows


def plot_ss_traces(mininet_dir: Path, plots_dir: Path) -> None:
    """Plot Linux kernel cwnd, ssthresh, and RTT timeseries from ss -tin CSV logs."""
    light_rows = _read_ss_csv(mininet_dir / 'light_ss.csv')
    medium_rows = _read_ss_csv(mininet_dir / 'medium_ss.csv')
    if not light_rows and not medium_rows:
        return

    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 8.8))
    fig.suptitle('Mininet Linux Kernel TCP Reno (ss -tin)', fontsize=14, fontweight='bold')

    def _draw_panel(rows, ax_cwnd, ax_rtt, title_prefix, base_rtt_ms):
        if not rows:
            ax_cwnd.set_title(f'{title_prefix}: no data')
            ax_rtt.set_title(f'{title_prefix}: no data')
            return
        flow_ids = sorted({row['flow_id'] for row in rows})
        for flow_id in flow_ids:
            flow_rows = [row for row in rows if row['flow_id'] == flow_id]
            ax_cwnd.plot(
                [row['time_s'] for row in flow_rows],
                [row['cwnd'] for row in flow_rows],
                label=f'Flow {flow_id} cwnd',
                linewidth=1.4,
            )
            ssthresh_pts = [(row['time_s'], row['ssthresh']) for row in flow_rows if row['ssthresh'] is not None]
            if ssthresh_pts:
                ax_cwnd.plot(
                    [t for t, _ in ssthresh_pts],
                    [s for _, s in ssthresh_pts],
                    linestyle='--',
                    alpha=0.7,
                    label=f'Flow {flow_id} ssthresh',
                )
            rtt_pts = [(row['time_s'], row['rtt_ms']) for row in flow_rows if row['rtt_ms'] is not None]
            if rtt_pts:
                ax_rtt.plot(
                    [t for t, _ in rtt_pts],
                    [v for _, v in rtt_pts],
                    label=f'Flow {flow_id} RTT',
                    linewidth=1.2,
                )

        ax_rtt.axhline(base_rtt_ms, color='gray', linestyle='--', linewidth=1.0, label=f'Base RTT ({base_rtt_ms:.0f} ms)')
        ax_cwnd.set_xlabel('Time (s)')
        ax_cwnd.set_ylabel('Window (segments)')
        ax_cwnd.set_title(f'{title_prefix}: cwnd & ssthresh')
        ax_cwnd.set_ylim(bottom=0)
        ax_cwnd.legend(fontsize=8.5, frameon=True)
        ax_cwnd.grid(True, alpha=0.3)

        ax_rtt.set_xlabel('Time (s)')
        ax_rtt.set_ylabel('RTT (ms)')
        ax_rtt.set_title(f'{title_prefix}: Measured RTT')
        ax_rtt.legend(fontsize=8.5, frameon=True)
        ax_rtt.grid(True, alpha=0.3)

    _draw_panel(light_rows, axes[0, 0], axes[0, 1], 'Light (1 flow, 0% loss)', 100.0)
    _draw_panel(medium_rows, axes[1, 0], axes[1, 1], 'Medium (2 flows, 1% loss)', 100.0)

    plt.tight_layout()
    plots_dir.mkdir(parents=True, exist_ok=True)
    output_path = plots_dir / 'mininet_cwnd_rtt.png'
    plt.savefig(output_path, dpi=200)
    plt.close()
    print(f'Saved: {output_path}')


def plot_comparison(rows: List[Dict[str, Any]], plots_dir: Path) -> None:
    """Plot bar comparison between Python simulator, Mininet Linux TCP, and analytical model."""
    throughput_rows = [row for row in rows if row['metric'] == 'throughput']
    if not throughput_rows:
        return

    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    labels = [row['scenario'] for row in throughput_rows]
    python_values = [row['python_sim'] or 0.0 for row in throughput_rows]
    mininet_values = [row['mininet_linux'] or 0.0 for row in throughput_rows]
    theory_values = [row['theory'] or 0.0 for row in throughput_rows]

    positions = list(range(len(labels)))
    bar_width = 0.25

    fig, ax = plt.subplots(figsize=(12.0, 5.4))
    bars_py = ax.bar([i - bar_width for i in positions], python_values, width=bar_width, label='Python Simulator')
    bars_mn = ax.bar(positions, mininet_values, width=bar_width, label='Mininet (Linux TCP)')
    bars_th = ax.bar([i + bar_width for i in positions], theory_values, width=bar_width, label='Theory (Padhye / Cap)')

    for group in (bars_py, bars_mn, bars_th):
        for bar in group:
            height = bar.get_height()
            if height > 0:
                ax.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    height + 0.15,
                    f'{height:.2f}',
                    ha='center',
                    va='bottom',
                    fontsize=8,
                )

    ax.set_xticks(positions)
    ax.set_xticklabels(labels, rotation=16, ha='right', fontsize=9)
    ax.set_ylabel('Throughput (Mbps)')
    ax.set_ylim(0, max(python_values + mininet_values + theory_values) * 1.18)
    ax.set_title('Python Simulator vs Mininet Linux Kernel vs Theory', fontweight='bold')
    ax.legend(frameon=True)
    ax.grid(True, axis='y', alpha=0.3)

    plt.tight_layout()
    plots_dir.mkdir(parents=True, exist_ok=True)
    output_path = plots_dir / 'cross_validation_python_mininet.png'
    plt.savefig(output_path, dpi=200)
    plt.close()
    print(f'Saved: {output_path}')


def main() -> None:
    python_dir = PROJECT_ROOT / 'results'
    mininet_dir = PROJECT_ROOT / 'results' / 'mininet'
    plots_dir = PROJECT_ROOT / 'plots'

    if not mininet_dir.exists() or not list(mininet_dir.glob('*_summary.json')):
        sys.exit(
            f'No Mininet results found in {mininet_dir}.\n'
            f'Run first: sudo python3 src/emulation/runner.py'
        )

    rows = build_comparison_rows(python_dir, mininet_dir)
    write_csv(mininet_dir / 'cross_validation.csv', rows)

    print('Comparison Summary (Python Simulator vs Mininet Linux Kernel vs Theory):')
    print(f'{"scenario":42s}  {"unit":>5}  {"python":>8}  {"mininet":>8}  {"theory":>8}  {"diff%":>7}')
    for row in rows:
        python_text = f'{row["python_sim"]:8.3f}' if row['python_sim'] is not None else '     n/a'
        mininet_text = f'{row["mininet_linux"]:8.3f}' if row['mininet_linux'] is not None else '     n/a'
        theory_text = f'{row["theory"]:8.3f}' if row['theory'] is not None else '     n/a'
        diff_text = f'{row["diff_py_vs_mn_pct"]:6.1f}%' if row['diff_py_vs_mn_pct'] is not None else '    n/a'
        print(f'{row["scenario"]:42s}  {row["unit"]:>5}  {python_text}  {mininet_text}  {theory_text}  {diff_text}')

    plot_ss_traces(mininet_dir, plots_dir)
    plot_comparison(rows, plots_dir)


if __name__ == '__main__':
    main()

import json
from pathlib import Path


def _get_plt():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    return plt


def plot_scenario(name: str, results_dir: Path, plots_dir: Path):
    plt = _get_plt()
    with open(results_dir / f'{name}_timeseries.json', encoding='utf-8') as f:
        data = json.load(f)
    with open(results_dir / f'{name}_summary.json', encoding='utf-8') as f:
        summary = json.load(f)

    flows = list(data.keys())
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    title = f'TCP Reno — {name}'
    if 'jains_fairness' in summary:
        title += f'  (Jain\'s Fairness = {summary["jains_fairness"]:.4f})'
    fig.suptitle(title, fontsize=15, fontweight='bold')

    for flow_key in flows:
        flow_id = int(flow_key.split('_')[1])
        cwnd_data = data[flow_key]['cwnd']
        ssthresh_data = data[flow_key]['ssthresh']
        rtt_data = data[flow_key]['rtt']

        axes[0, 0].plot([t for t, _ in cwnd_data], [c for _, c in cwnd_data], label=f'Flow {flow_id}', linewidth=1.3)
        axes[0, 1].plot([t for t, _ in ssthresh_data], [s for _, s in ssthresh_data], label=f'Flow {flow_id}', linewidth=1.3)
        axes[1, 0].plot([t for t, _ in rtt_data], [r * 1000.0 for _, r in rtt_data], label=f'Flow {flow_id}', linewidth=1.0)

    axes[0, 0].set_xlabel('Time (s)')
    axes[0, 0].set_ylabel('cwnd (segments)')
    axes[0, 0].set_title('Congestion Window (cwnd)')
    axes[0, 0].legend()
    axes[0, 0].grid(True, alpha=0.3)

    axes[0, 1].set_xlabel('Time (s)')
    axes[0, 1].set_ylabel('ssthresh (segments)')
    axes[0, 1].set_title('Slow Start Threshold (ssthresh)')
    axes[0, 1].legend()
    axes[0, 1].grid(True, alpha=0.3)

    axes[1, 0].set_xlabel('Time (s)')
    axes[1, 0].set_ylabel('RTT (ms)')
    axes[1, 0].set_title('Measured Round-Trip Time (Karn\'s Rule)')
    axes[1, 0].legend()
    axes[1, 0].grid(True, alpha=0.3)

    flow_ids = [f['flow_id'] for f in summary['flows']]
    throughputs = [f['throughput_mbps'] for f in summary['flows']]
    goodputs = [f['goodput_mbps'] for f in summary['flows']]

    x_pos = range(len(flow_ids))
    axes[1, 1].bar([p - 0.2 for p in x_pos], throughputs, width=0.4, label='Throughput', alpha=0.85)
    axes[1, 1].bar([p + 0.2 for p in x_pos], goodputs, width=0.4, label='Goodput', alpha=0.85)
    axes[1, 1].set_xlabel('Flow ID')
    axes[1, 1].set_ylabel('Rate (Mbps)')
    axes[1, 1].set_title('Throughput vs Goodput')
    axes[1, 1].set_xticks(list(x_pos))
    axes[1, 1].set_xticklabels([f'Flow {fid}' for fid in flow_ids])
    axes[1, 1].legend()
    axes[1, 1].grid(True, axis='y', alpha=0.3)

    plt.tight_layout()
    output_file = plots_dir / f'{name}.png'
    plt.savefig(output_file, dpi=180)
    plt.close()
    print(f'Saved: {output_file}')


def plot_validation_mathis_padhye(results_dir: Path, plots_dir: Path):
    path = results_dir / 'validation_mathis_padhye.json'
    if not path.exists():
        return
    plt = _get_plt()
    with open(path, encoding='utf-8') as f:
        payload = json.load(f)
    rows = payload['results']

    loss = [r['loss_rate'] * 100.0 for r in rows]
    sim_mean = [r['sim_tp_mean_mbps'] for r in rows]
    sim_std = [r['sim_tp_std_mbps'] for r in rows]
    mathis = [r['mathis_mbps'] for r in rows]
    padhye = [r['padhye_mbps'] for r in rows]
    err_mathis = [r['mathis_err_pct'] for r in rows]
    err_padhye = [r['padhye_err_pct'] for r in rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    fig.suptitle('TCP Reno Validation: Simulation (5 seeds) vs Analytical Models', fontsize=14, fontweight='bold')

    ax1.errorbar(loss, sim_mean, yerr=sim_std, fmt='o-', capsize=4, linewidth=2, label='Simulation (mean ± std)')
    ax1.plot(loss, mathis, 's--', linewidth=1.6, label='Mathis et al. (1997)')
    ax1.plot(loss, padhye, '^-.', linewidth=1.6, label='Padhye et al. (1998)')
    ax1.set_xscale('log')
    ax1.set_yscale('log')
    ax1.set_xlabel('Packet Loss Rate (%) [log scale]')
    ax1.set_ylabel('Throughput (Mbps) [log scale]')
    ax1.set_title('Throughput vs Loss Rate (BW=50 Mbps, RTT=100 ms)')
    ax1.legend()
    ax1.grid(True, which='both', alpha=0.3)

    x = range(len(loss))
    ax2.bar([i - 0.18 for i in x], err_mathis, width=0.36, label='Mathis (1997) % Error', alpha=0.85)
    ax2.bar([i + 0.18 for i in x], err_padhye, width=0.36, label='Padhye (1998) % Error', alpha=0.85)
    ax2.set_xticks(list(x))
    ax2.set_xticklabels([f'{p:.1f}%' for p in loss])
    ax2.set_xlabel('Packet Loss Rate (%)')
    ax2.set_ylabel('Relative Error (%)')
    ax2.set_title('Relative Error vs Simulation (Timeout Effect at High Loss)')
    ax2.legend()
    ax2.grid(True, axis='y', alpha=0.3)

    plt.tight_layout()
    out = plots_dir / 'validation_mathis_padhye.png'
    plt.savefig(out, dpi=180)
    plt.close()
    print(f'Saved: {out}')


def plot_sweep_4params(results_dir: Path, plots_dir: Path):
    path = results_dir / 'sweep_4params.json'
    if not path.exists():
        return
    plt = _get_plt()
    with open(path, encoding='utf-8') as f:
        sweeps = json.load(f)['sweeps']

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.5))
    fig.suptitle('TCP Reno 4-Parameter Sensitivity Analysis (5 seeds, mean ± std)', fontsize=14, fontweight='bold')

    # 1. Bandwidth
    bw_rows = sweeps['bandwidth']
    axes[0, 0].errorbar(
        [r['bandwidth_mbps'] for r in bw_rows],
        [r['total_tp_mean_mbps'] for r in bw_rows],
        yerr=[r['total_tp_std_mbps'] for r in bw_rows],
        fmt='o-', capsize=4, linewidth=1.8
    )
    axes[0, 0].set_xlabel('Bottleneck Bandwidth (Mbps)')
    axes[0, 0].set_ylabel('Throughput (Mbps)')
    axes[0, 0].set_title('1. Effect of Bottleneck Bandwidth (1 flow, RTT=100ms, 0.5% loss)')
    axes[0, 0].grid(True, alpha=0.3)

    # 2. RTT
    rtt_rows = sweeps['rtt']
    axes[0, 1].errorbar(
        [r['base_rtt_ms'] for r in rtt_rows],
        [r['total_tp_mean_mbps'] for r in rtt_rows],
        yerr=[r['total_tp_std_mbps'] for r in rtt_rows],
        fmt='s-', capsize=4, linewidth=1.8, color='tab:orange'
    )
    axes[0, 1].set_xlabel('Base RTT (ms)')
    axes[0, 1].set_ylabel('Throughput (Mbps)')
    axes[0, 1].set_title('2. Effect of RTT (1 flow, 10 Mbps, 1% loss) — T ∝ 1/RTT')
    axes[0, 1].grid(True, alpha=0.3)

    # 3. Packet Loss
    loss_rows = sweeps['loss']
    axes[1, 0].errorbar(
        [r['packet_loss_rate'] * 100.0 for r in loss_rows],
        [r['total_tp_mean_mbps'] for r in loss_rows],
        yerr=[r['total_tp_std_mbps'] for r in loss_rows],
        fmt='^-', capsize=4, linewidth=1.8, color='tab:red', label='Throughput'
    )
    axes[1, 0].plot(
        [r['packet_loss_rate'] * 100.0 for r in loss_rows],
        [r['total_gp_mean_mbps'] for r in loss_rows],
        'd--', linewidth=1.5, color='tab:green', label='Goodput'
    )
    axes[1, 0].set_xlabel('Packet Loss Rate (%)')
    axes[1, 0].set_ylabel('Rate (Mbps)')
    axes[1, 0].set_title('3. Effect of Packet Loss Rate (1 flow, 10 Mbps, RTT=100ms)')
    axes[1, 0].legend()
    axes[1, 0].grid(True, alpha=0.3)

    # 4. Flow Count (Throughput + Jain's Fairness on twin axis)
    fl_rows = sweeps['flows']
    nflows = [r['num_flows'] for r in fl_rows]
    ax4 = axes[1, 1]
    l1 = ax4.errorbar(
        nflows,
        [r['total_tp_mean_mbps'] for r in fl_rows],
        yerr=[r['total_tp_std_mbps'] for r in fl_rows],
        fmt='o-', capsize=4, linewidth=1.8, color='tab:blue', label='Aggregate Throughput'
    )
    l2 = ax4.plot(
        nflows,
        [r['per_flow_tp_mean_mbps'] for r in fl_rows],
        's--', linewidth=1.5, color='tab:cyan', label='Per-Flow Throughput'
    )
    ax4.set_xlabel('Number of Concurrent Flows')
    ax4.set_ylabel('Throughput (Mbps)')
    ax4.set_xticks(nflows)
    ax4.set_title('4. Effect of Flow Count (10 Mbps, RTT=100ms, 1% loss)')
    ax4.grid(True, alpha=0.3)

    ax4_r = ax4.twinx()
    l3 = ax4_r.plot(
        nflows,
        [r['fairness_mean'] for r in fl_rows],
        'D:', linewidth=1.8, color='tab:purple', label="Jain's Fairness Index"
    )
    ax4_r.set_ylabel("Jain's Fairness Index", color='tab:purple')
    ax4_r.set_ylim(0.5, 1.05)

    lines = [l1, l2[0], l3[0]]
    labels = ['Aggregate Throughput', 'Per-Flow Throughput', "Jain's Fairness Index"]
    ax4.legend(lines, labels, loc='center right')

    plt.tight_layout()
    out = plots_dir / 'sweep_4params.png'
    plt.savefig(out, dpi=180)
    plt.close()
    print(f'Saved: {out}')


def plot_fairness_studies(results_dir: Path, plots_dir: Path):
    path = results_dir / 'fairness_study.json'
    if not path.exists():
        return
    plt = _get_plt()
    with open(path, encoding='utf-8') as f:
        data = json.load(f)

    # 1. Staggered Join & Chiu-Jain AIMD Phase Plot
    st = data['staggered_aimd']
    gp0 = st['flow_0_goodput_series']
    gp1 = st['flow_1_goodput_series']
    times = [t for t, _ in gp0]
    x0 = [v for _, v in gp0]
    x1 = [v for _, v in gp1]
    bw = st['bandwidth_mbps']

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    fig.suptitle('AIMD Convergence & Chiu–Jain Phase Plot (Flow 1 joins at t = 5s)', fontsize=14, fontweight='bold')

    ax1.plot(times, x0, 'o-', markersize=3, linewidth=1.6, label='Flow 0 (starts t=0s)')
    ax1.plot(times, x1, 's-', markersize=3, linewidth=1.6, label='Flow 1 (starts t=5s)')
    ax1.axvline(5.0, color='gray', linestyle='--', alpha=0.7, label='Flow 1 joins')
    ax1.axhline(bw / 2.0, color='green', linestyle=':', alpha=0.7, label='Fair Share (5 Mbps)')
    ax1.set_xlabel('Time (s)')
    ax1.set_ylabel('Windowed Goodput (Mbps)')
    ax1.set_title('Goodput Convergence Over Time')
    ax1.legend()
    ax1.grid(True, alpha=0.3)

    # Phase plot for t >= 5s (when both flows are active)
    active_x0 = [a for t, a in zip(times, x0) if t >= 5.0]
    active_x1 = [b for t, b in zip(times, x1) if t >= 5.0]
    ax2.plot([0, bw], [bw, 0], 'r--', linewidth=1.4, label='Efficiency Line (x0 + x1 = 10 Mbps)')
    ax2.plot([0, bw], [0, bw], 'g:', linewidth=1.4, label='Fairness Line (x0 = x1)')
    ax2.plot(active_x0, active_x1, 'b.-', linewidth=1.2, markersize=5, alpha=0.8, label='Trajectory (t ≥ 5s)')
    if active_x0:
        ax2.scatter([active_x0[0]], [active_x1[0]], color='orange', s=70, zorder=5, label='Start (t=5s)')
        ax2.scatter([active_x0[-1]], [active_x1[-1]], color='darkblue', s=70, zorder=5, label='End (t=25s)')
    ax2.set_xlim(0, bw + 0.5)
    ax2.set_ylim(0, bw + 0.5)
    ax2.set_xlabel('Flow 0 Goodput x0 (Mbps)')
    ax2.set_ylabel('Flow 1 Goodput x1 (Mbps)')
    ax2.set_title('Chiu–Jain AIMD Phase Plot')
    ax2.legend(fontsize=8.5)
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    out1 = plots_dir / 'fairness_aimd_phase.png'
    plt.savefig(out1, dpi=180)
    plt.close()
    print(f'Saved: {out1}')

    # 2. RTT Unfairness
    ru = data['rtt_unfairness']
    ts = ru['sample_timeseries']
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    fig.suptitle(
        f'RTT Unfairness in TCP Reno (40 ms vs 160 ms) — Jain\'s Fairness = {ru["jains_fairness"]["mean"]:.3f}',
        fontsize=14, fontweight='bold'
    )

    ax1.plot([t for t, _ in ts['flow_0_cwnd']], [c for _, c in ts['flow_0_cwnd']], linewidth=1.2, label='Flow 0 (RTT = 40 ms)')
    ax1.plot([t for t, _ in ts['flow_1_cwnd']], [c for _, c in ts['flow_1_cwnd']], linewidth=1.2, label='Flow 1 (RTT = 160 ms)')
    ax1.set_xlabel('Time (s)')
    ax1.set_ylabel('cwnd (segments)')
    ax1.set_title('Congestion Window Evolution (Seed 42)')
    ax1.legend()
    ax1.grid(True, alpha=0.3)

    means = [ru['flow_0_tp']['mean'], ru['flow_1_tp']['mean']]
    stds = [ru['flow_0_tp']['std'], ru['flow_1_tp']['std']]
    bars = ax2.bar(['Flow 0\n(RTT = 40 ms)', 'Flow 1\n(RTT = 160 ms)'], means, yerr=stds, capsize=6,
                   color=['tab:blue', 'tab:orange'], alpha=0.85, width=0.5)
    ax2.set_ylabel('Throughput (Mbps)')
    ax2.set_title(
        f'5-Seed Throughput: T0/T1 = {ru["tp_ratio"]["mean"]:.2f} '
        f'(α = {ru["effective_alpha"]["mean"]:.2f}, RTT1/RTT0 = 4.0)',
        fontsize=10.5
    )
    for bar, m, s in zip(bars, means, stds):
        ax2.text(bar.get_x() + bar.get_width() / 2.0, m + s + 0.12, f'{m:.2f} ± {s:.2f}', ha='center', fontsize=10)
    ax2.set_ylim(0, max(means) + max(stds) + 0.8)
    ax2.grid(True, axis='y', alpha=0.3)

    plt.tight_layout()
    out2 = plots_dir / 'fairness_rtt_unfairness.png'
    plt.savefig(out2, dpi=180)
    plt.close()
    print(f'Saved: {out2}')


def plot_compare_variants(results_dir: Path, plots_dir: Path):
    path = results_dir / 'compare_variants.json'
    if not path.exists():
        return
    plt = _get_plt()
    with open(path, encoding='utf-8') as f:
        rows = json.load(f)['results']

    benchmarks = []
    for r in rows:
        if r['benchmark'] not in benchmarks:
            benchmarks.append(r['benchmark'])

    short_labels = {
        'high_bdp': 'High-BDP\n(50M, 0.1% loss)',
        'moderate_loss': 'Moderate Loss\n(10M, 1% loss)',
        'high_loss': 'High Loss\n(10M, 5% loss)',
        'two_flow_fairness': '2-Flow Total\n(10M, 1% loss)',
    }
    variants = ['tahoe', 'reno', 'cubic']
    colors = {'tahoe': 'tab:gray', 'reno': 'tab:blue', 'cubic': 'tab:green'}

    fig, ax = plt.subplots(figsize=(11, 5.5))
    x = list(range(len(benchmarks)))
    width = 0.25

    for idx, v in enumerate(variants):
        means = [next(r['tp_mean_mbps'] for r in rows if r['benchmark'] == b and r['variant'] == v) for b in benchmarks]
        stds = [next(r['tp_std_mbps'] for r in rows if r['benchmark'] == b and r['variant'] == v) for b in benchmarks]
        offset = (idx - 1) * width
        ax.bar([i + offset for i in x], means, width=width, yerr=stds, capsize=4,
               label=f'TCP {v.upper()}', color=colors[v], alpha=0.88)

    ax.set_xticks(x)
    ax.set_xticklabels([short_labels.get(b, b) for b in benchmarks])
    ax.set_ylabel('Throughput (Mbps)')
    ax.set_title('TCP Variant Comparison: Tahoe vs Reno (RFC 5681) vs CUBIC (RFC 9438) — 5 Seeds', fontweight='bold')
    ax.legend()
    ax.grid(True, axis='y', alpha=0.3)

    plt.tight_layout()
    out = plots_dir / 'compare_variants.png'
    plt.savefig(out, dpi=180)
    plt.close()
    print(f'Saved: {out}')


if __name__ == '__main__':
    project_root = Path(__file__).parent.parent
    results_dir = project_root / 'results'
    plots_dir = project_root / 'plots'
    plots_dir.mkdir(parents=True, exist_ok=True)

    for result_file in sorted(results_dir.glob('scenario_*_summary.json')):
        scenario_name = result_file.stem.replace('_summary', '')
        plot_scenario(scenario_name, results_dir, plots_dir)

    plot_validation_mathis_padhye(results_dir, plots_dir)
    plot_sweep_4params(results_dir, plots_dir)
    plot_fairness_studies(results_dir, plots_dir)
    plot_compare_variants(results_dir, plots_dir)

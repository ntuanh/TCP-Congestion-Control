"""Generate clean, standardized PNG figures for all Topic 10 experiments."""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.constants import MSS_BYTES, RTO_MIN_S
from src.metrics.theory import padhye_throughput_mbps


PALETTE = ['#1f77b4', '#e67e22', '#2ca02c', '#d62728']


def _get_plt():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        'font.size': 10,
        'axes.titlesize': 11,
        'axes.titleweight': 'bold',
        'axes.labelsize': 10,
        'axes.spines.top': False,
        'axes.spines.right': False,
        'axes.grid': True,
        'grid.alpha': 0.25,
        'grid.linestyle': '-',
        'legend.frameon': True,
        'legend.framealpha': 0.9,
        'legend.fontsize': 8.5,
    })
    return plt


def plot_scenario(name: str, results_dir: Path, plots_dir: Path) -> None:
    plt = _get_plt()
    with (results_dir / f'{name}_timeseries.json').open(encoding='utf-8') as handle:
        timeseries = json.load(handle)
    with (results_dir / f'{name}_summary.json').open(encoding='utf-8') as handle:
        summary = json.load(handle)

    config = summary['config']
    num_flows = config['num_flows']
    bw_mbps = config['bandwidth_mbps']
    base_rtt_ms = summary['base_rtt_ms']
    loss_pct = config['packet_loss_rate'] * 100.0
    queue_pkts = config['queue_size_packets']
    util_pct = summary['link']['utilization_pct']

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.2))
    label_map = {
        'scenario_light': 'Scenario Light (1 Flow, No Loss)',
        'scenario_medium': 'Scenario Medium (2 Flows, 1% Loss)',
        'scenario_heavy': 'Scenario Heavy (4 Flows, 5% Loss)',
    }
    subtitle = (
        f'BW={bw_mbps:.0f} Mbps | Base RTT={base_rtt_ms:.0f} ms | Queue={queue_pkts} pkts | '
        f'Loss={loss_pct:.0f}% | Utilization={util_pct:.1f}%'
    )
    if num_flows > 1:
        subtitle += f' | Jain\'s Fairness={summary["jains_fairness"]:.4f}'
    fig.suptitle(f'TCP Reno — {label_map.get(name, name)}\n{subtitle}', fontsize=12.5, fontweight='bold')

    flow_keys = sorted(timeseries.keys(), key=lambda k: int(k.split('_')[1]))
    show_ssthresh = num_flows <= 2
    line_width = 1.5 if num_flows == 1 else (1.2 if num_flows == 2 else 0.95)
    line_alpha = 0.95 if num_flows <= 2 else 0.78

    for idx, flow_key in enumerate(flow_keys):
        flow_id = int(flow_key.split('_')[1])
        color = PALETTE[idx % len(PALETTE)]
        cwnd_pts = timeseries[flow_key]['cwnd']
        ssth_pts = timeseries[flow_key]['ssthresh']
        rtt_pts = timeseries[flow_key]['rtt']
        gp_pts = timeseries[flow_key].get('goodput', [])

        axes[0, 0].plot(
            [t for t, _ in cwnd_pts],
            [c for _, c in cwnd_pts],
            color=color,
            linewidth=line_width,
            alpha=line_alpha,
            label=f'Flow {flow_id} cwnd',
        )
        if show_ssthresh:
            axes[0, 0].plot(
                [t for t, _ in ssth_pts],
                [s for _, s in ssth_pts],
                color=color,
                linestyle='--',
                linewidth=1.1,
                alpha=0.65,
                label=f'Flow {flow_id} ssthresh',
            )

        if gp_pts:
            axes[0, 1].plot(
                [t for t, _ in gp_pts],
                [v for _, v in gp_pts],
                color=color,
                linewidth=1.4 if num_flows <= 2 else 1.1,
                alpha=line_alpha,
                marker='o' if num_flows <= 2 else None,
                markersize=2.5,
                label=f'Flow {flow_id}',
            )

        axes[1, 0].plot(
            [t for t, _ in rtt_pts],
            [r * 1000.0 for _, r in rtt_pts],
            color=color,
            linewidth=1.1 if num_flows <= 2 else 0.85,
            alpha=line_alpha,
            label=f'Flow {flow_id}',
        )

    # Panel 1: cwnd & ssthresh
    axes[0, 0].set_xlabel('Time (s)')
    axes[0, 0].set_ylabel('Window (segments, MSS = 1460 B)')
    axes[0, 0].set_title('Congestion Window & ssthresh' if show_ssthresh else 'Congestion Window (cwnd)')
    axes[0, 0].set_ylim(bottom=0)
    if name == 'scenario_light':
        axes[0, 0].annotate('Slow Start', xy=(0.55, 25), xytext=(1.3, 18),
                            arrowprops={'arrowstyle': '->', 'color': '#444'}, fontsize=8.5)
        axes[0, 0].annotate('Congestion Avoidance', xy=(4.5, 100), xytext=(2.2, 138),
                            arrowprops={'arrowstyle': '->', 'color': '#444'}, fontsize=8.5)
        axes[0, 0].annotate('Fast Recovery', xy=(9.8, 72), xytext=(6.8, 38),
                            arrowprops={'arrowstyle': '->', 'color': '#444'}, fontsize=8.5)
    axes[0, 0].legend(ncol=2 if num_flows >= 2 else 1, loc='upper left')

    # Panel 2: Windowed Goodput
    ref_bw = bw_mbps / num_flows
    ref_label = f'Bottleneck ({bw_mbps:.0f} Mbps)' if num_flows == 1 else f'Fair Share ({ref_bw:.1f} Mbps)'
    axes[0, 1].axhline(ref_bw, color='#555555', linestyle='--', linewidth=1.1, label=ref_label)
    axes[0, 1].set_xlabel('Time (s)')
    axes[0, 1].set_ylabel('Goodput (Mbps)')
    axes[0, 1].set_title('Windowed Goodput Over Time')
    axes[0, 1].set_ylim(bottom=0)
    gp_loc = 'lower right' if name == 'scenario_light' else 'upper right'
    axes[0, 1].legend(ncol=2 if num_flows >= 3 else 1, loc=gp_loc)

    # Panel 3: Measured RTT
    axes[1, 0].axhline(base_rtt_ms, color='#555555', linestyle='--', linewidth=1.1, label=f'Base RTT ({base_rtt_ms:.0f} ms)')
    axes[1, 0].set_xlabel('Time (s)')
    axes[1, 0].set_ylabel('RTT (ms)')
    axes[1, 0].set_title('Measured RTT (Karn\'s Rule)')
    rtt_loc = 'upper left' if name == 'scenario_light' else 'upper right'
    axes[1, 0].legend(ncol=2 if num_flows >= 3 else 1, loc=rtt_loc)

    # Panel 4: Throughput vs Goodput summary bars
    flow_ids = [flow['flow_id'] for flow in summary['flows']]
    throughputs = [flow['throughput_mbps'] for flow in summary['flows']]
    goodputs = [flow['goodput_mbps'] for flow in summary['flows']]
    positions = list(range(len(flow_ids)))
    bar_w = 0.22 if num_flows == 1 else 0.34

    bars_tp = axes[1, 1].bar([p - bar_w / 2 for p in positions], throughputs, width=bar_w,
                             color=PALETTE[0], label='Throughput', alpha=0.9)
    bars_gp = axes[1, 1].bar([p + bar_w / 2 for p in positions], goodputs, width=bar_w,
                             color=PALETTE[1], label='Goodput', alpha=0.9)

    max_rate = max(throughputs + goodputs) if throughputs else 1.0
    for bar in list(bars_tp) + list(bars_gp):
        h = bar.get_height()
        axes[1, 1].text(bar.get_x() + bar.get_width() / 2.0, h + max_rate * 0.025,
                        f'{h:.2f}', ha='center', va='bottom', fontsize=8.5)

    axes[1, 1].set_xticks(positions)
    axes[1, 1].set_xticklabels([f'Flow {fid}' for fid in flow_ids])
    if num_flows == 1:
        axes[1, 1].set_xlim(-0.65, 0.65)
    axes[1, 1].set_ylim(0, max_rate * 1.28)
    axes[1, 1].set_ylabel('Rate (Mbps)')
    axes[1, 1].set_title('Throughput vs Goodput')
    axes[1, 1].legend(loc='upper right')

    total_fr = sum(f['fast_retransmits'] for f in summary['flows'])
    total_to = sum(f['timeouts'] for f in summary['flows'])
    info_text = (
        f'Drops: Queue={summary["link"]["queue_drops"]}, Random={summary["link"]["random_drops"]}\n'
        f'Events: FastRetrans={total_fr}, Timeout={total_to}'
    )
    axes[1, 1].text(
        0.02, 0.96, info_text, transform=axes[1, 1].transAxes,
        va='top', ha='left', fontsize=8.2,
        bbox={'boxstyle': 'round,pad=0.35', 'facecolor': '#f7f7f7', 'edgecolor': '#cccccc'},
    )

    plt.tight_layout(rect=(0, 0, 1, 0.94))
    output_file = plots_dir / f'{name}.png'
    plt.savefig(output_file, dpi=200)
    plt.close()
    print(f'Saved: {output_file}')


def plot_validation_mathis_padhye(results_dir: Path, plots_dir: Path) -> None:
    path = results_dir / 'validation_mathis_padhye.json'
    if not path.exists():
        return
    plt = _get_plt()
    with path.open(encoding='utf-8') as handle:
        rows = json.load(handle)['results']

    loss_pct = [r['loss_rate'] * 100.0 for r in rows]
    sim_mean = [r['sim_tp_mean_mbps'] for r in rows]
    sim_std = [r['sim_tp_std_mbps'] for r in rows]
    mathis = [r['mathis_mbps'] for r in rows]
    padhye = [r['padhye_mbps'] for r in rows]
    err_mathis = [r['mathis_err_pct'] for r in rows]
    err_padhye = [r['padhye_err_pct'] for r in rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2))
    fig.suptitle(
        'TCP Reno Analytical Validation: Simulation (5 seeds) vs Mathis (1997) & Padhye (1998)',
        fontsize=13, fontweight='bold',
    )

    ax1.errorbar(loss_pct, sim_mean, yerr=sim_std, fmt='o-', color=PALETTE[0], capsize=4,
                 linewidth=2.0, label='Simulation (mean ± std)')
    ax1.plot(loss_pct, mathis, 's--', color=PALETTE[1], linewidth=1.6, label='Mathis et al. (1997)')
    ax1.plot(loss_pct, padhye, '^-.', color=PALETTE[2], linewidth=1.6, label='Padhye et al. (1998)')
    ax1.set_xscale('log')
    ax1.set_yscale('log')
    ax1.set_xlabel('Packet Loss Rate (%) [log scale]')
    ax1.set_ylabel('Throughput (Mbps) [log scale]')
    ax1.set_title('Throughput vs Loss Rate (BW = 50 Mbps, Base RTT = 100 ms)')
    ax1.legend(loc='lower left')
    ax1.grid(True, which='both', alpha=0.25)

    positions = list(range(len(loss_pct)))
    bar_w = 0.36
    bars_m = ax2.bar([i - bar_w / 2 for i in positions], err_mathis, width=bar_w,
                     color=PALETTE[1], alpha=0.9, label='Mathis (1997) Error')
    bars_p = ax2.bar([i + bar_w / 2 for i in positions], err_padhye, width=bar_w,
                     color=PALETTE[2], alpha=0.9, label='Padhye (1998) Error')
    for bar in list(bars_m) + list(bars_p):
        h = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width() / 2.0, h + 0.5, f'{h:.1f}%',
                 ha='center', va='bottom', fontsize=8)

    ax2.set_xticks(positions)
    ax2.set_xticklabels([f'{p:.1f}%' for p in loss_pct])
    ax2.set_xlabel('Packet Loss Rate (%)')
    ax2.set_ylabel('Relative Error vs Simulation (%)')
    ax2.set_ylim(0, max(err_mathis + err_padhye) * 1.18)
    ax2.set_title('Model Error (Timeout Impact at High Loss)')
    ax2.legend(loc='upper left')

    plt.tight_layout(rect=(0, 0, 1, 0.94))
    output_file = plots_dir / 'validation_mathis_padhye.png'
    plt.savefig(output_file, dpi=200)
    plt.close()
    print(f'Saved: {output_file}')


def plot_sweep_4params(results_dir: Path, plots_dir: Path) -> None:
    path = results_dir / 'sweep_4params.json'
    if not path.exists():
        return
    plt = _get_plt()
    with path.open(encoding='utf-8') as handle:
        sweeps = json.load(handle)['sweeps']

    fig, axes = plt.subplots(2, 2, figsize=(13.8, 9.6))
    fig.suptitle('TCP Reno 4-Parameter Sensitivity Analysis (5 Seeds, Mean ± Std)', fontsize=13.5, fontweight='bold')

    # 1. Bottleneck Bandwidth: Loss = 0% vs Loss = 0.5%
    bw_noloss = sweeps['bandwidth_noloss']
    bw_loss = sweeps['bandwidth']
    bws = [r['bandwidth_mbps'] for r in bw_noloss]
    tp_noloss = [r['throughput_mbps_mean'] for r in bw_noloss]
    tp_loss = [r['throughput_mbps_mean'] for r in bw_loss]
    std_loss = [r['throughput_mbps_std'] for r in bw_loss]

    axes[0, 0].plot(bws, tp_noloss, 'o-', color=PALETTE[0], linewidth=2.0, label='Loss = 0% (BW-limited)')
    axes[0, 0].errorbar(bws, tp_loss, yerr=std_loss, fmt='s--', color=PALETTE[1], capsize=4,
                        linewidth=1.8, label='Loss = 0.5% (Loss-limited)')
    for x_val, y_val in zip(bws, tp_noloss):
        axes[0, 0].text(x_val, y_val + 0.8, f'{y_val:.1f}', ha='center', fontsize=8.5, color=PALETTE[0])
    axes[0, 0].set_xlabel('Bottleneck Bandwidth (Mbps)')
    axes[0, 0].set_ylabel('Throughput (Mbps)')
    axes[0, 0].set_ylim(0, max(tp_noloss) * 1.18)
    axes[0, 0].set_title('1. Bottleneck Bandwidth (1 flow, RTT = 100 ms)')
    axes[0, 0].legend(loc='upper left')

    # 2. Base RTT + Padhye reference
    rtt_rows = sweeps['rtt']
    rtts = [r['base_rtt_ms'] for r in rtt_rows]
    rtt_tp = [r['throughput_mbps_mean'] for r in rtt_rows]
    rtt_std = [r['throughput_mbps_std'] for r in rtt_rows]
    padhye_ref = [padhye_throughput_mbps(r / 1000.0, 0.01, RTO_MIN_S, MSS_BYTES, b=1) for r in rtts]

    axes[0, 1].errorbar(rtts, rtt_tp, yerr=rtt_std, fmt='s-', color=PALETTE[1], capsize=4,
                        linewidth=2.0, label='Simulation (mean ± std)')
    axes[0, 1].plot(rtts, padhye_ref, '^--', color=PALETTE[2], linewidth=1.5, label='Padhye Theory (∝ 1/RTT)')
    for x_val, y_val, s_val in zip(rtts, rtt_tp, rtt_std):
        axes[0, 1].text(x_val, y_val + s_val + 0.18, f'{y_val:.2f}', ha='center', fontsize=8.5)
    axes[0, 1].set_xlabel('Base RTT (ms)')
    axes[0, 1].set_ylabel('Throughput (Mbps)')
    axes[0, 1].set_ylim(0, max(rtt_tp + padhye_ref) * 1.18)
    axes[0, 1].set_title('2. Base RTT (1 flow, BW = 10 Mbps, Loss = 1%)')
    axes[0, 1].legend(loc='upper right')

    # 3. Packet Loss Rate
    loss_rows = sweeps['loss']
    losses = [r['packet_loss_rate'] * 100.0 for r in loss_rows]
    loss_tp = [r['throughput_mbps_mean'] for r in loss_rows]
    loss_std = [r['throughput_mbps_std'] for r in loss_rows]
    loss_gp = [r['goodput_mbps_mean'] for r in loss_rows]

    axes[1, 0].errorbar(losses, loss_tp, yerr=loss_std, fmt='^-', color=PALETTE[3], capsize=4,
                        linewidth=2.0, label='Throughput')
    axes[1, 0].plot(losses, loss_gp, 'd--', color=PALETTE[2], linewidth=1.5, label='Goodput')
    for x_val, y_val in zip(losses, loss_tp):
        if x_val == 0:
            offset_x, offset_y = 0.35, 0.25
        elif x_val == 0.5:
            offset_x, offset_y = 0.55, 0.28
        else:
            offset_x, offset_y = 0.0, 0.32
        axes[1, 0].text(x_val + offset_x, y_val + offset_y, f'{y_val:.2f}', ha='center', fontsize=8.2)
    axes[1, 0].set_xlabel('Packet Loss Rate (%)')
    axes[1, 0].set_ylabel('Rate (Mbps)')
    axes[1, 0].set_ylim(0, max(loss_tp) * 1.15)
    axes[1, 0].set_title('3. Packet Loss Rate (1 flow, BW = 10 Mbps, RTT = 100 ms)')
    axes[1, 0].legend(loc='upper right')

    # 4. Concurrent Flow Count (with non-overlapping legend)
    flow_rows = sweeps['flows']
    nflows = [r['num_flows'] for r in flow_rows]
    agg_tp = [r['throughput_mbps_mean'] for r in flow_rows]
    agg_std = [r['throughput_mbps_std'] for r in flow_rows]
    per_tp = [r['per_flow_throughput_mbps_mean'] for r in flow_rows]
    fairness = [r['jains_fairness_mean'] for r in flow_rows]

    ax4 = axes[1, 1]
    l1 = ax4.errorbar(nflows, agg_tp, yerr=agg_std, fmt='o-', color=PALETTE[0], capsize=4,
                      linewidth=2.0, label='Aggregate Throughput (Mbps)')
    l2 = ax4.plot(nflows, per_tp, 's--', color='#17becf', linewidth=1.6, label='Per-Flow Throughput (Mbps)')
    ax4.set_xlabel('Number of Concurrent Flows')
    ax4.set_ylabel('Throughput (Mbps)')
    ax4.set_xticks(nflows)
    ax4.set_ylim(0, 10.6)
    ax4.set_title('4. Concurrent Flow Count (BW = 10 Mbps, RTT = 100 ms, Loss = 1%)')

    ax4_r = ax4.twinx()
    ax4_r.spines['top'].set_visible(False)
    l3 = ax4_r.plot(nflows, fairness, 'D:', color='#9467bd', linewidth=1.8, label="Jain's Fairness Index")
    ax4_r.set_ylabel("Jain's Fairness Index", color='#9467bd')
    ax4_r.set_ylim(0.5, 1.08)
    ax4_r.grid(False)

    ax4.legend([l1, l2[0], l3[0]], [l1.get_label(), l2[0].get_label(), l3[0].get_label()],
               loc='upper left', bbox_to_anchor=(0.01, 0.80))

    plt.tight_layout(rect=(0, 0, 1, 0.95))
    output_file = plots_dir / 'sweep_4params.png'
    plt.savefig(output_file, dpi=200)
    plt.close()
    print(f'Saved: {output_file}')


def plot_fairness_studies(results_dir: Path, plots_dir: Path) -> None:
    path = results_dir / 'fairness_study.json'
    if not path.exists():
        return
    plt = _get_plt()
    with path.open(encoding='utf-8') as handle:
        data = json.load(handle)

    # 1. Staggered Join & Chiu-Jain AIMD Phase Plot
    staggered = data['staggered_aimd']
    gp0 = staggered['flow_0_goodput_series']
    gp1 = staggered['flow_1_goodput_series']
    times = [t for t, _ in gp0]
    x0 = [v for _, v in gp0]
    x1 = [v for _, v in gp1]
    bw = staggered['bandwidth_mbps']

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.3))
    fig.suptitle('AIMD Convergence & Chiu–Jain Phase Plot (BW = 10 Mbps, Flow 1 Joins at t = 5 s)',
                 fontsize=13, fontweight='bold')

    ax1.plot(times, x0, 'o-', color=PALETTE[0], markersize=3, linewidth=1.6, label='Flow 0 (t = 0 s)')
    ax1.plot(times, x1, 's-', color=PALETTE[1], markersize=3, linewidth=1.6, label='Flow 1 (t = 5 s)')
    ax1.axvline(5.0, color='#666666', linestyle='--', linewidth=1.1, label='Flow 1 joins')
    ax1.axhline(bw / 2.0, color=PALETTE[2], linestyle=':', linewidth=1.4, label='Fair Share (5 Mbps)')
    ax1.set_xlabel('Time (s)')
    ax1.set_ylabel('Windowed Goodput (Mbps)')
    ax1.set_ylim(0, bw + 0.8)
    ax1.set_title('Goodput Convergence Over Time')
    ax1.legend(loc='upper right')

    active_x0 = [a for t, a in zip(times, x0) if t >= 5.0]
    active_x1 = [b for t, b in zip(times, x1) if t >= 5.0]
    ax2.plot([0, bw], [bw, 0], '--', color=PALETTE[3], linewidth=1.4, label='Efficiency (x0 + x1 = 10 Mbps)')
    ax2.plot([0, bw], [0, bw], ':', color=PALETTE[2], linewidth=1.4, label='Fairness (x0 = x1)')
    ax2.plot(active_x0, active_x1, '.-', color=PALETTE[0], linewidth=1.1, markersize=4, alpha=0.8,
             label='Trajectory (t ≥ 5 s)')
    if active_x0:
        ax2.scatter([active_x0[0]], [active_x1[0]], color=PALETTE[1], s=75, zorder=5, label='Join (t = 5 s)')
        ax2.scatter([active_x0[-1]], [active_x1[-1]], color='#0b3d91', s=75, zorder=5, label='End (t = 25 s)')
        ax2.scatter([bw / 2.0], [bw / 2.0], marker='*', color=PALETTE[2], s=140, zorder=6, label='Optimal (5, 5)')
    ax2.set_xlim(0, bw + 0.5)
    ax2.set_ylim(0, bw + 0.5)
    ax2.set_xlabel('Flow 0 Goodput x0 (Mbps)')
    ax2.set_ylabel('Flow 1 Goodput x1 (Mbps)')
    ax2.set_title('Chiu–Jain AIMD Phase Plot')
    ax2.legend(loc='upper right', fontsize=8.2)

    plt.tight_layout(rect=(0, 0, 1, 0.94))
    out1 = plots_dir / 'fairness_aimd_phase.png'
    plt.savefig(out1, dpi=200)
    plt.close()
    print(f'Saved: {out1}')

    # 2. RTT Unfairness
    unfair = data['rtt_unfairness']
    ts = unfair['sample_timeseries']
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2))
    fig.suptitle(
        f'RTT Unfairness in TCP Reno (40 ms vs 160 ms, 5 Seeds) — Jain\'s Fairness = {unfair["jains_fairness"]["mean"]:.3f}',
        fontsize=13, fontweight='bold',
    )

    ax1.plot([t for t, _ in ts['flow_0_cwnd']], [c for _, c in ts['flow_0_cwnd']],
             color=PALETTE[0], linewidth=1.1, alpha=0.9, label='Flow 0 (Base RTT = 40 ms)')
    ax1.plot([t for t, _ in ts['flow_1_cwnd']], [c for _, c in ts['flow_1_cwnd']],
             color=PALETTE[1], linewidth=1.2, alpha=0.9, label='Flow 1 (Base RTT = 160 ms)')
    ax1.set_xlabel('Time (s)')
    ax1.set_ylabel('cwnd (segments)')
    ax1.set_ylim(bottom=0)
    ax1.set_title('Congestion Window Evolution (Seed 42)')
    ax1.legend(loc='upper right')

    means = [unfair['flow_0_tp']['mean'], unfair['flow_1_tp']['mean']]
    stds = [unfair['flow_0_tp']['std'], unfair['flow_1_tp']['std']]
    bars = ax2.bar(['Flow 0\n(RTT = 40 ms)', 'Flow 1\n(RTT = 160 ms)'], means, yerr=stds, capsize=6,
                   color=[PALETTE[0], PALETTE[1]], alpha=0.9, width=0.44)
    ax2.set_ylabel('Throughput (Mbps)')
    ax2.set_title('5-Seed Mean Throughput Comparison')
    for bar, mean_val, std_val in zip(bars, means, stds):
        ax2.text(bar.get_x() + bar.get_width() / 2.0, mean_val + std_val + 0.14,
                 f'{mean_val:.2f} ± {std_val:.2f} Mbps', ha='center', fontsize=9.5)
    ax2.set_ylim(0, max(means) + max(stds) + 1.0)

    summary_box = (
        f'Observed T0 / T1 = {unfair["tp_ratio"]["mean"]:.2f}\n'
        f'Theory RTT1 / RTT0 = 4.00\n'
        f'Effective α = {unfair["effective_alpha"]["mean"]:.2f}'
    )
    ax2.text(
        0.96, 0.94, summary_box, transform=ax2.transAxes,
        va='top', ha='right', fontsize=8.8,
        bbox={'boxstyle': 'round,pad=0.4', 'facecolor': '#f7f7f7', 'edgecolor': '#cccccc'},
    )

    plt.tight_layout(rect=(0, 0, 1, 0.93))
    out2 = plots_dir / 'fairness_rtt_unfairness.png'
    plt.savefig(out2, dpi=200)
    plt.close()
    print(f'Saved: {out2}')


def plot_compare_variants(results_dir: Path, plots_dir: Path) -> None:
    path = results_dir / 'compare_variants.json'
    if not path.exists():
        return
    plt = _get_plt()
    with path.open(encoding='utf-8') as handle:
        rows = json.load(handle)['results']

    benchmarks = []
    for row in rows:
        if row['benchmark'] not in benchmarks:
            benchmarks.append(row['benchmark'])

    labels = {
        'high_bdp': 'High-BDP\n(50 Mbps, 0.1% loss)',
        'moderate_loss': 'Moderate Loss\n(10 Mbps, 1% loss)',
        'high_loss': 'High Loss\n(10 Mbps, 5% loss)',
        'two_flow_fairness': '2-Flow Aggregate\n(10 Mbps, 1% loss)',
    }
    variants = ['tahoe', 'reno', 'cubic']
    colors = {'tahoe': '#7f7f7f', 'reno': PALETTE[0], 'cubic': PALETTE[2]}

    fig, ax = plt.subplots(figsize=(11.5, 5.4))
    positions = list(range(len(benchmarks)))
    width = 0.25
    all_tops = []

    for idx, variant in enumerate(variants):
        means = [next(r['throughput_mbps_mean'] for r in rows if r['benchmark'] == b and r['variant'] == variant)
                 for b in benchmarks]
        stds = [next(r['throughput_mbps_std'] for r in rows if r['benchmark'] == b and r['variant'] == variant)
                for b in benchmarks]
        offset = (idx - 1) * width
        bars = ax.bar([i + offset for i in positions], means, width=width, yerr=stds, capsize=4,
                      label=f'TCP {variant.upper()}', color=colors[variant], alpha=0.9)
        for bar, mean_val, std_val in zip(bars, means, stds):
            top = mean_val + std_val
            all_tops.append(top)
            ax.text(bar.get_x() + bar.get_width() / 2.0, top + 0.10, f'{mean_val:.2f}',
                    ha='center', va='bottom', fontsize=8.3)

    ax.set_xticks(positions)
    ax.set_xticklabels([labels.get(b, b) for b in benchmarks])
    ax.set_ylabel('Throughput (Mbps)')
    ax.set_ylim(0, max(all_tops) * 1.15)
    ax.set_title('TCP Variant Comparison: Tahoe vs Reno (RFC 5681) vs CUBIC (RFC 9438) — 5 Seeds',
                 fontweight='bold')
    ax.legend(loc='upper right')

    plt.tight_layout()
    output_file = plots_dir / 'compare_variants.png'
    plt.savefig(output_file, dpi=200)
    plt.close()
    print(f'Saved: {output_file}')


def main() -> None:
    results_dir = PROJECT_ROOT / 'results'
    plots_dir = PROJECT_ROOT / 'plots'
    plots_dir.mkdir(parents=True, exist_ok=True)

    for result_file in sorted(results_dir.glob('scenario_*_summary.json')):
        scenario_name = result_file.stem.replace('_summary', '')
        plot_scenario(scenario_name, results_dir, plots_dir)

    plot_validation_mathis_padhye(results_dir, plots_dir)
    plot_sweep_4params(results_dir, plots_dir)
    plot_fairness_studies(results_dir, plots_dir)
    plot_compare_variants(results_dir, plots_dir)


if __name__ == '__main__':
    main()

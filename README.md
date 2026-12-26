# TCP Congestion Control Simulator

A discrete-event Python simulator for **TCP Congestion Control** (**TCP Tahoe**, **TCP Reno** per RFC 5681 / RFC 6298, and **TCP CUBIC** per RFC 9438), with analytical model validation (**BDP**, **Mathis 1997**, **Padhye 1998**, **Chiu–Jain AIMD**), multi-seed experiment suites, and optional **Mininet + Wireshark** Linux kernel emulation.

## Setup

Requires Python >= 3.10. Core simulation uses the Python standard library only; `matplotlib` and `pytest` are optional dependencies for plotting and running tests.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[plot,test]"
```

## Usage

```bash
# Quick single-flow demo (10s)
.venv/bin/python demo/run_demo.py

# Run baseline scenarios (configs/scenario_*.yaml) and configured experiments (configs/experiments.json)
.venv/bin/python src/experiments/run_all.py
.venv/bin/python src/experiments/validate_theory.py
.venv/bin/python src/experiments/sweep_parameters.py
.venv/bin/python src/experiments/fairness_study.py
.venv/bin/python src/experiments/compare_variants.py

# Generate PNG plots in plots/
.venv/bin/python plots/plot_all.py

# Run unit tests
.venv/bin/python -m pytest tests/ -v
```

## Mininet + Wireshark Emulation (Optional — Linux)

To cross-validate the Python simulator against real Linux kernel TCP (`reno`, `cubic`, `bbr`) and capture `.pcap` traces for Wireshark:

```bash
sudo apt update && sudo apt install -y mininet iperf3 tshark wireshark
sudo modprobe tcp_bbr  # optional: enable BBR in the Linux kernel

# Run Mininet Dumbbell scenarios (records ss -tin CSV, summary JSON, and demo/traces/*.pcap)
sudo python3 src/emulation/runner.py --duration 10

# Compare Python Simulator vs Mininet Linux Kernel vs Theory and generate plots
.venv/bin/python src/emulation/compare.py
```

See [docs/wireshark.md](docs/wireshark.md) for Wireshark display filters and TCP Stream Graph instructions.

## Scenarios & Metrics

| Scenario | Config | Flows | Bandwidth | Propagation Delay (1-way) | Base RTT | Queue Size | Loss | Duration | Seed |
|----------|--------|-------|-----------|---------------------------|----------|------------|------|----------|------|
| Light    | `configs/scenario_light.yaml`  | 1 | 10 Mbps | 50 ms  | 100 ms | 50 pkts | 0% | 10 s | 42  |
| Medium   | `configs/scenario_medium.yaml` | 2 | 10 Mbps | 50 ms  | 100 ms | 30 pkts | 1% | 20 s | 123 |
| Heavy    | `configs/scenario_heavy.yaml`  | 4 | 10 Mbps | 100 ms | 200 ms | 20 pkts | 5% | 30 s | 999 |

- **Theory Validation (`validate_theory.py`):** 5-seed TCP Reno throughput vs. Mathis (1997) and Padhye (1998) across $p \in [0.001, 0.10]$.
- **4-Parameter Sweep (`sweep_parameters.py`):** 5-seed sensitivity across Bottleneck Bandwidth (0% & 0.5% loss), Base RTT, Packet Loss Rate, and Flow Count (1–8 flows).
- **Fairness Study (`fairness_study.py`):** Staggered join with Chiu–Jain AIMD phase plot, and per-flow RTT unfairness (40 ms vs. 160 ms).
- **Variant Comparison (`compare_variants.py`):** 5-seed comparison of TCP Tahoe, Reno, and CUBIC across High-BDP, Moderate/High Loss, and 2-flow fairness.

**Standardized Metrics:** `cwnd` / `ssthresh` (segments, `MSS = 1460 B`), `throughput_mbps` / `goodput_mbps` (Mbps), `utilization_pct` (%), `base_rtt_ms` / `avg_rtt_ms` (ms, Karn's rule), `queue_drops` / `random_drops`, `fast_retransmits` / `timeouts`, and `jains_fairness` (`[0, 1]`).

## Plots

### Theory Validation: Simulation vs. Mathis (1997) & Padhye (1998)

![Theory Validation](plots/validation_mathis_padhye.png)

### 4-Parameter Sensitivity Sweep (5 Seeds)

![4-Parameter Sweep](plots/sweep_4params.png)

### AIMD Convergence & Chiu–Jain Phase Plot

![AIMD Phase Plot](plots/fairness_aimd_phase.png)

### RTT Unfairness (40 ms vs. 160 ms)

![RTT Unfairness](plots/fairness_rtt_unfairness.png)

### TCP Tahoe vs. Reno vs. CUBIC

![Variant Comparison](plots/compare_variants.png)

### Base Scenarios (Light / Medium / Heavy)

![Scenario Light](plots/scenario_light.png)
![Scenario Medium](plots/scenario_medium.png)
![Scenario Heavy](plots/scenario_heavy.png)

For full numerical tables and Vietnamese analysis, see [results/RESULTS_SUMMARY.md](results/RESULTS_SUMMARY.md).

## Model Limitations

- Single shared bottleneck link with a FIFO Drop-Tail queue (no multi-hop routing or AQM such as RED/CoDel).
- Simplified receiver sends immediate cumulative ACKs (no Delayed ACK or SACK); the reverse ACK path incurs propagation delay only.
- Random channel packet loss is i.i.d. Bernoulli (no bursty Gilbert–Elliott loss); `rwnd` defaults to infinite unless configured.

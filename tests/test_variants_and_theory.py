import math
import random
from src.simulator.scheduler import EventScheduler
from src.simulator.simulation import Simulation
from src.network.link import BottleneckLink
from src.metrics.collector import MetricsCollector, compute_mean_std_ci
from src.metrics.theory import (
    compute_bdp_bytes,
    compute_bdp_segments,
    compute_link_utilization,
    mathis_throughput_mbps,
    padhye_throughput_mbps,
    relative_error_pct,
    rtt_unfairness_analysis,
)
from src.tcp_variants import TCPTahoe, TCPReno, TCPCubic


def test_tahoe_resets_cwnd_on_3_dup_acks():
    scheduler = EventScheduler()
    link = BottleneckLink(10, 50, 100, packet_loss_rate=0.0, rng=random.Random(1), scheduler=scheduler)
    metrics = MetricsCollector()
    tahoe = TCPTahoe(0, scheduler, link, metrics, initial_cwnd=10, initial_ssthresh=64)
    tahoe.cwnd = 20.0
    tahoe.last_ack = 5
    tahoe.next_seq = 15

    # Simulate 3 duplicate ACKs for seq 5
    for _ in range(3):
        tahoe._handle_ack_arrival(5)

    assert tahoe.in_fast_recovery is False
    assert tahoe.ssthresh == 10.0
    assert tahoe.cwnd == 1.0
    assert tahoe.fast_retransmit_count == 1


def test_reno_fast_recovery_on_3_dup_acks():
    scheduler = EventScheduler()
    link = BottleneckLink(10, 50, 100, packet_loss_rate=0.0, rng=random.Random(1), scheduler=scheduler)
    metrics = MetricsCollector()
    reno = TCPReno(0, scheduler, link, metrics, initial_cwnd=10, initial_ssthresh=64)
    reno.cwnd = 20.0
    reno.last_ack = 5
    reno.next_seq = 15

    for _ in range(3):
        reno._handle_ack_arrival(5)

    assert reno.in_fast_recovery is True
    assert reno.ssthresh == 10.0
    assert reno.cwnd == 13.0  # ssthresh + 3

    # 4th dup ACK inflates cwnd by +1
    reno._handle_ack_arrival(5)
    assert reno.cwnd == 14.0

    # New ACK exits Fast Recovery back to ssthresh
    reno._handle_ack_arrival(10)
    assert reno.in_fast_recovery is False
    assert reno.cwnd == 10.0


def test_cubic_multiplicative_decrease_and_high_bdp():
    scheduler = EventScheduler()
    link = BottleneckLink(50, 50, 200, packet_loss_rate=0.0, rng=random.Random(1), scheduler=scheduler)
    metrics = MetricsCollector()
    cubic = TCPCubic(0, scheduler, link, metrics, initial_cwnd=20, initial_ssthresh=64)
    cubic.cwnd = 100.0
    cubic.last_ack = 5
    cubic.next_seq = 50

    for _ in range(3):
        cubic._handle_ack_arrival(5)

    assert cubic.in_fast_recovery is True
    assert math.isclose(cubic.ssthresh, 70.0, rel_tol=1e-6)  # BETA_CUBIC (0.7) * 100
    assert math.isclose(cubic.cwnd, 73.0, rel_tol=1e-6)

    from src.constants import ALPHA_CUBIC
    assert math.isclose(ALPHA_CUBIC, 0.9 / 1.7, rel_tol=1e-9)

    # On High-BDP (50 Mbps, 100ms RTT) with 0.1% loss, CUBIC should outperform Reno
    sim_reno = Simulation(1, 50, 50, 200, packet_loss_rate=0.001, seed=42, variant='reno')
    sim_reno.run(duration=20.0)
    tp_reno = sim_reno.get_results()['flows'][0]['throughput_mbps']

    sim_cubic = Simulation(1, 50, 50, 200, packet_loss_rate=0.001, seed=42, variant='cubic')
    sim_cubic.run(duration=20.0)
    tp_cubic = sim_cubic.get_results()['flows'][0]['throughput_mbps']

    assert tp_cubic > tp_reno, f"Expected CUBIC ({tp_cubic:.2f}) > Reno ({tp_reno:.2f}) on High-BDP"


    # Fast convergence when cwnd < w_last_max: W_max = cwnd * (1 + BETA_CUBIC) / 2 = 0.85 * cwnd
    cubic.w_last_max = 120.0
    cubic.cwnd = 100.0
    cubic.in_fast_recovery = False
    cubic.dup_ack_count = 0
    cubic.last_ack = 10
    cubic.next_seq = 50
    for _ in range(3):
        cubic._handle_ack_arrival(10)
    assert math.isclose(cubic.w_max, 85.0, rel_tol=1e-6)
    assert math.isclose(cubic.ssthresh, 70.0, rel_tol=1e-6)


def test_karns_rule_skips_cumulative_ack_with_retransmission():
    scheduler = EventScheduler()
    link = BottleneckLink(10, 50, 100, packet_loss_rate=0.0, rng=random.Random(1), scheduler=scheduler)
    metrics = MetricsCollector()
    reno = TCPReno(0, scheduler, link, metrics)

    reno.last_ack = 0
    reno.next_seq = 3
    reno.send_times = {0: 0.0, 1: 0.01, 2: 0.02}
    reno.retransmitted_seqs = {0}

    scheduler.run(until=0.12)
    reno._handle_ack_arrival(3)  # Cumulative ACK covering retransmitted segment 0

    assert len(metrics.get_rtt_history(0)) == 0

    # Non-retransmitted segment 3 should sample RTT normally
    reno.send_times[3] = 0.12
    reno.next_seq = 4
    scheduler.run(until=0.22)
    reno._handle_ack_arrival(4)
    rtts = metrics.get_rtt_history(0)
    assert len(rtts) == 1
    assert math.isclose(rtts[0][1], 0.10, rel_tol=1e-6)


def test_rwnd_caps_effective_window():
    sim = Simulation(1, 10, 50, 100, packet_loss_rate=0.0, seed=42, variant='reno', rwnd=5)
    sim.run(duration=5.0)
    res = sim.get_results()
    # With rwnd=5 segments (~7300 B) and RTT=100ms, max throughput ~= 0.58 Mbps
    assert res['flows'][0]['throughput_mbps'] < 0.7


def test_per_flow_rtt_unfairness():
    sim = Simulation(
        num_flows=2,
        bandwidth_mbps=10,
        propagation_delay_ms=20,
        queue_size_packets=40,
        packet_loss_rate=0.0,
        seed=42,
        flow_configs=[
            {'propagation_delay_ms': 20},  # base RTT 40ms
            {'propagation_delay_ms': 80},  # base RTT 160ms
        ]
    )
    sim.run(duration=20.0)
    res = sim.get_results()
    tp0 = res['flows'][0]['throughput_mbps']
    tp1 = res['flows'][1]['throughput_mbps']
    assert tp0 > tp1 * 1.5, f"Shorter RTT flow ({tp0:.2f}) should dominate longer RTT flow ({tp1:.2f})"


def test_staggered_start_and_drop_separation():
    sim = Simulation(
        num_flows=2,
        bandwidth_mbps=10,
        propagation_delay_ms=50,
        queue_size_packets=30,
        packet_loss_rate=0.01,
        seed=42,
        flow_configs=[
            {'start_time': 0.0},
            {'start_time': 5.0},
        ]
    )
    sim.run(duration=15.0)
    res = sim.get_results()
    # Flow 1 should have no cwnd events before t=5.0s
    f1_times = [t for t, _ in res['flows'][1]['cwnd_history']]
    assert min(f1_times) >= 5.0
    assert res['link']['packets_dropped'] == res['link']['queue_drops'] + res['link']['random_drops']


def test_analytical_models_mathis_padhye_bdp():
    # BDP for 10 Mbps * 0.1s = 125,000 bytes ~= 85.62 segments
    assert math.isclose(compute_bdp_bytes(10.0, 0.1), 125000.0, rel_tol=1e-9)
    assert math.isclose(compute_bdp_segments(10.0, 0.1, 1460), 125000.0 / 1460.0, rel_tol=1e-9)
    assert math.isclose(compute_link_utilization([4.0, 5.0], 10.0), 0.9, rel_tol=1e-9)

    # Padhye includes timeout overhead, so Padhye <= Mathis for all p > 0
    for p in [0.001, 0.01, 0.05, 0.10]:
        t_mathis = mathis_throughput_mbps(rtt_s=0.1, loss_rate=p, mss=1460, b=1)
        t_padhye = padhye_throughput_mbps(rtt_s=0.1, loss_rate=p, rto_s=0.2, mss=1460, b=1)
        assert t_padhye <= t_mathis
        assert t_padhye > 0

    assert math.isclose(relative_error_pct(9.0, 10.0), 10.0, rel_tol=1e-9)

    unfair = rtt_unfairness_analysis(tp1_mbps=8.0, tp2_mbps=2.0, rtt1_s=0.04, rtt2_s=0.16)
    assert math.isclose(unfair['observed_tp_ratio'], 4.0, rel_tol=1e-9)
    assert math.isclose(unfair['rtt_ratio_linear'], 4.0, rel_tol=1e-9)
    assert math.isclose(unfair['effective_alpha'], 1.0, rel_tol=1e-9)

    stats = compute_mean_std_ci([1.0, 2.0, 3.0, 4.0, 5.0])
    assert math.isclose(stats['mean'], 3.0, rel_tol=1e-9)
    assert stats['std'] > 0 and stats['ci95'] > 0

import random
from src.simulator.scheduler import EventScheduler
from src.network.link import BottleneckLink
from src.tcp_variants.reno import TCPReno
from src.metrics.collector import MetricsCollector


def test_slow_start_exponential_growth():
    rng = random.Random(42)
    scheduler = EventScheduler()
    link = BottleneckLink(bandwidth_mbps=10, propagation_delay_ms=50,
                          queue_size_packets=100, rng=rng, scheduler=scheduler)
    metrics = MetricsCollector()

    tcp = TCPReno(flow_id=0, scheduler=scheduler, link=link, metrics=metrics,
                  initial_cwnd=1, initial_ssthresh=64)
    tcp.start()
    scheduler.run(until=5.0)

    cwnd_history = metrics.get_cwnd_history(0)
    assert len(cwnd_history) > 0

    # Sample cwnd once per RTT (~0.101s) at mid-RTT points: 0.05s, 0.15s, 0.25s, 0.35s, 0.45s
    rtt_samples = []
    for sample_t in [0.05, 0.15, 0.25, 0.35, 0.45]:
        vals = [cwnd for t, cwnd in cwnd_history if t <= sample_t]
        assert len(vals) > 0
        rtt_samples.append(vals[-1])

    for i in range(1, len(rtt_samples)):
        growth_rate = rtt_samples[i] / rtt_samples[i - 1]
        assert growth_rate >= 1.5, f"Slow start should grow exponentially per RTT, got {rtt_samples}"


def test_transition_to_congestion_avoidance():
    rng = random.Random(42)
    scheduler = EventScheduler()
    link = BottleneckLink(bandwidth_mbps=10, propagation_delay_ms=50,
                          queue_size_packets=100, rng=rng, scheduler=scheduler)
    metrics = MetricsCollector()

    tcp = TCPReno(flow_id=0, scheduler=scheduler, link=link, metrics=metrics,
                  initial_cwnd=1, initial_ssthresh=8)
    tcp.start()
    scheduler.run(until=5.0)

    cwnd_history = metrics.get_cwnd_history(0)
    max_cwnd = max(cwnd for _, cwnd in cwnd_history)
    assert max_cwnd > 8, "cwnd should exceed ssthresh"

    above_thresh = [cwnd for _, cwnd in cwnd_history if cwnd > 8]
    assert len(above_thresh) > 2
    avg_step = (above_thresh[-1] - above_thresh[0]) / len(above_thresh)
    assert avg_step < 0.5, "Congestion avoidance should grow sub-linearly per ACK"


def test_fast_retransmit_on_3_dup_acks():
    rng = random.Random(42)
    scheduler = EventScheduler()
    link = BottleneckLink(bandwidth_mbps=10, propagation_delay_ms=50,
                          queue_size_packets=50, packet_loss_rate=0.05,
                          rng=rng, scheduler=scheduler)
    metrics = MetricsCollector()

    tcp = TCPReno(flow_id=0, scheduler=scheduler, link=link, metrics=metrics,
                  initial_cwnd=10, initial_ssthresh=20)

    tcp.start()
    scheduler.run(until=10.0)

    ssthresh_history = metrics.get_ssthresh_history(0)
    assert len(ssthresh_history) > 1
    initial_ssthresh = ssthresh_history[0][1]
    min_ssthresh = min(s for _, s in ssthresh_history)
    assert min_ssthresh < initial_ssthresh, "Loss recovery should reduce ssthresh"


def test_timeout_resets_cwnd():
    rng = random.Random(123)
    scheduler = EventScheduler()
    link = BottleneckLink(bandwidth_mbps=1, propagation_delay_ms=100,
                          queue_size_packets=3, packet_loss_rate=0.2,
                          rng=rng, scheduler=scheduler)
    metrics = MetricsCollector()

    tcp = TCPReno(flow_id=0, scheduler=scheduler, link=link, metrics=metrics,
                  initial_cwnd=10, initial_ssthresh=20)
    tcp.start()
    scheduler.run(until=15.0)

    cwnd_history = metrics.get_cwnd_history(0)
    min_cwnd_seen = min(cwnd for _, cwnd in cwnd_history)
    assert min_cwnd_seen <= 2.0, "Timeout should reset cwnd to initial value"


def test_reproducibility_same_seed():
    def run_simulation(seed):
        rng = random.Random(seed)
        scheduler = EventScheduler()
        link = BottleneckLink(bandwidth_mbps=10, propagation_delay_ms=50,
                              queue_size_packets=50, packet_loss_rate=0.01,
                              rng=rng, scheduler=scheduler)
        metrics = MetricsCollector()
        tcp = TCPReno(flow_id=0, scheduler=scheduler, link=link, metrics=metrics)
        tcp.start()
        scheduler.run(until=5.0)
        return metrics.get_cwnd_history(0)

    history1 = run_simulation(999)
    history2 = run_simulation(999)

    assert len(history1) == len(history2)
    for (t1, c1), (t2, c2) in zip(history1, history2):
        assert abs(t1 - t2) < 1e-9
        assert abs(c1 - c2) < 1e-9


def test_jains_fairness_multiple_flows():
    rng = random.Random(42)
    scheduler = EventScheduler()
    link = BottleneckLink(bandwidth_mbps=10, propagation_delay_ms=50,
                          queue_size_packets=100, rng=rng, scheduler=scheduler)
    metrics = MetricsCollector()

    flows = []
    for i in range(3):
        tcp = TCPReno(flow_id=i, scheduler=scheduler, link=link, metrics=metrics)
        tcp.start()
        flows.append(tcp)

    duration = 10.0
    scheduler.run(until=duration)

    throughputs = [flow.get_throughput_mbps(duration) for flow in flows]
    fairness = metrics.compute_jains_fairness(throughputs)

    assert 0.0 <= fairness <= 1.0
    assert fairness > 0.5, "Multiple flows should share bandwidth with reasonable fairness"

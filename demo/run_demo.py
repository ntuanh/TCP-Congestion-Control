"""Quick 10-second TCP Reno demo printing throughput, goodput, and initial cwnd growth."""

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.simulator.simulation import Simulation


def main() -> None:
    sim = Simulation(
        num_flows=1,
        bandwidth_mbps=10.0,
        propagation_delay_ms=50.0,
        queue_size_packets=50,
        packet_loss_rate=0.0,
        seed=42,
        variant='reno',
    )

    print('TCP Reno demo: 1 flow, 10 Mbps, base RTT 100 ms, queue 50 pkts, loss 0%, duration 10 s')
    sim.run(duration=10.0)

    flow = sim.get_results()['flows'][0]
    print(f'  throughput_mbps: {flow["throughput_mbps"]:.3f} Mbps')
    print(f'  goodput_mbps:    {flow["goodput_mbps"]:.3f} Mbps')
    print(f'  avg_rtt_ms:      {flow["avg_rtt_ms"]:.1f} ms')
    print(f'  bytes_sent:      {flow["total_bytes_sent"]} B')
    print(f'  bytes_acked:     {flow["total_bytes_acked"]} B')

    print('\nInitial cwnd progression (first 15 updates):')
    for time_s, cwnd in flow['cwnd_history'][:15]:
        print(f'  t={time_s:6.4f}s  cwnd={cwnd:5.2f} segments')


if __name__ == '__main__':
    main()

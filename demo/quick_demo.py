from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1]))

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

    print('Running 10.0s TCP Reno simulation (10 Mbps, base RTT 100 ms)...')
    sim.run(duration=10.0)

    flow = sim.get_results()['flows'][0]
    print(f'Throughput: {flow["throughput_mbps"]:.3f} Mbps')
    print(f'Goodput:    {flow["goodput_mbps"]:.3f} Mbps')
    print(f'Bytes sent: {flow["total_bytes_sent"]}')
    print(f'Bytes ack:  {flow["total_bytes_acked"]}')

    print('\ncwnd progression (first 15 samples):')
    for t, c in flow['cwnd_history'][:15]:
        print(f'  t={t:.4f}s  cwnd={c:.2f} segments')


if __name__ == '__main__':
    main()

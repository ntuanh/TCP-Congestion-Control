import random
from typing import Any, Dict, List, Optional
from ..constants import (
    INITIAL_CWND_SEGMENTS,
    INITIAL_SSTHRESH_SEGMENTS,
    MSS_BYTES,
    RTO_MIN_S,
)
from ..simulator.scheduler import EventScheduler
from ..network.link import BottleneckLink
from ..tcp_variants import TCPBase, create_tcp_flow
from ..metrics.collector import MetricsCollector
from ..metrics.theory import compute_link_utilization


class Simulation:
    """Discrete-event simulation harness for TCP flows sharing a bottleneck link."""

    def __init__(self,
                 num_flows: int,
                 bandwidth_mbps: float,
                 propagation_delay_ms: float,
                 queue_size_packets: int,
                 packet_loss_rate: float = 0.0,
                 seed: Optional[int] = None,
                 variant: str = 'reno',
                 rto_min: float = RTO_MIN_S,
                 rwnd: float = float('inf'),
                 flow_configs: Optional[List[Dict[str, Any]]] = None):
        self.bandwidth_mbps = bandwidth_mbps
        self.propagation_delay_ms = propagation_delay_ms
        self.queue_size_packets = queue_size_packets
        self.packet_loss_rate = packet_loss_rate
        self.variant = variant

        self.rng = random.Random(seed)
        self.scheduler = EventScheduler()
        self.metrics = MetricsCollector()
        self.link = BottleneckLink(
            bandwidth_mbps=bandwidth_mbps,
            propagation_delay_ms=propagation_delay_ms,
            queue_size_packets=queue_size_packets,
            packet_loss_rate=packet_loss_rate,
            rng=self.rng,
            scheduler=self.scheduler,
            metrics=self.metrics
        )
        self.flows: List[TCPBase] = []

        configs = flow_configs if flow_configs is not None else [{} for _ in range(num_flows)]
        for flow_id, fcfg in enumerate(configs):
            flow_variant = fcfg.get('variant', variant)
            flow = create_tcp_flow(
                flow_variant,
                flow_id=flow_id,
                scheduler=self.scheduler,
                link=self.link,
                metrics=self.metrics,
                initial_cwnd=fcfg.get('initial_cwnd', INITIAL_CWND_SEGMENTS),
                initial_ssthresh=fcfg.get('initial_ssthresh', INITIAL_SSTHRESH_SEGMENTS),
                mss=fcfg.get('mss', MSS_BYTES),
                rwnd=fcfg.get('rwnd', rwnd),
                rto_min=fcfg.get('rto_min', rto_min),
                prop_delay_ms=fcfg.get('propagation_delay_ms', None),
                start_time=fcfg.get('start_time', 0.0)
            )
            self.flows.append(flow)

    def run(self, duration: float) -> None:
        """Start all configured flows and advance simulation until duration (s)."""
        for flow in self.flows:
            flow.start()
        self.scheduler.run(until=duration)

    def get_results(self) -> Dict[str, Any]:
        """Collect per-flow metrics, link drop breakdown, utilization, and Jain's fairness."""
        duration = self.scheduler.current_time
        results: Dict[str, Any] = {
            'flows': [],
            'link': {
                'packets_dropped': self.link.packets_dropped,
                'queue_drops': self.link.queue_drops,
                'random_drops': self.link.random_drops,
                'packets_sent': self.link.packets_sent,
                'queue_history': self.metrics.get_queue_history()
            }
        }

        throughputs = []
        for flow in self.flows:
            tp = flow.get_throughput_mbps(duration)
            gp = flow.get_goodput_mbps(duration)
            throughputs.append(tp)
            rtt_hist = self.metrics.get_rtt_history(flow.flow_id)
            avg_rtt_ms = (
                (sum(r for _, r in rtt_hist) / len(rtt_hist)) * 1000.0
                if rtt_hist else 0.0
            )
            results['flows'].append({
                'flow_id': flow.flow_id,
                'variant': flow.variant_name,
                'start_time': flow.start_time,
                'base_rtt_ms': 2.0 * flow.effective_prop_delay() * 1000.0,
                'avg_rtt_ms': avg_rtt_ms,
                'throughput_mbps': tp,
                'goodput_mbps': gp,
                'total_bytes_sent': flow.total_bytes_sent,
                'total_bytes_acked': flow.total_bytes_acked,
                'timeout_count': flow.timeout_count,
                'fast_retransmit_count': flow.fast_retransmit_count,
                'cwnd_history': self.metrics.get_cwnd_history(flow.flow_id),
                'ssthresh_history': self.metrics.get_ssthresh_history(flow.flow_id),
                'rtt_history': rtt_hist
            })

        results['link']['utilization'] = compute_link_utilization(throughputs, self.bandwidth_mbps)
        if len(self.flows) > 1:
            results['jains_fairness'] = self.metrics.compute_jains_fairness(throughputs)

        return results

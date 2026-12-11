from collections import deque
from typing import Callable, List, Optional, Tuple
import random
from .packet import Packet


class BottleneckLink:
    """Shared bottleneck link with finite FIFO Drop-Tail queue and i.i.d. packet loss."""

    def __init__(self,
                 bandwidth_mbps: float,
                 propagation_delay_ms: float,
                 queue_size_packets: int,
                 packet_loss_rate: float = 0.0,
                 rng: Optional[random.Random] = None,
                 scheduler=None,
                 metrics=None):
        self.bandwidth_mbps = bandwidth_mbps
        self.propagation_delay = propagation_delay_ms / 1000.0
        self.queue_size = queue_size_packets
        self.packet_loss_rate = packet_loss_rate
        self.rng = rng or random.Random()
        self.scheduler = scheduler
        self.metrics = metrics

        self.queue: deque = deque()
        self.queue_drops = 0
        self.random_drops = 0
        self.packets_sent = 0
        self.is_transmitting = False
        self.queue_history: List[Tuple[float, int]] = []

    @property
    def packets_dropped(self) -> int:
        return self.queue_drops + self.random_drops

    def _record_queue(self) -> None:
        t = self.scheduler.current_time if self.scheduler else 0.0
        qlen = len(self.queue)
        self.queue_history.append((t, qlen))
        if self.metrics and hasattr(self.metrics, 'record_queue'):
            self.metrics.record_queue(t, qlen)

    def enqueue(self,
                packet: Packet,
                on_delivered: Optional[Callable] = None,
                prop_delay_override: Optional[float] = None) -> bool:
        """Enqueue a packet on the bottleneck link; returns False if dropped."""
        if self.packet_loss_rate > 0.0 and self.rng.random() < self.packet_loss_rate:
            self.random_drops += 1
            return False

        if len(self.queue) >= self.queue_size:
            self.queue_drops += 1
            return False

        prop_delay = prop_delay_override if prop_delay_override is not None else self.propagation_delay
        self.queue.append((packet, on_delivered, prop_delay))
        self._record_queue()

        if not self.is_transmitting:
            self._start_transmission()

        return True

    def _start_transmission(self) -> None:
        if not self.queue or self.is_transmitting:
            return

        self.is_transmitting = True
        packet, on_delivered, prop_delay = self.queue.popleft()
        self._record_queue()

        trans_delay = self.transmission_delay(packet.size)
        if self.scheduler:
            self.scheduler.schedule(trans_delay, self._finish_serialization, None)
            self.scheduler.schedule(
                trans_delay + prop_delay,
                self._deliver_packet,
                (packet, on_delivered)
            )

    def _finish_serialization(self, _data) -> None:
        self.is_transmitting = False
        self._start_transmission()

    def _deliver_packet(self, data) -> None:
        packet, on_delivered = data
        self.packets_sent += 1
        if on_delivered:
            on_delivered(packet)

    def transmission_delay(self, packet_size_bytes: int) -> float:
        """Return serialization delay in seconds for a packet of given byte size."""
        return (packet_size_bytes * 8) / (self.bandwidth_mbps * 1e6)

    def total_delay(self, packet_size_bytes: int, prop_delay_override: Optional[float] = None) -> float:
        """Return one-way transmission plus propagation delay in seconds."""
        prop = prop_delay_override if prop_delay_override is not None else self.propagation_delay
        return self.transmission_delay(packet_size_bytes) + prop

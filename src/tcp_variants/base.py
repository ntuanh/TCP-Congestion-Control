from typing import Dict, Optional, Set
from ..constants import (
    ALPHA_RTO,
    BETA_RTO,
    INITIAL_CWND_SEGMENTS,
    INITIAL_SSTHRESH_SEGMENTS,
    K_RTO,
    MIN_CWND_SEGMENTS,
    MIN_SSTHRESH_SEGMENTS,
    MSS_BYTES,
    RTO_INITIAL_S,
    RTO_MAX_S,
    RTO_MIN_S,
)
from ..simulator.scheduler import EventScheduler
from ..network.link import BottleneckLink
from ..network.packet import Packet
from ..metrics.collector import MetricsCollector


class TCPBase:
    """Base TCP transport state machine (RFC 5681 framing, RFC 6298 RTO, Karn's rule)."""

    variant_name: str = 'base'

    def __init__(self,
                 flow_id: int,
                 scheduler: EventScheduler,
                 link: BottleneckLink,
                 metrics: MetricsCollector,
                 initial_cwnd: int = INITIAL_CWND_SEGMENTS,
                 initial_ssthresh: int = INITIAL_SSTHRESH_SEGMENTS,
                 mss: int = MSS_BYTES,
                 rwnd: float = float('inf'),
                 rto_min: float = RTO_MIN_S,
                 prop_delay_ms: Optional[float] = None,
                 start_time: float = 0.0):
        self.flow_id = flow_id
        self.scheduler = scheduler
        self.link = link
        if self.link.scheduler is None:
            self.link.scheduler = scheduler
        self.metrics = metrics
        self.mss = mss
        self.rwnd = float(rwnd)
        self.rto_min = float(rto_min)
        self.prop_delay_override: Optional[float] = (
            prop_delay_ms / 1000.0 if prop_delay_ms is not None else None
        )
        self.start_time = float(start_time)

        self.cwnd = float(initial_cwnd)
        self.ssthresh = float(initial_ssthresh)
        self.next_seq = 0
        self.last_ack = 0
        self.receiver_expected_seq = 0
        self.dup_ack_count = 0

        self.rto = RTO_INITIAL_S
        self.srtt: Optional[float] = None
        self.rttvar: Optional[float] = None
        self._rto_timer_id: Optional[int] = None
        self._timer_generation = 0
        self.in_fast_recovery = False
        self.recovery_point = 0

        self.total_bytes_sent = 0
        self.total_bytes_acked = 0
        self.timeout_count = 0
        self.fast_retransmit_count = 0
        self.send_times: Dict[int, float] = {}
        self.retransmitted_seqs: Set[int] = set()
        self.received_packets: Set[int] = set()

    def effective_prop_delay(self) -> float:
        """Return one-way propagation delay in seconds for this flow."""
        if self.prop_delay_override is not None:
            return self.prop_delay_override
        return self.link.propagation_delay

    @property
    def flight_size(self) -> int:
        """Number of unacknowledged segments currently in flight."""
        return max(0, self.next_seq - self.last_ack)

    def effective_window(self) -> int:
        """Effective send window min(cwnd, rwnd) floored at MIN_CWND_SEGMENTS."""
        return max(MIN_CWND_SEGMENTS, int(min(self.cwnd, self.rwnd)))

    def start(self) -> None:
        if self.start_time > 0.0:
            self.scheduler.schedule(self.start_time, lambda _d: self._send_data(), None)
        else:
            self._send_data()

    def _enqueue_packet(self, seq: int) -> None:
        packet = Packet(seq_num=seq, size=self.mss)
        self.link.enqueue(
            packet,
            on_delivered=lambda pkt, s=seq: self._on_packet_delivered(s),
            prop_delay_override=self.prop_delay_override
        )

    def _send_data(self) -> None:
        win = self.effective_window()
        while self.next_seq < self.last_ack + win:
            seq = self.next_seq
            if seq in self.send_times:
                # Segment was sent before a timeout rollback; mark ambiguous per Karn's rule
                self.retransmitted_seqs.add(seq)
            else:
                self.send_times[seq] = self.scheduler.current_time
            self.total_bytes_sent += self.mss

            self._enqueue_packet(seq)

            self.next_seq += 1
            if self._rto_timer_id is None:
                self._start_rto_timer()

        self.metrics.record_cwnd(self.flow_id, self.scheduler.current_time, self.cwnd)
        self.metrics.record_ssthresh(self.flow_id, self.scheduler.current_time, self.ssthresh)

    def _on_packet_delivered(self, seq_num: int) -> None:
        self.received_packets.add(seq_num)

        while self.receiver_expected_seq in self.received_packets:
            self.receiver_expected_seq += 1

        ack_seq = self.receiver_expected_seq
        self.scheduler.schedule(
            self.effective_prop_delay(),
            self._handle_ack_arrival,
            ack_seq
        )

    def _handle_ack_arrival(self, ack_seq: int) -> None:
        current_time = self.scheduler.current_time

        if ack_seq < self.last_ack:
            return

        if ack_seq == self.last_ack:
            if self.last_ack >= self.next_seq:
                return
            self.dup_ack_count += 1
            if not self.in_fast_recovery and self.dup_ack_count == 3:
                self.fast_retransmit_count += 1
                self._on_three_dup_acks(current_time)
            elif self.in_fast_recovery:
                self._on_additional_dup_ack(current_time)
            return

        newly_acked = ack_seq - self.last_ack
        bytes_acked = newly_acked * self.mss
        self.total_bytes_acked += bytes_acked
        if hasattr(self.metrics, 'record_ack_bytes'):
            self.metrics.record_ack_bytes(self.flow_id, current_time, bytes_acked)

        # Karn's rule (RFC 6298): skip RTT sampling if any segment in the ACKed range was retransmitted
        highest_acked_seq = ack_seq - 1
        any_retransmitted = any(
            s in self.retransmitted_seqs for s in range(self.last_ack, ack_seq)
        )
        if not any_retransmitted and highest_acked_seq in self.send_times:
            rtt_sample = current_time - self.send_times[highest_acked_seq]
            self._update_rto(rtt_sample)
            self.metrics.record_rtt(self.flow_id, current_time, rtt_sample)

        for s in list(self.send_times.keys()):
            if s < ack_seq:
                del self.send_times[s]
        self.retransmitted_seqs = {s for s in self.retransmitted_seqs if s >= ack_seq}

        self.last_ack = ack_seq
        if self.next_seq < self.last_ack:
            self.next_seq = self.last_ack
        self.dup_ack_count = 0

        if self.in_fast_recovery:
            self._on_exit_fast_recovery(current_time)
        else:
            if self.cwnd < self.ssthresh:
                self._on_slow_start_ack(newly_acked, current_time)
            else:
                self._on_congestion_avoidance_ack(newly_acked, current_time)

        if self.last_ack < self.next_seq:
            self._start_rto_timer()
        else:
            self._cancel_rto_timer()

        self._send_data()

    def _retransmit_oldest(self) -> None:
        seq = self.last_ack
        self.retransmitted_seqs.add(seq)
        self.total_bytes_sent += self.mss
        self._enqueue_packet(seq)

    def _handle_timeout(self, timer_id: int) -> None:
        if timer_id != self._rto_timer_id:
            return
        if self.last_ack >= self.next_seq:
            self._cancel_rto_timer()
            return

        current_time = self.scheduler.current_time
        self.timeout_count += 1
        self._on_timeout_cc(current_time)
        self.in_fast_recovery = False
        self.dup_ack_count = 0

        self.rto = min(self.rto * 2.0, RTO_MAX_S)

        seq = self.last_ack
        self.next_seq = seq + 1
        self._retransmit_oldest()

        self._start_rto_timer()
        self._send_data()

    def _on_slow_start_ack(self, newly_acked: int, current_time: float) -> None:
        self.cwnd += 1.0

    def _on_congestion_avoidance_ack(self, newly_acked: int, current_time: float) -> None:
        self.cwnd += 1.0 / self.cwnd

    def _on_three_dup_acks(self, current_time: float) -> None:
        raise NotImplementedError

    def _on_additional_dup_ack(self, current_time: float) -> None:
        pass

    def _on_exit_fast_recovery(self, current_time: float) -> None:
        self.in_fast_recovery = False
        self.cwnd = self.ssthresh

    def _on_timeout_cc(self, current_time: float) -> None:
        self.ssthresh = max(self.cwnd / 2.0, float(MIN_SSTHRESH_SEGMENTS))
        self.cwnd = float(MIN_CWND_SEGMENTS)

    def _start_rto_timer(self) -> None:
        self._timer_generation += 1
        timer_id = self._timer_generation
        self._rto_timer_id = timer_id
        self.scheduler.schedule(self.rto, self._handle_timeout, timer_id)

    def _cancel_rto_timer(self) -> None:
        self._rto_timer_id = None

    def _update_rto(self, rtt_sample: float) -> None:
        if self.srtt is None or self.rttvar is None:
            self.srtt = rtt_sample
            self.rttvar = rtt_sample / 2.0
        else:
            self.rttvar = (1.0 - BETA_RTO) * self.rttvar + BETA_RTO * abs(self.srtt - rtt_sample)
            self.srtt = (1.0 - ALPHA_RTO) * self.srtt + ALPHA_RTO * rtt_sample

        self.rto = max(self.srtt + K_RTO * self.rttvar, self.rto_min)

    def active_duration(self, total_duration: float) -> float:
        """Return elapsed active time in seconds for this flow."""
        return max(0.0, total_duration - self.start_time)

    def get_throughput_mbps(self, duration: float) -> float:
        """Total transmitted rate (Mbps) over the flow's active duration."""
        active = self.active_duration(duration)
        if active <= 0:
            return 0.0
        return (self.total_bytes_sent * 8.0) / (active * 1e6)

    def get_goodput_mbps(self, duration: float) -> float:
        """In-order acknowledged rate (Mbps) over the flow's active duration."""
        active = self.active_duration(duration)
        if active <= 0:
            return 0.0
        return (self.total_bytes_acked * 8.0) / (active * 1e6)

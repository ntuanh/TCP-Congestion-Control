from ..constants import MIN_SSTHRESH_SEGMENTS
from .base import TCPBase


class TCPReno(TCPBase):
    """TCP Reno (RFC 5681): Slow Start, AIMD CA, Fast Retransmit, and Fast Recovery."""

    variant_name = 'reno'

    def _on_three_dup_acks(self, current_time: float) -> None:
        self.ssthresh = max(self.cwnd / 2.0, float(MIN_SSTHRESH_SEGMENTS))
        self.cwnd = self.ssthresh + 3.0
        self.in_fast_recovery = True
        self.recovery_point = self.next_seq
        self._retransmit_oldest()
        self._send_data()

    def _on_additional_dup_ack(self, current_time: float) -> None:
        self.cwnd += 1.0
        self._send_data()

from ..constants import MIN_CWND_SEGMENTS, MIN_SSTHRESH_SEGMENTS
from .base import TCPBase


class TCPTahoe(TCPBase):
    """TCP Tahoe (RFC 1122 / 2001): Fast Retransmit without Fast Recovery."""

    variant_name = 'tahoe'

    def _on_three_dup_acks(self, current_time: float) -> None:
        self.ssthresh = max(self.cwnd / 2.0, float(MIN_SSTHRESH_SEGMENTS))
        self.cwnd = float(MIN_CWND_SEGMENTS)
        self.in_fast_recovery = False
        self.dup_ack_count = 0
        self.next_seq = self.last_ack + 1
        self._retransmit_oldest()
        self._start_rto_timer()
        self._send_data()

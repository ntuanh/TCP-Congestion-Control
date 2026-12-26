from typing import Optional
from ..constants import (
    ALPHA_CUBIC,
    BETA_CUBIC,
    C_CUBIC,
    MIN_CWND_SEGMENTS,
    MIN_SSTHRESH_SEGMENTS,
)
from .base import TCPBase


class TCPCubic(TCPBase):
    """TCP CUBIC (RFC 9438): cubic congestion avoidance with TCP-friendly region."""

    variant_name = 'cubic'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.w_max: float = 0.0
        self.w_last_max: float = 0.0
        self.t_epoch: Optional[float] = None
        self.k: float = 0.0
        self.w_est: float = 0.0

    def _cubic_window(self, t: float) -> float:
        return C_CUBIC * ((t - self.k) ** 3) + self.w_max

    def _on_congestion_avoidance_ack(self, newly_acked: int, current_time: float) -> None:
        if self.t_epoch is None:
            self.t_epoch = current_time
            if self.cwnd < self.w_max:
                self.k = ((self.w_max - self.cwnd) / C_CUBIC) ** (1.0 / 3.0)
            else:
                self.k = 0.0
                self.w_max = self.cwnd
            self.w_est = self.cwnd

        rtt = self.srtt if self.srtt is not None else 2.0 * self.effective_prop_delay()
        t = current_time - self.t_epoch
        w_cubic_target = self._cubic_window(t + rtt)

        # TCP-friendly window estimate per RFC 9438 §4.3
        self.w_est += ALPHA_CUBIC * newly_acked / max(self.cwnd, 1.0)

        target = max(w_cubic_target, self.w_est)
        if target > self.cwnd:
            self.cwnd += (target - self.cwnd) / self.cwnd
        else:
            self.cwnd += 0.01 / self.cwnd

    def _on_three_dup_acks(self, current_time: float) -> None:
        # Fast convergence per RFC 9438 §4.7 using retention factor BETA_CUBIC = 0.7
        if self.cwnd < self.w_last_max:
            self.w_last_max = self.cwnd
            self.w_max = self.cwnd * (1.0 + BETA_CUBIC) / 2.0
        else:
            self.w_last_max = self.cwnd
            self.w_max = self.cwnd

        self.ssthresh = max(self.cwnd * BETA_CUBIC, float(MIN_SSTHRESH_SEGMENTS))
        self.cwnd = self.ssthresh + 3.0
        self.in_fast_recovery = True
        self.recovery_point = self.next_seq
        self.t_epoch = None
        self._retransmit_oldest()
        self._send_data()

    def _on_additional_dup_ack(self, current_time: float) -> None:
        self.cwnd += 1.0
        self._send_data()

    def _on_exit_fast_recovery(self, current_time: float) -> None:
        self.in_fast_recovery = False
        self.cwnd = self.ssthresh
        self.t_epoch = None

    def _on_timeout_cc(self, current_time: float) -> None:
        # Reset epoch and apply multiplicative decrease per RFC 9438 §4.8
        self.w_max = self.cwnd
        self.w_last_max = self.cwnd
        self.ssthresh = max(self.cwnd * BETA_CUBIC, float(MIN_SSTHRESH_SEGMENTS))
        self.cwnd = float(MIN_CWND_SEGMENTS)
        self.t_epoch = None

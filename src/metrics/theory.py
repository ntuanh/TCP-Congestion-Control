"""Analytical TCP congestion control models for theory vs. simulation validation.

References:
- Mathis et al. (1997), "The Macroscopic Behavior of the TCP Congestion Avoidance Algorithm",
  ACM SIGCOMM Computer Communication Review, 27(3).
- Padhye et al. (1998), "Modeling TCP Throughput: A Simple Model and its Empirical Validation",
  ACM SIGCOMM '98.
- Chiu & Jain (1989), "Analysis of the Increase and Decrease Algorithms for Congestion Avoidance
  in Computer Networks", Computer Networks and ISDN Systems, 17(1).
"""

import math
from typing import Dict, List, Optional


def compute_bdp_bytes(bandwidth_mbps: float, rtt_s: float) -> float:
    """Bandwidth-Delay Product in bytes: B * RTT."""
    return (bandwidth_mbps * 1e6 * rtt_s) / 8.0


def compute_bdp_segments(bandwidth_mbps: float, rtt_s: float, mss: int = 1460) -> float:
    """Bandwidth-Delay Product in MSS segments."""
    return compute_bdp_bytes(bandwidth_mbps, rtt_s) / mss


def compute_link_utilization(throughputs_mbps: List[float], bandwidth_mbps: float) -> float:
    """Link utilization rho = sum(T_i) / B."""
    if bandwidth_mbps <= 0:
        return 0.0
    return sum(throughputs_mbps) / bandwidth_mbps


def mathis_throughput_mbps(rtt_s: float,
                           loss_rate: float,
                           mss: int = 1460,
                           b: int = 1) -> float:
    """Mathis et al. (1997) macroscopic TCP Reno throughput (Mbps).

    T = (MSS / RTT) * sqrt(3 / (2 * b * p))
    For b = 1 (immediate ACK per segment), sqrt(3/2) ~= 1.2247.
    """
    if rtt_s <= 0 or loss_rate <= 0:
        return float('inf')
    c = math.sqrt(3.0 / (2.0 * b))
    packets_per_sec = c / (rtt_s * math.sqrt(loss_rate))
    return (packets_per_sec * mss * 8.0) / 1e6


def padhye_throughput_mbps(rtt_s: float,
                           loss_rate: float,
                           rto_s: float,
                           mss: int = 1460,
                           b: int = 1,
                           w_max_segments: Optional[float] = None) -> float:
    """Padhye et al. (1998) full TCP Reno throughput model (Mbps) including timeouts.

    B(p) ~= min(W_max / RTT,
                1 / (RTT * sqrt(2*b*p/3) + T_0 * min(1, 3*sqrt(3*b*p/8)) * p * (1 + 32*p^2)))
    """
    if rtt_s <= 0 or loss_rate <= 0:
        return float('inf')

    p = loss_rate
    td_term = rtt_s * math.sqrt((2.0 * b * p) / 3.0)
    timeout_prob = min(1.0, 3.0 * math.sqrt((3.0 * b * p) / 8.0))
    to_term = rto_s * timeout_prob * p * (1.0 + 32.0 * (p ** 2))
    packets_per_sec = 1.0 / (td_term + to_term)

    if w_max_segments is not None and w_max_segments > 0:
        packets_per_sec = min(packets_per_sec, w_max_segments / rtt_s)

    return (packets_per_sec * mss * 8.0) / 1e6


def relative_error_pct(observed: float, theoretical: float) -> float:
    """Absolute percentage error |observed - theoretical| / theoretical * 100."""
    if theoretical <= 0 or math.isinf(theoretical):
        return 0.0
    return abs(observed - theoretical) / theoretical * 100.0


def rtt_unfairness_analysis(tp1_mbps: float,
                            tp2_mbps: float,
                            rtt1_s: float,
                            rtt2_s: float) -> Dict[str, float]:
    """Compare observed throughput ratio T1/T2 against theoretical RTT unfairness (RTT2/RTT1)^alpha."""
    observed_ratio = (tp1_mbps / tp2_mbps) if tp2_mbps > 0 else float('inf')
    rtt_ratio = (rtt2_s / rtt1_s) if rtt1_s > 0 else float('inf')
    effective_alpha = (
        math.log(observed_ratio) / math.log(rtt_ratio)
        if observed_ratio > 0 and rtt_ratio > 0 and rtt_ratio != 1.0
        else 0.0
    )
    return {
        'observed_tp_ratio': observed_ratio,
        'rtt_ratio_linear': rtt_ratio,
        'rtt_ratio_quadratic': rtt_ratio ** 2,
        'effective_alpha': effective_alpha,
    }

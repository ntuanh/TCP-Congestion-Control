from collections import defaultdict
from typing import Dict, List, Tuple
import math


# Two-sided Student-t 95% critical values by degrees of freedom (df = n - 1)
_T_CRIT_95 = {
    1: 12.706,
    2: 4.303,
    3: 3.182,
    4: 2.776,
    5: 2.571,
    6: 2.447,
    7: 2.365,
    8: 2.306,
    9: 2.262,
    10: 2.228,
    15: 2.131,
    20: 2.086,
    30: 2.042,
}


def compute_mean_std_ci(values: List[float]) -> Dict[str, float]:
    """Return mean, sample std dev, and 95% confidence interval half-width."""
    n = len(values)
    if n == 0:
        return {'mean': 0.0, 'std': 0.0, 'ci95': 0.0, 'n': 0}
    mean = sum(values) / n
    if n == 1:
        return {'mean': mean, 'std': 0.0, 'ci95': 0.0, 'n': 1}
    variance = sum((x - mean) ** 2 for x in values) / (n - 1)
    std = math.sqrt(variance)
    df = n - 1
    t_crit = _T_CRIT_95.get(df, 1.96)
    ci95 = t_crit * std / math.sqrt(n)
    return {'mean': mean, 'std': std, 'ci95': ci95, 'n': n}


class MetricsCollector:
    def __init__(self):
        self.cwnd_history: Dict[int, List[Tuple[float, float]]] = defaultdict(list)
        self.ssthresh_history: Dict[int, List[Tuple[float, float]]] = defaultdict(list)
        self.rtt_history: Dict[int, List[Tuple[float, float]]] = defaultdict(list)
        self.ack_bytes_history: Dict[int, List[Tuple[float, int]]] = defaultdict(list)
        self.queue_history: List[Tuple[float, int]] = []

    def record_cwnd(self, flow_id: int, time: float, cwnd: float):
        self.cwnd_history[flow_id].append((time, cwnd))

    def record_ssthresh(self, flow_id: int, time: float, ssthresh: float):
        self.ssthresh_history[flow_id].append((time, ssthresh))

    def record_rtt(self, flow_id: int, time: float, rtt: float):
        self.rtt_history[flow_id].append((time, rtt))

    def record_ack_bytes(self, flow_id: int, time: float, bytes_acked: int):
        self.ack_bytes_history[flow_id].append((time, bytes_acked))

    def record_queue(self, time: float, queue_len: int):
        self.queue_history.append((time, queue_len))

    def get_cwnd_history(self, flow_id: int) -> List[Tuple[float, float]]:
        return self.cwnd_history[flow_id]

    def get_ssthresh_history(self, flow_id: int) -> List[Tuple[float, float]]:
        return self.ssthresh_history[flow_id]

    def get_rtt_history(self, flow_id: int) -> List[Tuple[float, float]]:
        return self.rtt_history[flow_id]

    def get_queue_history(self) -> List[Tuple[float, int]]:
        return self.queue_history

    def compute_windowed_goodput(self,
                                 flow_id: int,
                                 duration: float,
                                 bin_size: float = 0.5) -> List[Tuple[float, float]]:
        """Compute time-series goodput (Mbps) in fixed time bins."""
        if duration <= 0 or bin_size <= 0:
            return []
        num_bins = max(1, int(math.ceil(duration / bin_size)))
        bins = [0] * num_bins
        for t, nbytes in self.ack_bytes_history[flow_id]:
            idx = min(int(t / bin_size), num_bins - 1)
            if idx >= 0:
                bins[idx] += nbytes
        series = []
        for i, total_bytes in enumerate(bins):
            t_start = i * bin_size
            t_end = min((i + 1) * bin_size, duration)
            dt = t_end - t_start
            mbps = (total_bytes * 8.0) / (dt * 1e6) if dt > 0 else 0.0
            series.append(((t_start + t_end) / 2.0, mbps))
        return series

    def compute_jains_fairness(self, throughputs: List[float]) -> float:
        if not throughputs or len(throughputs) == 0:
            return 0.0
        n = len(throughputs)
        sum_x = sum(throughputs)
        sum_x2 = sum(x * x for x in throughputs)
        if sum_x2 == 0:
            return 0.0
        return (sum_x ** 2) / (n * sum_x2)

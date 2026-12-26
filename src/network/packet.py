from dataclasses import dataclass


@dataclass
class Packet:
    seq_num: int
    size: int
    send_time: float = 0.0
    is_ack: bool = False
    ack_num: int = 0

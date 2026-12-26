from dataclasses import dataclass
from typing import Any, Callable


@dataclass(order=True)
class Event:
    time: float
    handler: Callable = None
    data: Any = None

    def __post_init__(self):
        if self.handler is None:
            object.__setattr__(self, 'handler', lambda: None)

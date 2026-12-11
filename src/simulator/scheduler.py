import heapq
from typing import Callable, Any
from .event import Event


class EventScheduler:
    def __init__(self):
        self._queue = []
        self._current_time = 0.0
        self._event_id = 0

    @property
    def current_time(self) -> float:
        return self._current_time

    def schedule(self, delay: float, handler: Callable, data: Any = None) -> None:
        event_time = self._current_time + delay
        event = Event(time=event_time, handler=handler, data=data)
        heapq.heappush(self._queue, (event_time, self._event_id, event))
        self._event_id += 1

    def run(self, until: float = float('inf')) -> None:
        while self._queue and self._queue[0][0] <= until:
            event_time, _, event = heapq.heappop(self._queue)
            self._current_time = event_time
            event.handler(event.data)
        if until < float('inf') and self._current_time < until:
            self._current_time = until

    def reset(self):
        self._queue.clear()
        self._current_time = 0.0
        self._event_id = 0

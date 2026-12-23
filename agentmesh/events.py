"""Deliver coordinator events to subscribers on the application event loop."""
import asyncio
from collections import defaultdict


class EventBus:
    def __init__(self):
        self.loop = None
        self.subscribers = defaultdict(set)

    def bind(self, loop):
        self.loop = loop

    async def subscribe(self, project_id):
        queue = asyncio.Queue(maxsize=256)
        self.subscribers[project_id].add(queue)
        return queue

    async def unsubscribe(self, project_id, queue):
        self.subscribers[project_id].discard(queue)
        if not self.subscribers[project_id]:
            del self.subscribers[project_id]

    def publish(self, project_id, event):
        if self.loop and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self._deliver, project_id, event)

    def _deliver(self, project_id, event):
        for queue in self.subscribers.get(project_id, ()):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(event)

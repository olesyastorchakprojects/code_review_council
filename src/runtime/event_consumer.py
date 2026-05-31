import asyncio
import logging

from ingest.events import EventEnvelope

logger = logging.getLogger(__name__)


class EventConsumer:
    def __init__(self, queue: asyncio.Queue[EventEnvelope]) -> None:
        self._queue = queue

    async def run_forever(self) -> None:
        while True:
            envelope: EventEnvelope = await self._queue.get()
            try:
                logger.info(
                    "event received: delivery_id=%s event_type=%s",
                    envelope.delivery_id,
                    envelope.event_type,
                )
            finally:
                self._queue.task_done()

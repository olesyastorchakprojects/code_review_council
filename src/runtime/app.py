import asyncio
import logging
import os
from contextlib import asynccontextmanager
from dataclasses import dataclass

from fastapi import FastAPI, Request, Response

from ingest.events import EventEnvelope
from ingest.github_client import GitHubClient
from ingest.webhook_provisioning import WebhookProvisioning
from ingest.webhook_receiver import WebhookReceiveStatus, WebhookReceiver
from runtime.event_consumer import EventConsumer
from runtime.settings import Settings

logger = logging.getLogger(__name__)


@dataclass
class _RuntimeState:
    settings: Settings
    github_client: GitHubClient
    queue: asyncio.Queue[EventEnvelope]
    webhook_provisioning: WebhookProvisioning
    webhook_receiver: WebhookReceiver
    event_consumer: EventConsumer
    consumer_task: asyncio.Task
    watcher_task: asyncio.Task


async def _watch_consumer(consumer_task: asyncio.Task) -> None:
    try:
        await consumer_task
    except asyncio.CancelledError:
        return
    except Exception as exc:
        logger.critical("EventConsumer exited unexpectedly: %s", exc, exc_info=exc)
        logging.shutdown()
        os._exit(1)
    else:
        logger.critical("EventConsumer exited unexpectedly without exception")
        logging.shutdown()
        os._exit(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    settings = Settings.from_env()

    github_client = GitHubClient(token=settings.github_token)

    queue: asyncio.Queue[EventEnvelope] = asyncio.Queue(maxsize=1024)

    webhook_provisioning = WebhookProvisioning(github_client=github_client)

    webhook_receiver = WebhookReceiver(
        queue=queue,
        webhook_secret=settings.github_webhook_secret,
    )

    event_consumer = EventConsumer(queue=queue)

    consumer_task = asyncio.create_task(event_consumer.run_forever())
    watcher_task = asyncio.create_task(_watch_consumer(consumer_task))

    app.state.runtime = _RuntimeState(
        settings=settings,
        github_client=github_client,
        queue=queue,
        webhook_provisioning=webhook_provisioning,
        webhook_receiver=webhook_receiver,
        event_consumer=event_consumer,
        consumer_task=consumer_task,
        watcher_task=watcher_task,
    )

    logger.info("application started")

    yield

    # --- Shutdown ---
    consumer_task.cancel()
    watcher_task.cancel()
    try:
        await consumer_task
    except asyncio.CancelledError:
        pass
    try:
        await watcher_task
    except asyncio.CancelledError:
        pass

    await github_client.aclose()

    logger.info("application shutdown complete")


app = FastAPI(lifespan=lifespan)


@app.post("/webhooks/github")
async def handle_github_webhook(request: Request) -> Response:
    headers = dict(request.headers)
    body = await request.body()

    runtime: _RuntimeState = request.app.state.runtime
    result = await runtime.webhook_receiver.handle_github_webhook(headers, body)

    if result.status == WebhookReceiveStatus.ACCEPTED:
        status_code = 202
    elif result.status == WebhookReceiveStatus.IGNORED:
        status_code = 200
    else:
        status_code = 400

    return Response(
        content=_build_response_body(result),
        status_code=status_code,
        media_type="application/json",
    )


def _build_response_body(result) -> str:
    import json

    return json.dumps({
        "status": result.status,
        "delivery_id": result.delivery_id,
        "event_type": result.event_type,
        "reason": result.reason,
    })

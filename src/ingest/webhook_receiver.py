import asyncio
import hashlib
import hmac
import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Mapping

from ingest.events import EventEnvelope, EventPayload, PullRequestOpenedEvent


class WebhookReceiveStatus(StrEnum):
    ACCEPTED = "accepted"
    IGNORED = "ignored"
    REJECTED = "rejected"


@dataclass
class WebhookReceiveResult:
    status: WebhookReceiveStatus
    delivery_id: str | None
    event_type: str | None
    reason: str | None


class WebhookReceiver:
    def __init__(self, queue: asyncio.Queue, webhook_secret: str) -> None:
        if not webhook_secret:
            raise ValueError("webhook_secret must be non-empty")
        self._queue = queue
        self._webhook_secret = webhook_secret

    async def handle_github_webhook(
        self, headers: Mapping[str, str], body: bytes
    ) -> WebhookReceiveResult:
        # Step 1: normalize headers to lowercase
        normalized = {k.lower(): v for k, v in headers.items()}

        # Steps 2-4: read required headers
        event_type = normalized.get("x-github-event")
        delivery_id = normalized.get("x-github-delivery")
        signature = normalized.get("x-hub-signature-256")

        # Step 5: check required headers
        for header_name, value in [
            ("x-github-event", event_type),
            ("x-github-delivery", delivery_id),
            ("x-hub-signature-256", signature),
        ]:
            if value is None:
                return WebhookReceiveResult(
                    status=WebhookReceiveStatus.REJECTED,
                    delivery_id=delivery_id,
                    event_type=event_type,
                    reason=f"missing required header: {header_name}",
                )

        # Step 6-7: validate HMAC-SHA256 signature
        expected = (
            "sha256="
            + hmac.new(
                self._webhook_secret.encode(),
                body,
                hashlib.sha256,
            ).hexdigest()
        )
        if not hmac.compare_digest(expected, signature):
            return WebhookReceiveResult(
                status=WebhookReceiveStatus.REJECTED,
                delivery_id=delivery_id,
                event_type=event_type,
                reason="invalid signature",
            )

        # Step 8: check event type
        if event_type != "pull_request":
            return WebhookReceiveResult(
                status=WebhookReceiveStatus.IGNORED,
                delivery_id=delivery_id,
                event_type=event_type,
                reason=f"unsupported event type: {event_type}",
            )

        # Step 9-10: parse JSON body
        try:
            payload_data = json.loads(body)
            if not isinstance(payload_data, dict):
                raise ValueError("payload is not a JSON object")
        except (json.JSONDecodeError, ValueError):
            return WebhookReceiveResult(
                status=WebhookReceiveStatus.REJECTED,
                delivery_id=delivery_id,
                event_type=event_type,
                reason="invalid json body",
            )

        # Step 11-12: check action
        action = payload_data.get("action")
        if action != "opened":
            return WebhookReceiveResult(
                status=WebhookReceiveStatus.IGNORED,
                delivery_id=delivery_id,
                event_type=event_type,
                reason=f"unsupported pull_request action: {action}",
            )

        # Steps 13-14: extract required payload fields
        try:
            repository_owner = payload_data["repository"]["owner"]["login"]
            repository_name = payload_data["repository"]["name"]
            pull_request_number = payload_data["number"]
            head_sha = payload_data["pull_request"]["head"]["sha"]
        except (KeyError, TypeError) as exc:
            missing_field = str(exc).strip("'")
            return WebhookReceiveResult(
                status=WebhookReceiveStatus.REJECTED,
                delivery_id=delivery_id,
                event_type=event_type,
                reason=f"missing required payload field: {missing_field}",
            )

        # Step 15: build PullRequestOpenedEvent
        pr_event = PullRequestOpenedEvent(
            repository_owner=repository_owner,
            repository_name=repository_name,
            pull_request_number=pull_request_number,
            head_sha=head_sha,
        )

        # Step 16: build EventEnvelope
        envelope = EventEnvelope(
            delivery_id=delivery_id,
            event_type="pull_request.opened",
            payload=pr_event,
        )

        # Steps 17-19: enqueue
        try:
            self._queue.put_nowait(envelope)
        except asyncio.QueueFull:
            return WebhookReceiveResult(
                status=WebhookReceiveStatus.REJECTED,
                delivery_id=delivery_id,
                event_type=event_type,
                reason="queue full",
            )
        except Exception:
            return WebhookReceiveResult(
                status=WebhookReceiveStatus.REJECTED,
                delivery_id=delivery_id,
                event_type=event_type,
                reason="queue insertion failed",
            )

        # Step 20: accepted
        return WebhookReceiveResult(
            status=WebhookReceiveStatus.ACCEPTED,
            delivery_id=delivery_id,
            event_type=event_type,
            reason=None,
        )

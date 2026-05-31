from dataclasses import dataclass

from ingest.github_client import (
    GitHubClient,
    GitHubWebhook,
)


# --- Exceptions ---

class InvalidProvisioningRequestError(Exception):
    def __init__(self, message: str, field_name: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field_name = field_name


class WebhookProvisioningConflictError(Exception):
    def __init__(
        self,
        message: str,
        callback_url: str,
        matching_hook_ids: list[int],
    ) -> None:
        super().__init__(message)
        self.message = message
        self.callback_url = callback_url
        self.matching_hook_ids = matching_hook_ids


# --- Request / Result types ---

@dataclass
class WebhookProvisioningRequest:
    repository_owner: str
    repository_name: str
    callback_url: str
    webhook_secret: str
    events: list[str]
    active: bool


@dataclass
class WebhookProvisioningResult:
    hook_id: int
    hook_api_url: str
    ping_url: str
    deliveries_url: str
    callback_url: str
    events: list[str]
    active: bool
    created_at: str | None
    updated_at: str | None
    provisioning_action: str


@dataclass
class WebhookLookupRequest:
    repository_owner: str
    repository_name: str
    hook_id: int


@dataclass
class WebhookListRequest:
    repository_owner: str
    repository_name: str


@dataclass
class WebhookDeletionRequest:
    repository_owner: str
    repository_name: str
    hook_id: int


@dataclass
class WebhookDeletionResult:
    hook_id: int
    deleted: bool


# --- Helpers ---

def _is_valid_absolute_url(url: str) -> bool:
    return url.startswith("http://") or url.startswith("https://")


def _map_webhook_to_result(
    webhook: GitHubWebhook, provisioning_action: str
) -> WebhookProvisioningResult:
    return WebhookProvisioningResult(
        hook_id=webhook.hook_id,
        hook_api_url=webhook.hook_api_url,
        ping_url=webhook.ping_url,
        deliveries_url=webhook.deliveries_url,
        callback_url=webhook.callback_url,
        events=webhook.events,
        active=webhook.active,
        created_at=webhook.created_at,
        updated_at=webhook.updated_at,
        provisioning_action=provisioning_action,
    )


# --- Main class ---

class WebhookProvisioning:
    def __init__(self, github_client: GitHubClient) -> None:
        self._github_client = github_client

    async def provision_webhook(
        self, request: WebhookProvisioningRequest
    ) -> WebhookProvisioningResult:
        # Validate input
        if not request.repository_owner:
            raise InvalidProvisioningRequestError(
                "repository_owner must be non-empty", field_name="repository_owner"
            )
        if not request.repository_name:
            raise InvalidProvisioningRequestError(
                "repository_name must be non-empty", field_name="repository_name"
            )
        if not request.callback_url or not _is_valid_absolute_url(request.callback_url):
            raise InvalidProvisioningRequestError(
                "callback_url must be non-empty and a valid absolute URL",
                field_name="callback_url",
            )
        if not request.webhook_secret:
            raise InvalidProvisioningRequestError(
                "webhook_secret must be non-empty", field_name="webhook_secret"
            )
        if not request.events:
            raise InvalidProvisioningRequestError(
                "events must be non-empty", field_name="events"
            )

        webhooks = await self._github_client.list_repository_webhooks(
            request.repository_owner, request.repository_name
        )

        candidates = [w for w in webhooks if w.callback_url == request.callback_url]

        if len(candidates) > 1:
            raise WebhookProvisioningConflictError(
                message=f"found {len(candidates)} webhooks with callback_url {request.callback_url!r}",
                callback_url=request.callback_url,
                matching_hook_ids=[w.hook_id for w in candidates],
            )
        elif len(candidates) == 0:
            created = await self._github_client.create_repository_webhook(
                repository_owner=request.repository_owner,
                repository_name=request.repository_name,
                callback_url=request.callback_url,
                webhook_secret=request.webhook_secret,
                events=request.events,
                active=request.active,
            )
            return _map_webhook_to_result(created, "created")
        else:
            existing = candidates[0]
            fields_match = (
                existing.callback_url == request.callback_url
                and set(existing.events) == set(request.events)
                and existing.active == request.active
            )
            if fields_match:
                return _map_webhook_to_result(existing, "reused")
            else:
                updated = await self._github_client.update_repository_webhook(
                    repository_owner=request.repository_owner,
                    repository_name=request.repository_name,
                    hook_id=existing.hook_id,
                    callback_url=request.callback_url,
                    webhook_secret=request.webhook_secret,
                    events=request.events,
                    active=request.active,
                )
                return _map_webhook_to_result(updated, "updated")

    async def get_webhook(
        self, request: WebhookLookupRequest
    ) -> WebhookProvisioningResult:
        if not request.repository_owner:
            raise InvalidProvisioningRequestError(
                "repository_owner must be non-empty", field_name="repository_owner"
            )
        if not request.repository_name:
            raise InvalidProvisioningRequestError(
                "repository_name must be non-empty", field_name="repository_name"
            )
        if request.hook_id <= 0:
            raise InvalidProvisioningRequestError(
                "hook_id must be a positive integer", field_name="hook_id"
            )

        webhook = await self._github_client.get_repository_webhook(
            request.repository_owner, request.repository_name, request.hook_id
        )
        return _map_webhook_to_result(webhook, "reused")

    async def list_webhooks(
        self, request: WebhookListRequest
    ) -> list[WebhookProvisioningResult]:
        if not request.repository_owner:
            raise InvalidProvisioningRequestError(
                "repository_owner must be non-empty", field_name="repository_owner"
            )
        if not request.repository_name:
            raise InvalidProvisioningRequestError(
                "repository_name must be non-empty", field_name="repository_name"
            )

        webhooks = await self._github_client.list_repository_webhooks(
            request.repository_owner, request.repository_name
        )
        return [_map_webhook_to_result(w, "reused") for w in webhooks]

    async def delete_webhook(
        self, request: WebhookDeletionRequest
    ) -> WebhookDeletionResult:
        if not request.repository_owner:
            raise InvalidProvisioningRequestError(
                "repository_owner must be non-empty", field_name="repository_owner"
            )
        if not request.repository_name:
            raise InvalidProvisioningRequestError(
                "repository_name must be non-empty", field_name="repository_name"
            )
        if request.hook_id <= 0:
            raise InvalidProvisioningRequestError(
                "hook_id must be a positive integer", field_name="hook_id"
            )

        await self._github_client.delete_repository_webhook(
            request.repository_owner, request.repository_name, request.hook_id
        )
        return WebhookDeletionResult(hook_id=request.hook_id, deleted=True)

from dataclasses import dataclass

import httpx


# --- Exceptions ---

class GitHubClientError(Exception):
    pass


class _GitHubErrorBase(GitHubClientError):
    def __init__(
        self,
        message: str,
        status_code: int | None,
        http_method: str,
        request_url: str,
        response_body: str | None,
        github_request_id: str | None,
        documentation_url: str | None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.http_method = http_method
        self.request_url = request_url
        self.response_body = response_body
        self.github_request_id = github_request_id
        self.documentation_url = documentation_url


class RepositoryNotFoundError(_GitHubErrorBase):
    pass


class WebhookNotFoundError(_GitHubErrorBase):
    pass


class GitHubPermissionDeniedError(_GitHubErrorBase):
    pass


class GitHubApiError(_GitHubErrorBase):
    pass


# --- Typed result model ---

@dataclass
class GitHubWebhook:
    hook_id: int
    hook_api_url: str
    ping_url: str
    deliveries_url: str
    callback_url: str
    events: list[str]
    active: bool
    created_at: str | None
    updated_at: str | None


# --- Client ---

_BASE_URL = "https://api.github.com"


class GitHubClient:
    def __init__(self, token: str) -> None:
        if not token:
            raise ValueError("token must be non-empty")
        self._client = httpx.AsyncClient(
            base_url=_BASE_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    # --- Internal helpers ---

    def _parse_webhook(self, data: dict) -> GitHubWebhook:
        try:
            return GitHubWebhook(
                hook_id=data["id"],
                hook_api_url=data["url"],
                ping_url=data["ping_url"],
                deliveries_url=data["deliveries_url"],
                callback_url=data["config"]["url"],
                events=data["events"],
                active=data["active"],
                created_at=data.get("created_at"),
                updated_at=data.get("updated_at"),
            )
        except (KeyError, TypeError) as exc:
            raise GitHubApiError(
                message=f"missing required field in GitHub webhook response: {exc}",
                status_code=None,
                http_method="",
                request_url="",
                response_body=None,
                github_request_id=None,
                documentation_url=None,
            ) from exc

    def _extract_error_message(
        self, response: httpx.Response, response_body: str
    ) -> str:
        try:
            body_json = response.json()
            if isinstance(body_json, dict) and "message" in body_json:
                return str(body_json["message"])
        except Exception:
            pass
        if response.reason_phrase:
            return response.reason_phrase
        if response_body:
            return response_body
        return "GitHub API request failed"

    def _raise_for_status(
        self, response: httpx.Response, *, has_hook_id: bool
    ) -> None:
        if response.is_success:
            return

        response_body = response.text
        message = self._extract_error_message(response, response_body)
        github_request_id = response.headers.get("x-github-request-id")

        try:
            doc_url = response.json().get("documentation_url")
        except Exception:
            doc_url = None

        kwargs = dict(
            message=message,
            status_code=response.status_code,
            http_method=response.request.method,
            request_url=str(response.request.url),
            response_body=response_body or None,
            github_request_id=github_request_id,
            documentation_url=doc_url,
        )

        if response.status_code == 404:
            if has_hook_id:
                raise WebhookNotFoundError(**kwargs)
            else:
                raise RepositoryNotFoundError(**kwargs)
        if response.status_code in (401, 403):
            raise GitHubPermissionDeniedError(**kwargs)
        raise GitHubApiError(**kwargs)

    # --- Public operations ---

    async def list_repository_webhooks(
        self, repository_owner: str, repository_name: str
    ) -> list[GitHubWebhook]:
        response = await self._client.get(
            f"/repos/{repository_owner}/{repository_name}/hooks"
        )
        self._raise_for_status(response, has_hook_id=False)
        try:
            data = response.json()
            return [self._parse_webhook(item) for item in data]
        except GitHubClientError:
            raise
        except Exception as exc:
            raise GitHubApiError(
                message=f"failed to parse GitHub response: {exc}",
                status_code=response.status_code,
                http_method=response.request.method,
                request_url=str(response.request.url),
                response_body=response.text or None,
                github_request_id=response.headers.get("x-github-request-id"),
                documentation_url=None,
            ) from exc

    async def get_repository_webhook(
        self, repository_owner: str, repository_name: str, hook_id: int
    ) -> GitHubWebhook:
        response = await self._client.get(
            f"/repos/{repository_owner}/{repository_name}/hooks/{hook_id}"
        )
        self._raise_for_status(response, has_hook_id=True)
        try:
            return self._parse_webhook(response.json())
        except GitHubClientError:
            raise
        except Exception as exc:
            raise GitHubApiError(
                message=f"failed to parse GitHub response: {exc}",
                status_code=response.status_code,
                http_method=response.request.method,
                request_url=str(response.request.url),
                response_body=response.text or None,
                github_request_id=response.headers.get("x-github-request-id"),
                documentation_url=None,
            ) from exc

    async def create_repository_webhook(
        self,
        repository_owner: str,
        repository_name: str,
        callback_url: str,
        webhook_secret: str,
        events: list[str],
        active: bool,
    ) -> GitHubWebhook:
        response = await self._client.post(
            f"/repos/{repository_owner}/{repository_name}/hooks",
            json={
                "name": "web",
                "active": active,
                "events": events,
                "config": {
                    "url": callback_url,
                    "content_type": "json",
                    "insecure_ssl": "0",
                    "secret": webhook_secret,
                },
            },
        )
        self._raise_for_status(response, has_hook_id=False)
        try:
            return self._parse_webhook(response.json())
        except GitHubClientError:
            raise
        except Exception as exc:
            raise GitHubApiError(
                message=f"failed to parse GitHub response: {exc}",
                status_code=response.status_code,
                http_method=response.request.method,
                request_url=str(response.request.url),
                response_body=response.text or None,
                github_request_id=response.headers.get("x-github-request-id"),
                documentation_url=None,
            ) from exc

    async def update_repository_webhook(
        self,
        repository_owner: str,
        repository_name: str,
        hook_id: int,
        callback_url: str,
        webhook_secret: str,
        events: list[str],
        active: bool,
    ) -> GitHubWebhook:
        response = await self._client.patch(
            f"/repos/{repository_owner}/{repository_name}/hooks/{hook_id}",
            json={
                "active": active,
                "events": events,
                "config": {
                    "url": callback_url,
                    "content_type": "json",
                    "insecure_ssl": "0",
                    "secret": webhook_secret,
                },
            },
        )
        self._raise_for_status(response, has_hook_id=True)
        try:
            return self._parse_webhook(response.json())
        except GitHubClientError:
            raise
        except Exception as exc:
            raise GitHubApiError(
                message=f"failed to parse GitHub response: {exc}",
                status_code=response.status_code,
                http_method=response.request.method,
                request_url=str(response.request.url),
                response_body=response.text or None,
                github_request_id=response.headers.get("x-github-request-id"),
                documentation_url=None,
            ) from exc

    async def delete_repository_webhook(
        self, repository_owner: str, repository_name: str, hook_id: int
    ) -> None:
        response = await self._client.delete(
            f"/repos/{repository_owner}/{repository_name}/hooks/{hook_id}"
        )
        self._raise_for_status(response, has_hook_id=True)

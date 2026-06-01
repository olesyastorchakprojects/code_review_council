from __future__ import annotations

import base64
from dataclasses import dataclass, field
from urllib.parse import quote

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


class PullRequestNotFoundError(_GitHubErrorBase):
    pass


class RepositoryFileNotFoundError(_GitHubErrorBase):
    pass


class GitHubPermissionDeniedError(_GitHubErrorBase):
    pass


class GitHubApiError(_GitHubErrorBase):
    pass


# --- Typed result models ---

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


@dataclass
class GitHubPullRequestFile:
    path: str
    status: str
    additions: int
    deletions: int
    changes: int
    patch: str | None


@dataclass
class GitHubTreeFile:
    name: str
    path: str
    size: int | None


@dataclass
class GitHubTreeDirectory:
    name: str
    path: str
    directories: list[GitHubTreeDirectory] = field(default_factory=list)
    files: list[GitHubTreeFile] = field(default_factory=list)


@dataclass
class GitHubRepositoryTree:
    ref: str
    truncated: bool
    root: GitHubTreeDirectory


@dataclass
class GitHubRepositoryFile:
    path: str
    sha: str
    size: int
    content: str


# --- Client ---

_BASE_URL = "https://api.github.com"

_OP_GET_PR_FILES = "get_pull_request_files"
_OP_GET_FILE_CONTENTS = "get_file_contents"
_OP_HAS_HOOK_ID = "has_hook_id"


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
        self,
        response: httpx.Response,
        *,
        has_hook_id: bool = False,
        operation: str | None = None,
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
            if operation == _OP_GET_PR_FILES:
                raise PullRequestNotFoundError(**kwargs)
            if operation == _OP_GET_FILE_CONTENTS:
                raise RepositoryFileNotFoundError(**kwargs)
            if has_hook_id:
                raise WebhookNotFoundError(**kwargs)
            raise RepositoryNotFoundError(**kwargs)
        if response.status_code in (401, 403):
            raise GitHubPermissionDeniedError(**kwargs)
        raise GitHubApiError(**kwargs)

    def _parse_error(
        self, response: httpx.Response, exc: Exception
    ) -> GitHubApiError:
        return GitHubApiError(
            message=f"failed to parse GitHub response: {exc}",
            status_code=response.status_code,
            http_method=response.request.method,
            request_url=str(response.request.url),
            response_body=response.text or None,
            github_request_id=response.headers.get("x-github-request-id"),
            documentation_url=None,
        )

    def _decode_base64_content(
        self,
        response: httpx.Response,
        data: dict,
    ) -> str:
        try:
            encoding = data["encoding"]
            raw_content = data["content"]
        except (KeyError, TypeError) as exc:
            raise self._parse_error(response, exc) from exc

        if encoding != "base64":
            raise GitHubApiError(
                message=f"unsupported content encoding: {encoding!r}",
                status_code=response.status_code,
                http_method=response.request.method,
                request_url=str(response.request.url),
                response_body=response.text or None,
                github_request_id=response.headers.get("x-github-request-id"),
                documentation_url=None,
            )

        try:
            raw_bytes = base64.b64decode(raw_content)
        except Exception as exc:
            raise GitHubApiError(
                message=f"failed to base64-decode content: {exc}",
                status_code=response.status_code,
                http_method=response.request.method,
                request_url=str(response.request.url),
                response_body=response.text or None,
                github_request_id=response.headers.get("x-github-request-id"),
                documentation_url=None,
            ) from exc

        try:
            return raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise GitHubApiError(
                message=f"content is not valid UTF-8: {exc}",
                status_code=response.status_code,
                http_method=response.request.method,
                request_url=str(response.request.url),
                response_body=response.text or None,
                github_request_id=response.headers.get("x-github-request-id"),
                documentation_url=None,
            ) from exc

    # --- Public operations ---

    async def list_repository_webhooks(
        self, repository_owner: str, repository_name: str
    ) -> list[GitHubWebhook]:
        response = await self._client.get(
            f"/repos/{repository_owner}/{repository_name}/hooks"
        )
        self._raise_for_status(response)
        try:
            data = response.json()
            return [self._parse_webhook(item) for item in data]
        except GitHubClientError:
            raise
        except Exception as exc:
            raise self._parse_error(response, exc) from exc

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
            raise self._parse_error(response, exc) from exc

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
        self._raise_for_status(response)
        try:
            return self._parse_webhook(response.json())
        except GitHubClientError:
            raise
        except Exception as exc:
            raise self._parse_error(response, exc) from exc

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
            raise self._parse_error(response, exc) from exc

    async def delete_repository_webhook(
        self, repository_owner: str, repository_name: str, hook_id: int
    ) -> None:
        response = await self._client.delete(
            f"/repos/{repository_owner}/{repository_name}/hooks/{hook_id}"
        )
        self._raise_for_status(response, has_hook_id=True)

    async def get_pull_request_files(
        self,
        repository_owner: str,
        repository_name: str,
        pull_number: int,
    ) -> list[GitHubPullRequestFile]:
        response = await self._client.get(
            f"/repos/{repository_owner}/{repository_name}/pulls/{pull_number}/files"
        )
        self._raise_for_status(response, operation=_OP_GET_PR_FILES)
        try:
            data = response.json()
            return [
                GitHubPullRequestFile(
                    path=item["filename"],
                    status=item["status"],
                    additions=item["additions"],
                    deletions=item["deletions"],
                    changes=item["changes"],
                    patch=item.get("patch"),
                )
                for item in data
            ]
        except GitHubClientError:
            raise
        except Exception as exc:
            raise self._parse_error(response, exc) from exc

    async def get_repository_tree(
        self,
        repository_owner: str,
        repository_name: str,
        ref: str,
        recursive: bool = True,
    ) -> GitHubRepositoryTree:
        params: dict[str, str] = {}
        if recursive:
            params["recursive"] = "1"

        safe_ref = quote(ref, safe="")
        response = await self._client.get(
            f"/repos/{repository_owner}/{repository_name}/git/trees/{safe_ref}",
            params=params,
        )
        self._raise_for_status(response)
        try:
            data = response.json()
            truncated: bool = data["truncated"]
            entries: list[dict] = data["tree"]
        except (KeyError, TypeError) as exc:
            raise self._parse_error(response, exc) from exc

        root = GitHubTreeDirectory(name="", path="")
        dir_index: dict[str, GitHubTreeDirectory] = {"": root}

        def get_or_create_dir(dir_path: str) -> GitHubTreeDirectory:
            if dir_path in dir_index:
                return dir_index[dir_path]
            parent_path, _, name = dir_path.rpartition("/")
            parent = get_or_create_dir(parent_path)
            node = GitHubTreeDirectory(name=name, path=dir_path)
            parent.directories.append(node)
            dir_index[dir_path] = node
            return node

        try:
            for entry in entries:
                entry_path: str = entry["path"]
                entry_type: str = entry["type"]
                parent_path, _, name = entry_path.rpartition("/")

                if entry_type == "tree":
                    get_or_create_dir(entry_path)
                elif entry_type == "blob":
                    parent = get_or_create_dir(parent_path)
                    parent.files.append(
                        GitHubTreeFile(
                            name=name,
                            path=entry_path,
                            size=entry.get("size"),
                        )
                    )
                else:
                    raise GitHubApiError(
                        message=f"unexpected tree entry type: {entry_type!r}",
                        status_code=response.status_code,
                        http_method=response.request.method,
                        request_url=str(response.request.url),
                        response_body=response.text or None,
                        github_request_id=response.headers.get("x-github-request-id"),
                        documentation_url=None,
                    )
        except GitHubClientError:
            raise
        except (KeyError, TypeError) as exc:
            raise self._parse_error(response, exc) from exc

        return GitHubRepositoryTree(ref=ref, truncated=truncated, root=root)

    async def get_file_contents(
        self,
        repository_owner: str,
        repository_name: str,
        path: str,
        ref: str,
    ) -> GitHubRepositoryFile:
        response = await self._client.get(
            f"/repos/{repository_owner}/{repository_name}/contents/{path}",
            params={"ref": ref},
        )
        self._raise_for_status(response, operation=_OP_GET_FILE_CONTENTS)
        try:
            data = response.json()
        except Exception as exc:
            raise self._parse_error(response, exc) from exc

        if not isinstance(data, dict) or data.get("type") != "file":
            raise GitHubApiError(
                message="GitHub returned a non-file payload for the requested path",
                status_code=response.status_code,
                http_method=response.request.method,
                request_url=str(response.request.url),
                response_body=response.text or None,
                github_request_id=response.headers.get("x-github-request-id"),
                documentation_url=None,
            )

        content = self._decode_base64_content(response, data)

        try:
            return GitHubRepositoryFile(
                path=data["path"],
                sha=data["sha"],
                size=data["size"],
                content=content,
            )
        except (KeyError, TypeError) as exc:
            raise self._parse_error(response, exc) from exc

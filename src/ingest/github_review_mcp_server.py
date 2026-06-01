from __future__ import annotations

import dataclasses

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from ingest.github_client import (
    GitHubClient,
    GitHubClientError,
    GitHubApiError,
    GitHubPermissionDeniedError,
    RepositoryFileNotFoundError,
    RepositoryNotFoundError,
)


# --- Exceptions ---

class GitHubReviewMcpServerError(Exception):
    pass


class McpToolInputError(GitHubReviewMcpServerError):
    def __init__(self, message: str, tool_name: str) -> None:
        super().__init__(message)
        self.message = message
        self.tool_name = tool_name


class McpToolExecutionError(GitHubReviewMcpServerError):
    def __init__(
        self,
        message: str,
        tool_name: str,
        error_code: str,
        cause: Exception,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.tool_name = tool_name
        self.error_code = error_code
        self.cause = cause


# --- Typed result model ---

@dataclasses.dataclass
class GetFileContentsToolResult:
    path: str
    sha: str
    size: int
    content: str


# --- Server ---

_TOOL_NAME = "get_file_contents"
_TOOL_DESCRIPTION = (
    "Fetch repository-relative file contents from GitHub at a specific ref "
    "and return decoded UTF-8 text content."
)


class GitHubReviewMcpServer:
    def __init__(self, github_client: GitHubClient) -> None:
        if github_client is None:
            raise ValueError("github_client must not be None")
        self._github_client = github_client
        self._server: FastMCP | None = None

    def build_server(self) -> FastMCP:
        if self._server is not None:
            return self._server

        server = FastMCP("github-review")

        @server.tool(description=_TOOL_DESCRIPTION)
        async def get_file_contents(
            repository_owner: str,
            repository_name: str,
            path: str,
            ref: str,
        ) -> dict:
            try:
                result = await self.handle_get_file_contents(
                    repository_owner=repository_owner,
                    repository_name=repository_name,
                    path=path,
                    ref=ref,
                )
            except McpToolInputError as exc:
                raise ToolError(
                    exc.message,
                    data={"tool_name": exc.tool_name},
                ) from exc
            except McpToolExecutionError as exc:
                raise ToolError(
                    exc.message,
                    data={"tool_name": exc.tool_name, "error_code": exc.error_code},
                ) from exc
            return dataclasses.asdict(result)

        self._server = server
        return self._server

    async def handle_get_file_contents(
        self,
        repository_owner: str,
        repository_name: str,
        path: str,
        ref: str,
    ) -> GetFileContentsToolResult:
        self._validate(repository_owner, repository_name, path, ref)

        try:
            file = await self._github_client.get_file_contents(
                repository_owner=repository_owner,
                repository_name=repository_name,
                path=path,
                ref=ref,
            )
        except RepositoryFileNotFoundError as exc:
            raise McpToolExecutionError(
                message=exc.message,
                tool_name=_TOOL_NAME,
                error_code="file_not_found",
                cause=exc,
            ) from exc
        except RepositoryNotFoundError as exc:
            raise McpToolExecutionError(
                message=exc.message,
                tool_name=_TOOL_NAME,
                error_code="repository_not_found",
                cause=exc,
            ) from exc
        except GitHubPermissionDeniedError as exc:
            raise McpToolExecutionError(
                message=exc.message,
                tool_name=_TOOL_NAME,
                error_code="permission_denied",
                cause=exc,
            ) from exc
        except GitHubApiError as exc:
            raise McpToolExecutionError(
                message=exc.message,
                tool_name=_TOOL_NAME,
                error_code="github_api_error",
                cause=exc,
            ) from exc
        except GitHubClientError as exc:
            raise McpToolExecutionError(
                message=str(exc),
                tool_name=_TOOL_NAME,
                error_code="github_api_error",
                cause=exc,
            ) from exc

        return GetFileContentsToolResult(
            path=file.path,
            sha=file.sha,
            size=file.size,
            content=file.content,
        )

    def _validate(
        self,
        repository_owner: str,
        repository_name: str,
        path: str,
        ref: str,
    ) -> None:
        if not repository_owner.strip():
            raise McpToolInputError(
                message="repository_owner must not be empty",
                tool_name=_TOOL_NAME,
            )
        if not repository_name.strip():
            raise McpToolInputError(
                message="repository_name must not be empty",
                tool_name=_TOOL_NAME,
            )
        if not path.strip():
            raise McpToolInputError(
                message="path must not be empty",
                tool_name=_TOOL_NAME,
            )
        if not ref.strip():
            raise McpToolInputError(
                message="ref must not be empty",
                tool_name=_TOOL_NAME,
            )
        if path.startswith("/"):
            raise McpToolInputError(
                message="path must not start with /",
                tool_name=_TOOL_NAME,
            )

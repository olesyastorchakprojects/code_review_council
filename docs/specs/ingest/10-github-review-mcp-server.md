# GitHub Review MCP Server

## Responsibility

`github_review_mcp_server` is the narrow MCP integration module used by the PR
review flow.

It is responsible for:

- exposing an MCP tool for fetching repository file contents
- validating MCP tool input
- calling `GitHubClient` to fetch repository file contents
- converting typed Python results into MCP JSON results
- converting `GitHubClient` exceptions into MCP tool errors

It is not responsible for:

- deciding which file the agent should request
- fetching pull request metadata or changed files
- building review prompts
- performing review analysis
- managing GitHub authentication directly

## Module Shape

`github_review_mcp_server` must be implemented as a class:

- `GitHubReviewMcpServer`

It must not be implemented as a set of top-level functions.

`github_review_mcp_server.py` must use:

```python
from __future__ import annotations
```

## Python MCP Library

This module must use the official MCP Python SDK:

- package: `mcp`
- repository: `modelcontextprotocol/python-sdk`

This module must use the high-level server API:

- `FastMCP` from `mcp.server.fastmcp`

## Constructor

Constructor shape:

```python
GitHubReviewMcpServer(github_client: GitHubClient)
```

Constructor rules:

- `github_client` is required
- `github_client` must be stored on the instance
- the constructor must raise `ValueError` if `github_client` is `None`

## Lifecycle

`GitHubReviewMcpServer` owns the `FastMCP` server instance that it creates.

`GitHubReviewMcpServer` does not own `github_client`.

It must not call:

- `await github_client.aclose()`

Application runtime is responsible for constructing and closing `github_client`.

Application runtime is not responsible for tool registration.

Application runtime may be responsible for starting the returned `FastMCP`
server instance, but startup and transport wiring are outside this spec.

## Sync Model

`GitHubReviewMcpServer` must be asynchronous.

- `build_server` must be declared with `def`, not `async def`
- tool handlers must be declared with `async def`
- all calls to `GitHubClient` methods must be awaited

## Public Operations

`GitHubReviewMcpServer` must expose exactly these public operations:

1. `build_server`
2. `handle_get_file_contents`

### `build_server`

Signature:

```python
def build_server(self) -> FastMCP
```

Responsibility:

- create one `FastMCP` server instance
- register the `get_file_contents` MCP tool on that server instance
- register a typed async wrapper that calls `handle_get_file_contents`
- return the configured `FastMCP` instance

`build_server` must not create more than one MCP tool.

Tool registration mechanism:

- define a typed async nested function inside `build_server`
- that nested function must capture `self`
- apply `@server.tool()` to that nested function
- rely on `FastMCP` tool schema generation from the Python function signature
- do not apply `@server.tool()` directly to an instance method
- do not construct MCP tool schema from an external JSON file at runtime

### `handle_get_file_contents`

Signature:

```python
async def handle_get_file_contents(
    self,
    repository_owner: str,
    repository_name: str,
    path: str,
    ref: str,
) -> GetFileContentsToolResult
```

Responsibility:

- validate tool input
- call `github_client.get_file_contents(...)`
- convert the typed client result into `GetFileContentsToolResult`

`handle_get_file_contents` is an internal domain method used by the registered
MCP tool wrapper.

## Typed Result Model

Tool success results must use this typed model:

### `GetFileContentsToolResult`

`GetFileContentsToolResult` must be implemented as:

- `@dataclass`

- `path: str`
- `sha: str`
- `size: int`
- `content: str`

This result model must map directly from `GitHubRepositoryFile`.

The registered MCP tool wrapper must convert `GetFileContentsToolResult` into a
plain `dict` before returning to `FastMCP`.

## MCP Tool Definition

The server must register exactly one MCP tool:

- `get_file_contents`

### Tool Description

The tool description must state that the tool:

- fetches repository-relative file contents from GitHub
- reads the file at a specific `ref`
- returns decoded UTF-8 text content

### Input Schema

The MCP tool input schema must be derived by `FastMCP` from the registered
tool's typed Python signature.

The registered tool signature must expose exactly these required input fields:

- `repository_owner: str`
- `repository_name: str`
- `path: str`
- `ref: str`

### Output JSON Shape

The MCP tool success result JSON must be:

```json
{
  "path": "task-manager/src/store.rs",
  "sha": "196ed1a070626b1fcd68207acd265c854c2d6b50",
  "size": 3687,
  "content": "use std::collections::HashMap;\\n..."
}
```

## Input

`handle_get_file_contents` accepts:

- `repository_owner: str`
- `repository_name: str`
- `path: str`
- `ref: str`

## Validation Rules

Before calling `GitHubClient`, `handle_get_file_contents` must validate:

- `repository_owner.strip()` is non-empty
- `repository_name.strip()` is non-empty
- `path.strip()` is non-empty
- `ref.strip()` is non-empty
- `path` must not start with `/`

If any validation rule fails, the operation must raise `McpToolInputError`.

The validation layer must not normalize or rewrite:

- owner
- repository name
- path
- ref

It may trim only for emptiness checks.

## Output

On success, `handle_get_file_contents` must return:

`GetFileContentsToolResult`

Field mapping from `GitHubRepositoryFile`:

- `path <- path`
- `sha <- sha`
- `size <- size`
- `content <- content`

## Enums

No enums are required in this module.

## Error Contract

This module must use typed Python exceptions.

All module-specific exceptions must inherit from:

- `GitHubReviewMcpServerError`

`GitHubReviewMcpServerError` must inherit directly from `Exception`.

The following exceptions must inherit directly from
`GitHubReviewMcpServerError`:

- `McpToolInputError`
- `McpToolExecutionError`

### `McpToolInputError`

Raise when tool arguments fail local validation.

Required fields:

- `message: str`
- `tool_name: str`

### `McpToolExecutionError`

Raise when a `GitHubClient` exception must be translated into an MCP tool
error.

Required fields:

- `message: str`
- `tool_name: str`
- `error_code: str`
- `cause: Exception`

### Error Code Mapping

When `handle_get_file_contents` catches these `GitHubClient` exceptions, it
must raise `McpToolExecutionError` with these `error_code` values:

- `RepositoryFileNotFoundError` -> `file_not_found`
- `RepositoryNotFoundError` -> `repository_not_found`
- `GitHubPermissionDeniedError` -> `permission_denied`
- `GitHubApiError` -> `github_api_error`
- any other `GitHubClientError` -> `github_api_error`

No raw `GitHubClient` exception may escape from this module.

## MCP Error Mapping

When connected to an MCP framework, the module must expose these failures as
tool errors:

- `McpToolInputError` -> invalid tool input error
- `McpToolExecutionError` -> tool execution error

The tool error message must use the exception `message`.

If the MCP framework supports structured error metadata, the implementation must
include:

- `tool_name`
- `error_code`, for `McpToolExecutionError`

## Algorithm

### Operation: `build_server`

1. Create one `FastMCP` instance.
2. Register one tool named `get_file_contents`.
3. Attach the tool description.
4. Use a typed Python signature with these required arguments:
   - `repository_owner: str`
   - `repository_name: str`
   - `path: str`
   - `ref: str`
5. Define a typed async nested function inside `build_server`.
6. That nested function must capture `self`.
7. Apply `@server.tool()` to that nested function.
8. Inside that nested function:
   - call `await self.handle_get_file_contents(...)`
   - convert the returned `GetFileContentsToolResult` into a plain `dict`
   - return that `dict`
9. Return the configured `FastMCP` instance.

### Operation: `handle_get_file_contents`

1. Validate `repository_owner`, `repository_name`, `path`, and `ref`.
2. If validation fails, raise `McpToolInputError`.
3. Call:

   ```python
   await github_client.get_file_contents(
       repository_owner=repository_owner,
       repository_name=repository_name,
       path=path,
       ref=ref,
   )
   ```

4. If `github_client.get_file_contents(...)` raises:
   - `RepositoryFileNotFoundError`, raise `McpToolExecutionError` with
     `error_code="file_not_found"`
   - `RepositoryNotFoundError`, raise `McpToolExecutionError` with
     `error_code="repository_not_found"`
   - `GitHubPermissionDeniedError`, raise `McpToolExecutionError` with
     `error_code="permission_denied"`
   - `GitHubApiError`, raise `McpToolExecutionError` with
     `error_code="github_api_error"`
   - any other `GitHubClientError`, raise `McpToolExecutionError` with
     `error_code="github_api_error"`
5. On success, map the returned `GitHubRepositoryFile` into
   `GetFileContentsToolResult`.
6. Return `GetFileContentsToolResult`.

## Examples

### Example: Successful Tool Call

Input:

```json
{
  "repository_owner": "olesyastorchakprojects",
  "repository_name": "src_for_pr_review_app",
  "path": "task-manager/src/store.rs",
  "ref": "a547b039550a2cf8541ee4c7dbcad4d32dda96c9"
}
```

Output:

```json
{
  "path": "task-manager/src/store.rs",
  "sha": "196ed1a070626b1fcd68207acd265c854c2d6b50",
  "size": 3687,
  "content": "use std::collections::HashMap;\\n..."
}
```

### Example: Missing File

Input:

```json
{
  "repository_owner": "olesyastorchakprojects",
  "repository_name": "src_for_pr_review_app",
  "path": "task-manager/src/does_not_exist.rs",
  "ref": "a547b039550a2cf8541ee4c7dbcad4d32dda96c9"
}
```

Behavior:

- `GitHubClient` raises `RepositoryFileNotFoundError`
- the server raises `McpToolExecutionError`
- `error_code` must be `file_not_found`

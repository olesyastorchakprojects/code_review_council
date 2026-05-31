# GitHub Client

## Responsibility

`github_client` is the low-level GitHub integration module used by higher-level
ingest modules.

It is responsible for:

- calling GitHub REST API endpoints
- sending authenticated HTTP requests
- parsing GitHub JSON responses
- converting GitHub JSON into typed Python results
- converting low-level API failures into typed client exceptions

It is not responsible for business decisions such as:

- selecting whether a webhook should be created, reused, or updated
- detecting provisioning conflicts
- deciding ingest flow behavior

## Module Shape

`github_client` must be implemented as a class:

- `GitHubClient`

It must not be implemented as a set of top-level functions.

## Python HTTP Client

`github_client` must use `httpx`.

No other HTTP client may be chosen by the generator.

## Sync Model

`GitHubClient` must be asynchronous.

- it must use `httpx.AsyncClient`
- all public operations in this spec must be declared with `async def`

## Constructor

`GitHubClient` must accept a GitHub access token and create its own internal
`httpx.AsyncClient`.

Constructor shape:

```python
GitHubClient(token: str)
```

`GitHubClient` must validate that `token` is non-empty.

## Lifecycle

`GitHubClient` owns its internal `httpx.AsyncClient`.

`GitHubClient` must expose:

```python
async def aclose(self) -> None
```

`aclose()` must call `await` on the internal `httpx.AsyncClient.aclose()`.

The application shutdown flow is responsible for calling:

```python
await github_client.aclose()
```

## Public Operations Required For `webhook_provisioning`

1. `list_repository_webhooks`
2. `get_repository_webhook`
3. `create_repository_webhook`
4. `update_repository_webhook`
5. `delete_repository_webhook`

## Base URL

All operations must use the GitHub REST API base URL:

`https://api.github.com`

## Authentication

`GitHubClient` must configure authentication by itself.

It must create an internal `httpx.AsyncClient` with these default headers:

- `Authorization: Bearer {token}`
- `Accept: application/vnd.github+json`
- `X-GitHub-Api-Version: 2022-11-28`

All requests must use that internal authenticated client.

## Common Request Rules

All requests must:

- use `httpx`
- use JSON request bodies where a body is required
- treat non-success responses as errors according to this spec

`Accept: application/vnd.github+json` and
`X-GitHub-Api-Version: 2022-11-28` are already provided by the default headers
of the internal `httpx.AsyncClient`.

They must not be added again per request unless a specific request explicitly
overrides them.

## Typed Result Model

All webhook-related operations must use a typed result model:

`GitHubWebhook`

- `hook_id: int`
- `hook_api_url: str`
- `ping_url: str`
- `deliveries_url: str`
- `callback_url: str`
- `events: list[str]`
- `active: bool`
- `created_at: str | None`
- `updated_at: str | None`

## Field Mapping From GitHub JSON

`GitHubWebhook` fields must be filled from GitHub webhook JSON as follows:

- `hook_id <- id`
- `hook_api_url <- url`
- `ping_url <- ping_url`
- `deliveries_url <- deliveries_url`
- `callback_url <- config.url`
- `events <- events`
- `active <- active`
- `created_at <- created_at`
- `updated_at <- updated_at`

## Example GitHub Webhook JSON

The following JSON example shows the fields that must be parsed into
`GitHubWebhook`:

```json
{
  "type": "Repository",
  "id": 634279762,
  "name": "web",
  "active": true,
  "events": ["pull_request"],
  "config": {
    "content_type": "json",
    "insecure_ssl": "0",
    "secret": "********",
    "url": "https://example.com/github-webhook"
  },
  "updated_at": "2026-05-31T14:49:48Z",
  "created_at": "2026-05-31T14:49:48Z",
  "url": "https://api.github.com/repos/olesyastorchakprojects/src_for_pr_review_app/hooks/634279762",
  "test_url": "https://api.github.com/repos/olesyastorchakprojects/src_for_pr_review_app/hooks/634279762/test",
  "ping_url": "https://api.github.com/repos/olesyastorchakprojects/src_for_pr_review_app/hooks/634279762/pings",
  "deliveries_url": "https://api.github.com/repos/olesyastorchakprojects/src_for_pr_review_app/hooks/634279762/deliveries",
  "last_response": {
    "code": 502,
    "status": "connection_error",
    "message": "failed to connect to host"
  }
}
```

## Operation: `list_repository_webhooks`

### Input

- `repository_owner: str`
- `repository_name: str`

### Output

`list[GitHubWebhook]`

### Endpoint

`GET /repos/{repository_owner}/{repository_name}/hooks`

### Request Construction

- HTTP method: `GET`
- path parameters:
  - `repository_owner`
  - `repository_name`
- no request body

### Behavior

- call GitHub repository webhooks list endpoint
- parse the JSON array
- map each item into `GitHubWebhook`

### Pagination

For MVP, this operation must request only the first page and must not implement
pagination.

Ignoring `Link` headers is acceptable in MVP.

## Operation: `get_repository_webhook`

### Input

- `repository_owner: str`
- `repository_name: str`
- `hook_id: int`

### Output

`GitHubWebhook`

GitHub returns a webhook JSON object with HTTP `200 OK`.

### Endpoint

`GET /repos/{repository_owner}/{repository_name}/hooks/{hook_id}`

### Request Construction

- HTTP method: `GET`
- path parameters:
  - `repository_owner`
  - `repository_name`
  - `hook_id`
- no request body

### Behavior

- call GitHub repository webhook lookup endpoint
- parse the JSON object
- map it into `GitHubWebhook`

## Operation: `create_repository_webhook`

### Input

- `repository_owner: str`
- `repository_name: str`
- `callback_url: str`
- `webhook_secret: str`
- `events: list[str]`
- `active: bool`

### Endpoint

`POST /repos/{repository_owner}/{repository_name}/hooks`

### Behavior

The GitHub API request body must be built as:

- `name = "web"`
- `config.url = callback_url`
- `config.secret = webhook_secret`
- `config.content_type = "json"`
- `config.insecure_ssl = "0"`
- `events = events`
- `active = active`

### JSON Request Body Shape

```json
{
  "name": "web",
  "active": true,
  "events": ["pull_request"],
  "config": {
    "url": "https://example.com/github-webhook",
    "content_type": "json",
    "insecure_ssl": "0",
    "secret": "webhook-secret-value"
  }
}
```

### Request Construction

- HTTP method: `POST`
- path parameters:
  - `repository_owner`
  - `repository_name`
- JSON body fields:
  - `name = "web"`
  - `active = active`
  - `events = events`
  - `config.url = callback_url`
  - `config.content_type = "json"`
  - `config.insecure_ssl = "0"`
  - `config.secret = webhook_secret`

### Output

`GitHubWebhook`

GitHub returns a webhook JSON object with HTTP `201 Created`.

## Operation: `update_repository_webhook`

### Input

- `repository_owner: str`
- `repository_name: str`
- `hook_id: int`
- `callback_url: str`
- `webhook_secret: str`
- `events: list[str]`
- `active: bool`

### Endpoint

`PATCH /repos/{repository_owner}/{repository_name}/hooks/{hook_id}`

### Behavior

The GitHub API request body must be built as:

- `config.url = callback_url`
- `config.secret = webhook_secret`
- `config.content_type = "json"`
- `config.insecure_ssl = "0"`
- `events = events`
- `active = active`

### JSON Request Body Shape

```json
{
  "active": true,
  "events": ["pull_request"],
  "config": {
    "url": "https://example.com/github-webhook",
    "content_type": "json",
    "insecure_ssl": "0",
    "secret": "webhook-secret-value"
  }
}
```

### Request Construction

- HTTP method: `PATCH`
- path parameters:
  - `repository_owner`
  - `repository_name`
  - `hook_id`
- JSON body fields:
  - `active = active`
  - `events = events`
  - `config.url = callback_url`
  - `config.content_type = "json"`
  - `config.insecure_ssl = "0"`
  - `config.secret = webhook_secret`

### Output

`GitHubWebhook`

GitHub returns a webhook JSON object with HTTP `200 OK`.

## Operation: `delete_repository_webhook`

### Input

- `repository_owner: str`
- `repository_name: str`
- `hook_id: int`

### Output

No value.

Successful completion of the operation means GitHub accepted webhook deletion.

GitHub returns HTTP `204 No Content` on success.

### Endpoint

`DELETE /repos/{repository_owner}/{repository_name}/hooks/{hook_id}`

### Request Construction

- HTTP method: `DELETE`
- path parameters:
  - `repository_owner`
  - `repository_name`
  - `hook_id`
- no request body

## Exceptions

All operations may raise typed exceptions.

## Exception Hierarchy

All exceptions in this module must inherit from:

- `GitHubClientError`

`GitHubClientError` must inherit directly from `Exception`.

The following exceptions must inherit directly from `GitHubClientError`:

- `RepositoryNotFoundError`
- `WebhookNotFoundError`
- `GitHubPermissionDeniedError`
- `GitHubApiError`

### `RepositoryNotFoundError`

Raise when GitHub reports that the repository does not exist.

Required fields:

- `message: str`
- `status_code: int | None`
- `http_method: str`
- `request_url: str`
- `response_body: str | None`
- `github_request_id: str | None`
- `documentation_url: str | None`

### `WebhookNotFoundError`

Raise when GitHub reports that the repository exists but the requested webhook
does not exist.

Required fields:

- `message: str`
- `status_code: int | None`
- `http_method: str`
- `request_url: str`
- `response_body: str | None`
- `github_request_id: str | None`
- `documentation_url: str | None`

### `GitHubPermissionDeniedError`

Raise when GitHub reports insufficient permissions.

Required fields:

- `message: str`
- `status_code: int | None`
- `http_method: str`
- `request_url: str`
- `response_body: str | None`
- `github_request_id: str | None`
- `documentation_url: str | None`

### `GitHubApiError`

Raise for all other GitHub API failures and invalid response shapes.

`GitHubApiError` must carry structured error details.

Required fields:

- `message: str`
- `status_code: int | None`
- `http_method: str`
- `request_url: str`
- `response_body: str | None`
- `github_request_id: str | None`
- `documentation_url: str | None`

## Error Message Fallback Rule

For all typed exceptions in this module, `message` must be derived using this
priority order:

1. JSON response field `message`, if present
2. HTTP response reason phrase, if present
3. raw `response_body`, if non-empty
4. fallback literal `"GitHub API request failed"`

## HTTP Status To Exception Mapping

- `404` from operations that do not take `hook_id` ->
  `RepositoryNotFoundError`
- `404` from operations that take `hook_id` ->
  `WebhookNotFoundError`
- `403` -> `GitHubPermissionDeniedError`
- `401` -> `GitHubPermissionDeniedError`
- any other `4xx` -> `GitHubApiError`
- any `5xx` -> `GitHubApiError`
- malformed JSON or missing required fields -> `GitHubApiError`

## 404 Handling Note

For operations that include `hook_id`, GitHub returns the same HTTP `404`
status for both of these cases:

- repository does not exist
- webhook does not exist

GitHub does not provide enough information in the response status to
differentiate these cases reliably in MVP.

For MVP, `github_client` must treat all `404` responses from operations that
include `hook_id` as:

- `WebhookNotFoundError`

This is an intentional simplification for MVP.

## Parsing Rule

Raw GitHub JSON must not be returned to higher-level modules.

Higher-level modules must receive only typed Python results from
`github_client`.

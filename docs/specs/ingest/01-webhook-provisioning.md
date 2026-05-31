# Webhook Provisioning

## Responsibility

`webhook_provisioning` contains the business logic for GitHub webhook
provisioning.

It ensures that a repository has a webhook with the requested callback URL,
secret, events, and active flag.

This module uses a separate `github_client` module for all GitHub API calls.
`github_client` is specified separately in `05-github-client.md`.

## Dependencies

- GitHub API access is performed through `github_client`.
- `webhook_provisioning` does not perform HTTP calls directly.
- `webhook_provisioning` does not parse raw GitHub JSON directly.
- `github_client` returns typed results to this module.

## Module Shape

`webhook_provisioning` must be implemented as a class:

- `WebhookProvisioning`

## Constructor

`WebhookProvisioning` must receive `GitHubClient` through its constructor.

Constructor shape:

```python
WebhookProvisioning(github_client: GitHubClient)
```

`WebhookProvisioning` must not create `GitHubClient` internally.

## Sync Model

`WebhookProvisioning` must be asynchronous.

- all public operations in this spec must be declared with `async def`
- all calls to `GitHubClient` operations must be awaited

## Required `github_client` Interface

`webhook_provisioning` depends on the following `github_client` operations:

1. `list_repository_webhooks`
2. `get_repository_webhook`
3. `create_repository_webhook`
4. `update_repository_webhook`
5. `delete_repository_webhook`

The typed return model used by these operations is defined in
`05-github-client.md`:

- `GitHubWebhook`

## Public Operations

The module exposes four public operations:

1. `provision_webhook`
2. `get_webhook`
3. `list_webhooks`
4. `delete_webhook`

## Operation: `provision_webhook`

### Input

`WebhookProvisioningRequest`

- `repository_owner: str`
- `repository_name: str`
- `callback_url: str`
- `webhook_secret: str`
- `events: list[str]`
- `active: bool`

### Validation Rules

- `repository_owner` must be non-empty.
- `repository_name` must be non-empty.
- `callback_url` must be non-empty and must be a valid absolute URL.
- `webhook_secret` must be non-empty.
- `events` must be non-empty.
- `active` is a required field of `WebhookProvisioningRequest`.
- `WebhookProvisioningRequest` must not define a default value for `active`.

### Output

`WebhookProvisioningResult`

- `hook_id: int`
- `hook_api_url: str`
- `ping_url: str`
- `deliveries_url: str`
- `callback_url: str`
- `events: list[str]`
- `active: bool`
- `created_at: str | None`
- `updated_at: str | None`
- `provisioning_action: str`

### Allowed `provisioning_action` Values

- `created`
- `reused`
- `updated`

### Result Mapping From `GitHubWebhook`

The result fields must be filled from the typed webhook object returned by
`github_client` as follows:

- `hook_id <- webhook.hook_id`
- `hook_api_url <- webhook.hook_api_url`
- `ping_url <- webhook.ping_url`
- `deliveries_url <- webhook.deliveries_url`
- `callback_url <- webhook.callback_url`
- `events <- webhook.events`
- `active <- webhook.active`
- `created_at <- webhook.created_at`
- `updated_at <- webhook.updated_at`

`provisioning_action` is not taken from `github_client`. It is derived by this
module from the executed branch of the algorithm.

### Errors

On failure, the operation must raise one of these exceptions:

- `InvalidProvisioningRequestError`
- `RepositoryNotFoundError`
- `GitHubPermissionDeniedError`
- `WebhookProvisioningConflictError`
- `GitHubApiError`

### Error Conditions

#### `InvalidProvisioningRequestError`

Raise when any input field is missing or invalid.

This exception must inherit directly from `Exception`.

Required fields:

- `message: str`
- `field_name: str | None`

#### `RepositoryNotFoundError`

Raise when GitHub reports that the target repository does not exist.

#### `GitHubPermissionDeniedError`

Raise when GitHub reports insufficient permissions to manage repository
webhooks.

#### `WebhookProvisioningConflictError`

Raise when more than one existing webhook has the same `callback_url`.

This exception must inherit directly from `Exception`.

Required fields:

- `message: str`
- `callback_url: str`
- `matching_hook_ids: list[int]`

#### `GitHubApiError`

Raise on any other GitHub API failure or invalid GitHub response shape.

### Algorithm

Steps 4 through 15 form one conditional chain based on the number of candidate
webhooks.

1. Validate input.
2. Call `github_client.list_repository_webhooks(repository_owner,
   repository_name)`.
3. Select candidate webhooks whose `callback_url` equals `callback_url` from
   the request.
4. If more than one candidate exists, raise
   `WebhookProvisioningConflictError`.
5. Else if no candidate exists, call
   `github_client.create_repository_webhook(...)`
   with:
   - `callback_url = callback_url`
   - `webhook_secret = webhook_secret`
   - `events = events`
   - `active = active`
6. Map the returned typed webhook into `WebhookProvisioningResult`.
7. Set `provisioning_action = "created"`.
8. Return the created result.
9. Else if exactly one candidate exists, compare:
   - existing `callback_url`
   - existing `events` compared as sets, not as ordered lists
   - existing `active`
10. If all compared fields already match the request, map that existing webhook
   into `WebhookProvisioningResult` and set `provisioning_action = "reused"`.
11. Return the reused result.
12. If any compared field does not match, call
    `github_client.update_repository_webhook(...)` for that `hook_id` with:
    - `callback_url = callback_url`
    - `webhook_secret = webhook_secret`
    - `events = events`
    - `active = active`
13. Map the returned typed webhook into `WebhookProvisioningResult`.
14. Set `provisioning_action = "updated"`.
15. Return the updated result.

## Operation: `get_webhook`

### Input

`WebhookLookupRequest`

- `repository_owner: str`
- `repository_name: str`
- `hook_id: int`

### Validation Rules

- `repository_owner` must be non-empty.
- `repository_name` must be non-empty.
- `hook_id` must be a positive integer.

### Output

`WebhookProvisioningResult`

Field mapping is identical to `provision_webhook`, except:

- `provisioning_action <- "reused"`

### Errors

On failure, the operation must raise one of these exceptions:

- `InvalidProvisioningRequestError`
- `RepositoryNotFoundError`
- `WebhookNotFoundError`
- `GitHubPermissionDeniedError`
- `GitHubApiError`

### Algorithm

1. Validate input.
2. Call `github_client.get_repository_webhook(repository_owner,
   repository_name, hook_id)`.
3. Map the returned typed webhook into `WebhookProvisioningResult`.
4. Set `provisioning_action = "reused"`.

## Operation: `list_webhooks`

### Input

`WebhookListRequest`

- `repository_owner: str`
- `repository_name: str`

### Validation Rules

- `repository_owner` must be non-empty.
- `repository_name` must be non-empty.

### Output

`list[WebhookProvisioningResult]`

Each item must use the same field mapping as `get_webhook`, with:

- `provisioning_action <- "reused"`

### Errors

On failure, the operation must raise one of these exceptions:

- `InvalidProvisioningRequestError`
- `RepositoryNotFoundError`
- `GitHubPermissionDeniedError`
- `GitHubApiError`

### Algorithm

1. Validate input.
2. Call `github_client.list_repository_webhooks(repository_owner,
   repository_name)`.
3. Map each returned typed webhook into `WebhookProvisioningResult`.
4. Set `provisioning_action = "reused"` for every returned item.

## Operation: `delete_webhook`

### Input

`WebhookDeletionRequest`

- `repository_owner: str`
- `repository_name: str`
- `hook_id: int`

### Validation Rules

- `repository_owner` must be non-empty.
- `repository_name` must be non-empty.
- `hook_id` must be a positive integer.

### Output

`WebhookDeletionResult`

- `hook_id: int`
- `deleted: bool`

### Errors

On failure, the operation must raise one of these exceptions:

- `InvalidProvisioningRequestError`
- `RepositoryNotFoundError`
- `WebhookNotFoundError`
- `GitHubPermissionDeniedError`
- `GitHubApiError`

### Algorithm

1. Validate input.
2. Call `github_client.delete_repository_webhook(repository_owner,
   repository_name, hook_id)`.
3. Return:
   - `hook_id = hook_id`
   - `deleted = true`

## Python Error Contract

- On success, operations return the declared result type.
- On failure, operations raise the declared typed exception.
- Operations must not return `None`, `False`, or partial result objects.

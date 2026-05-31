# Webhook Receiver

## Responsibility

`webhook_receiver` receives GitHub webhook deliveries, validates them, extracts
the supported pull request event, normalizes it into an internal event
envelope, and pushes that envelope into a shared in-process `asyncio.Queue`.

## Module Shape

`webhook_receiver` must be implemented as a class:

- `WebhookReceiver`

## Constructor

`WebhookReceiver` must receive its dependencies through the constructor.

Constructor shape:

```python
WebhookReceiver(
    queue: asyncio.Queue,
    webhook_secret: str,
)
```

Constructor rules:

- `queue` must be the shared application queue used for ingest event handoff
- `webhook_secret` must be non-empty
- `WebhookReceiver` must not create the queue internally
- `WebhookReceiver` must not read the webhook secret from configuration by
  itself

## Sync Model

`WebhookReceiver` must be asynchronous.

- all public operations in this spec must be declared with `async def`
- queue operations must be awaited

## Queue Contract

`WebhookReceiver` uses a shared bounded in-process queue:

```python
asyncio.Queue(maxsize=1024)
```

Queue rules:

- the queue is shared with downstream application consumers
- the queue stores normalized internal event envelopes
- the queue is bounded to `1024` items in MVP
- `WebhookReceiver` must not resize or recreate the queue

## Public Operations

The module exposes one public operation:

1. `handle_github_webhook`

## Operation: `handle_github_webhook`

### Input

```python
headers: Mapping[str, str]
body: bytes
```

### Validation Rules

- `headers` must be provided
- `body` must be provided
- `body` must be the raw webhook request body bytes
- header lookup must be case-insensitive

Header normalization rule:

- `WebhookReceiver` must build a dictionary with lowercase header names before
  reading required headers

### Required Headers

The receiver requires these headers:

- `X-GitHub-Event`
- `X-GitHub-Delivery`
- `X-Hub-Signature-256`

If any required header is missing, the receiver must return a rejected result.

## Signature Validation

The receiver must validate only GitHub SHA-256 signatures.

Supported signature header:

- `X-Hub-Signature-256`

Unsupported signature header:

- `X-Hub-Signature`

Signature validation rules:

- the receiver must compute HMAC-SHA256 using the raw `body` bytes and
  `webhook_secret`
- the computed digest must be compared against `X-Hub-Signature-256`
- the comparison must be constant-time

If the signature header is missing or the signature is invalid, the receiver
must return a rejected result.

## Supported GitHub Events

The receiver supports only:

- GitHub event type `pull_request`
- GitHub action `opened`

All other GitHub events or actions must be ignored.

Ignored cases include:

- event type is not `pull_request`
- event type is `pull_request` but action is not `opened`

Ignored events are not errors.

## JSON Parsing

The receiver must parse `body` as JSON.

JSON parsing rules:

- parse the request body inside `WebhookReceiver`
- do not require a full typed GitHub payload model
- validate only the fields needed for the supported event

If JSON parsing fails, the receiver must return a rejected result.

## Example Supported GitHub JSON

The following JSON example shows the minimum fields used by this module for a
supported event:

```json
{
  "action": "opened",
  "number": 1,
  "pull_request": {
    "head": {
      "sha": "a547b039550a2cf8541ee4c7dbcad4d32dda96c9"
    }
  },
  "repository": {
    "name": "src_for_pr_review_app",
    "owner": {
      "login": "olesyastorchakprojects"
    }
  }
}
```

Field mapping from GitHub JSON into `PullRequestOpenedEvent`:

- `repository_owner <- repository.owner.login`
- `repository_name <- repository.name`
- `pull_request_number <- number`
- `head_sha <- pull_request.head.sha`

## Required Payload Fields For Supported Event

For `pull_request.opened`, the receiver must validate the presence of the
minimum required fields needed to build the internal event:

- repository owner login
- repository name
- pull request number
- pull request head SHA
- action

If any required field is missing, the receiver must return a rejected result.

## Internal Queue Payload

The queue payload must be a normalized typed internal event envelope.

The envelope must be reusable for future ingest event types.

The queue must not store raw GitHub JSON payloads.

## Typed Queue Event Types

The receiver must build these internal types:

### `EventEnvelope`

- `delivery_id: str`
- `event_type: str`
- `payload: EventPayload`

### `EventPayload`

`EventPayload` is the payload type carried inside `EventEnvelope`.

For MVP, the only supported payload type is:

- `PullRequestOpenedEvent`

Python type rule:

```python
EventPayload = PullRequestOpenedEvent
```

`event_type` determines which payload type is stored in `payload`.

### `PullRequestOpenedEvent`

- `repository_owner: str`
- `repository_name: str`
- `pull_request_number: int`
- `head_sha: str`

Envelope construction for a supported event:

- `delivery_id <- X-GitHub-Delivery`
- `event_type <- "pull_request.opened"`
- `payload <- PullRequestOpenedEvent(...)`

## Output

The public operation must return:

- `WebhookReceiveResult`

### `WebhookReceiveResult`

- `status: WebhookReceiveStatus`
- `delivery_id: str | None`
- `event_type: str | None`
- `reason: str | None`

### `WebhookReceiveStatus`

`WebhookReceiveStatus` must be a Python `StrEnum`.

Allowed values:

- `accepted`
- `ignored`
- `rejected`

Enum members must be used in code, for example:

- `WebhookReceiveStatus.ACCEPTED`
- `WebhookReceiveStatus.IGNORED`
- `WebhookReceiveStatus.REJECTED`

### Result Semantics

#### `accepted`

Use when:

- the request is valid
- the event is supported
- the internal event envelope was successfully pushed into the queue

#### `ignored`

Use when:

- the request is valid
- the event type or action is not supported in MVP

#### `rejected`

Use when:

- required headers are missing
- signature is missing
- signature is invalid
- JSON parsing fails
- required payload fields are missing
- queue insertion fails

## Result Field Population Rules

`WebhookReceiveResult.delivery_id` and `WebhookReceiveResult.event_type` must
be populated with any values that were successfully extracted before the result
was returned.

Rules:

- if `X-GitHub-Delivery` was successfully read, `delivery_id` must be set even
  for `rejected`
- if `X-GitHub-Event` was successfully read, `event_type` must be set even for
  `rejected`
- if a field was not yet available at the point of return, it must be `None`

## Result Reason Rules

`WebhookReceiveResult.reason` is a free-form string.

The format is not fixed, but it should clearly describe the outcome.

Recommended examples:

- `missing required header: x-github-delivery`
- `missing required header: x-hub-signature-256`
- `invalid signature`
- `unsupported event type: push`
- `unsupported pull_request action: synchronize`
- `invalid json body`
- `missing required payload field: pull_request.head.sha`
- `queue full`
- `queue insertion failed`

## Error Handling Model

`WebhookReceiver` must not use declared domain exceptions as its normal public
error contract.

The public contract is the typed result object:

- success-like cases return `WebhookReceiveResult`
- ignored cases return `WebhookReceiveResult`
- invalid input and queue failure cases return `WebhookReceiveResult`

Unexpected internal exceptions may still exist in code, but the intended public
contract of this module is the typed result.

## Queue Enqueue Rules

The receiver must push supported normalized events into the queue using:

```python
queue.put_nowait(envelope)
```

Queue enqueue success means:

- `queue.put_nowait(envelope)` completed successfully

If queue insertion fails for any reason, the receiver must return a rejected
result.

If the queue is full, `queue.put_nowait(envelope)` will raise `asyncio.QueueFull`
and the receiver must return a rejected result.

The receiver must not:

- retry queue insertion
- create a replacement queue
- mutate queue sizing

## Algorithm

1. Build a dictionary with lowercase header names for case-insensitive lookup.
2. Read `X-GitHub-Event`.
3. Read `X-GitHub-Delivery`.
4. Read `X-Hub-Signature-256`.
5. If any required header is missing, return
   `WebhookReceiveResult(status=WebhookReceiveStatus.REJECTED, ...)`.
6. Validate HMAC-SHA256 signature using `body` and `webhook_secret`.
7. If signature validation fails, return
   `WebhookReceiveResult(status=WebhookReceiveStatus.REJECTED, ...)`.
8. If `X-GitHub-Event` is not `pull_request`, return
   `WebhookReceiveResult(status=WebhookReceiveStatus.IGNORED, ...)`.
9. Parse `body` as JSON.
10. If JSON parsing fails, return
    `WebhookReceiveResult(status=WebhookReceiveStatus.REJECTED, ...)`.
11. Read `action` from the JSON payload.
12. If `action` is not `opened`, return
    `WebhookReceiveResult(status=WebhookReceiveStatus.IGNORED, ...)`.
13. Extract the required payload fields for `pull_request.opened`.
14. If any required payload field is missing, return
    `WebhookReceiveResult(status=WebhookReceiveStatus.REJECTED, ...)`.
15. Build `PullRequestOpenedEvent`.
16. Build `EventEnvelope`.
17. Call `queue.put_nowait(envelope)`.
18. If queue insertion raises `asyncio.QueueFull`, return
    `WebhookReceiveResult(status=WebhookReceiveStatus.REJECTED, ...)`.
19. If queue insertion raises any other exception, return
    `WebhookReceiveResult(status=WebhookReceiveStatus.REJECTED, ...)`.
20. Return `WebhookReceiveResult(status=WebhookReceiveStatus.ACCEPTED, ...)`.

## Python Contract Guidance

- the class must not depend on FastAPI request objects
- the class must accept transport-neutral inputs
- typed internal events must be constructed before queue handoff
- raw GitHub payloads must not be placed into the queue

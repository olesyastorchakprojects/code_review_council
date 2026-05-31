# Application Runtime

## Responsibility

The runtime is responsible for starting the application process, creating shared
dependencies, wiring modules together, exposing the HTTP API, starting
background tasks, and shutting resources down cleanly.

## Runtime Shape

The MVP runtime must use:

- one OS process
- one FastAPI application
- one in-process `asyncio.Queue(maxsize=1024)`

The runtime must not introduce:

- multiple worker processes
- Redis
- external queues
- separate background worker services

## Framework Choice

The HTTP application framework must be:

- `FastAPI`

The application server must be ASGI-compatible.

The runtime must use FastAPI lifespan for startup and shutdown.

It must not use deprecated `on_startup` or `on_shutdown` hooks.

## Settings

The runtime must create one shared settings object during startup.

### Settings Type

The settings object must be a typed Python model:

- `Settings`

### Required Settings Fields

- `app_host: str`
- `app_port: int`
- `github_token: str`
- `github_webhook_secret: str`

### Settings Source

Settings must be loaded from environment variables.

Required environment variables:

- `APP_HOST`
- `APP_PORT`
- `GITHUB_TOKEN`
- `GITHUB_WEBHOOK_SECRET`

### Startup Validation

The runtime must validate settings during startup.

If any required setting is missing or invalid, application startup must fail
immediately.

## Shared Runtime Objects

The runtime must create these shared objects during startup:

1. `Settings`
2. `GitHubClient`
3. `asyncio.Queue(maxsize=1024)`
4. `WebhookProvisioning`
5. `WebhookReceiver`
6. `EventConsumer`

## Construction Rules

The runtime must construct objects in this order:

1. load and validate `Settings`
2. create `GitHubClient(token=settings.github_token)`
3. create `queue: asyncio.Queue[EventEnvelope] = asyncio.Queue(maxsize=1024)`
4. create `WebhookProvisioning(github_client=github_client)`
5. create `WebhookReceiver(queue=queue, webhook_secret=settings.github_webhook_secret)`
6. create `EventConsumer(queue=queue)`

## Event Consumer

The MVP runtime must include a minimal background queue consumer:

- `EventConsumer`

### Responsibility

`EventConsumer` reads `EventEnvelope` items from the shared queue.

For MVP, it must:

- read events from the queue
- log that an event was received
- call `queue.task_done()` for every successfully retrieved queue item

It must not:

- persist events
- call GitHub
- trigger review orchestration
- update UI state

### Constructor

`EventConsumer` must be implemented as a class.

Constructor shape:

```python
EventConsumer(queue: asyncio.Queue[EventEnvelope])
```

### Public Operation

`EventConsumer` must expose:

```python
async def run_forever(self) -> None
```

### Consumer Loop

`run_forever()` must:

1. wait for the next queue item
2. log that the event was received
3. call `queue.task_done()`
4. continue to the next item

For MVP, the consumer does not transform or dispatch events further.

### Cancellation Behavior

If `run_forever()` receives `asyncio.CancelledError` during shutdown, it must
let that exception propagate and terminate cleanly.

It must not treat `CancelledError` as an application error.

### Unexpected Exceptions Inside The Loop

If processing of a queue item raises any exception other than
`asyncio.CancelledError`, `run_forever()` must not swallow it.

The exception must propagate out of `run_forever()`.

This is a deliberate MVP choice so that an unexpected consumer failure is
treated as a fatal runtime error.

## HTTP API

The runtime must expose exactly one HTTP endpoint in MVP:

- `POST /webhooks/github`

## Route Wiring

The HTTP route handler for `POST /webhooks/github` must be a thin adapter.

It must:

1. read request headers
2. read the raw request body as `bytes`
3. call `await webhook_receiver.handle_github_webhook(headers, body)`
4. convert `WebhookReceiveResult` into an HTTP response

The route handler must not:

- validate GitHub signatures itself
- parse GitHub JSON itself
- enqueue events itself

## HTTP Response Mapping

The route handler must map `WebhookReceiveResult.status` to HTTP responses as
follows:

- `WebhookReceiveStatus.ACCEPTED` -> HTTP `202 Accepted`
- `WebhookReceiveStatus.IGNORED` -> HTTP `200 OK`
- `WebhookReceiveStatus.REJECTED` -> HTTP `400 Bad Request`

This is an intentional MVP simplification.

`WebhookReceiveStatus.REJECTED` maps to HTTP `400 Bad Request` for all rejected
cases, including queue-related rejection such as queue full.

The HTTP response body shape is not fixed in MVP.

It must contain enough information to expose:

- status
- delivery_id
- event_type
- reason

## FastAPI Application State

The runtime must keep shared objects available for route handlers and shutdown
logic.

It may use:

- FastAPI application state
- one runtime container object attached to the application

The exact storage mechanism is not fixed in this spec.

## Startup Behavior

On application startup, the runtime must:

1. load settings
2. validate settings
3. construct shared runtime objects
4. register HTTP routes
5. start one background task for `EventConsumer.run_forever()`

If any startup step fails, the application must fail-fast and not continue
starting.

Startup and shutdown wiring must be implemented through FastAPI lifespan.

## Shutdown Behavior

On application shutdown, the runtime must:

1. cancel the `EventConsumer.run_forever()` background task
2. await background task shutdown
3. call `await github_client.aclose()`

The runtime must not leave `GitHubClient` open after shutdown.

## Failure Rules

### Startup Failures

The runtime must fail-fast on:

- invalid settings
- missing required settings
- `GitHubClient` construction failure
- queue construction failure
- module construction failure
- background consumer startup failure

### Runtime Failures

If `WebhookReceiver` returns `WebhookReceiveStatus.REJECTED`, the route handler
must return HTTP `400 Bad Request`.

If `EventConsumer.run_forever()` exits unexpectedly, the runtime must treat
that as a fatal runtime error.

## Runtime Algorithm

### Startup

1. Load environment variables into `Settings`.
2. Validate `Settings`.
3. Construct `GitHubClient`.
4. Construct shared queue.
5. Construct `WebhookProvisioning`.
6. Construct `WebhookReceiver`.
7. Construct `EventConsumer`.
8. Create the FastAPI application with lifespan.
9. Register `POST /webhooks/github`.
10. Start `EventConsumer.run_forever()` as one background task inside lifespan
    startup.
11. Finish application startup.

### Shutdown

1. Cancel the background consumer task.
2. Await task cancellation completion.
3. Call `await github_client.aclose()`.
4. Finish application shutdown.

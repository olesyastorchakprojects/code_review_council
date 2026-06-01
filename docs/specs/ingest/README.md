# Ingest Specs

This directory holds focused specs for the ingest component.

The goal is to avoid one oversized ingest document and instead capture decisions
in smaller specs that map cleanly to implementation modules.

## Current Scope

The ingest MVP is intentionally narrow:

- source: GitHub pull request webhooks
- initial event: `pull_request.opened`
- flow: `webhook -> PR sync -> ReviewPacket`
- review start: manual only
- idempotency: delivery deduplication by `delivery_id`, PR state awareness by
  `head_sha`
- forks: out of scope for now
- tracing: should be included from the beginning

## Minimal Module Set

The ingest MVP should start with a small number of modules.

### `github_client`

Provides low-level GitHub API access.

This module is responsible only for HTTP communication and JSON exchange with
GitHub. Business rules belong in higher-level modules.

### `webhook_provisioning`

Registers and manages GitHub webhook configuration for watched repositories.

### `webhook_receiver`

Accepts GitHub webhook requests, validates the request at the HTTP boundary,
and passes a normalized event into ingest flow.

### `ingest_orchestrator`

Coordinates the ingest lifecycle:

`webhook -> idempotency check -> PR sync -> ReviewPacket build -> persistence`

### `event_registry`

Owns webhook event idempotency and basic processing state.

### `repository_source`

Provides repository and PR data from GitHub.

This module is intentionally shared infrastructure rather than ingest-specific
logic. Anything related to fetching repository data should go here first and be
expanded over time as needed.

### `review_packet_builder`

Transforms synced GitHub PR data into a normalized internal `ReviewPacket`.

### `pr_repository`

Persists PR ingest state and any stored ingest outputs required by the MVP.

## Suggested Spec Breakdown By Module

### 1. `01-webhook-provisioning.md`

Defines how the system creates, updates, and removes GitHub webhook
configuration for watched repositories using `github_client`.

Recommended topics:

- provisioning inputs such as repository, callback URL, secret, and events
- create versus reuse versus update behavior
- returned hook metadata such as `hook_id`, `ping_url`, and `deliveries_url`
- delete-on-unwatch behavior
- provisioning error behavior

### 2. `02-webhook-receiver.md`

Defines the HTTP intake boundary for GitHub webhooks.

Recommended topics:

- accepted requests and headers
- supported GitHub events
- signature validation
- request normalization
- boundary between transport concerns and ingest flow

### 3. `03-ingest-orchestrator.md`

Defines the application-level ingest flow.

Recommended topics:

- end-to-end ingest lifecycle
- module interactions
- success and failure paths
- handoff into manual review state
- tracing handoff points

### 4. `04-event-registry.md`

Defines idempotency and event tracking.

Recommended topics:

- uniqueness rules for webhook events
- `delivery_id` usage for webhook delivery deduplication
- relation to `head_sha` for PR state deduplication
- duplicate event behavior
- ingest processing statuses

### 5. `05-github-client.md`

Defines low-level GitHub API operations and JSON contracts shared by higher
level modules.

Recommended topics:

- Python HTTP client choice
- request methods and endpoints
- authentication handling
- response parsing
- low-level error translation

### 6. `06-repository-source.md`

Defines the shared repository access boundary used by ingest.

Recommended topics:

- GitHub access responsibilities
- PR metadata fetch
- changed file and diff fetch
- repository metadata fetch
- extension path for future file-level context access

### 7. `07-review-packet-builder.md`

Defines the normalized ingest output contract.

Recommended topics:

- `ReviewPacket` schema
- required versus optional fields
- representation of PR metadata, repo metadata, changed files, and diffs
- what context is intentionally not embedded in the packet
- assumptions for future agent-requested context expansion

### 8. `08-pr-repository.md`

Defines the minimal ingest persistence model for pull requests.

Recommended topics:

- PR record shape
- stored ingest outputs
- ready-for-review state
- repository-to-PR linkage
- minimum persistence guarantees

### 9. `09-observability.md`

Defines tracing for the ingest flow.

Recommended topics:

- spans and events
- correlation identifiers
- trace attributes worth recording
- failures worth surfacing for debugging

### 10. `10-github-review-mcp-server.md`

Defines the narrow MCP server used by the PR review agent.

Recommended topics:

- MCP tool registration
- tool input schema
- mapping from MCP tool calls to `github_client`
- tool error translation
- minimal file-content access contract

## Open Questions To Close In Later Specs

- Should `ReviewPacket` contain only diff data or diff plus full contents of
  changed files?
- How much repository metadata should be embedded in the packet?
- Should the built `ReviewPacket` be persisted as a reproducible snapshot?
- What is the minimum persistence model for PR state in MVP?
- Which webhook failures are retryable versus terminal?

## Working Style

Each spec can stay short and decision-oriented.

When a question is still open, keep it explicit in the relevant spec rather
than forcing an early decision in the top-level document.

# Ingest MVP Starting Point

This document captures the decisions already made for the ingest component and
 the main open questions that should be resolved in follow-up specs.

It is intentionally incomplete. Its purpose is to serve as the starting point
 for deeper spec work.

## Decisions Already Made

### MVP Boundary

- The first ingest implementation covers only the GitHub path.
- The initial flow is `GitHub webhook -> PR sync -> ReviewPacket`.
- Review execution is not started automatically.
- Review is started manually after ingest completes.

### Supported Event Scope

- The initial supported event is GitHub `pull_request.opened`.
- `pull_request.synchronize` is out of scope for the first pass.
- Other PR lifecycle events are also out of scope for now unless they become
  necessary for implementation learning value.

### Simplicity Bias

- The ingest component should stay as simple as possible in MVP.
- If a feature makes the project more product-like but does not materially help
  practice core skills, it should go to the backlog.
- Forked pull requests are out of scope for now.

### Idempotency

- Ingest must be idempotent.
- GitHub webhook `delivery_id` is used to deduplicate a specific webhook
  delivery.
- `head_sha` is used to identify the PR code state associated with a delivery.
- These solve different problems and should not be treated as interchangeable.

### Webhook Provisioning Direction

- Webhook provisioning is a separate module from webhook receiving.
- The provisioning module receives required values as input parameters rather
  than reading configuration directly.
- The webhook secret is an application secret passed into the module, not an
  SSH key and not a GitHub access token.
- One application-level `GITHUB_WEBHOOK_SECRET` is used for all watched
  repositories in MVP.

### Review Context Direction

- The system should provide the model with the whole pull request and repository
  metadata in the normalized ingest artifact.
- Additional repository context may be fetched later through tools when an
  agent asks for specific files or information.

### Observability

- Tracing should be included from the beginning.
- Metrics are not a priority for the ingest MVP.

## Questions Still Open

### ReviewPacket Contract

Still needs a dedicated spec:

- required metadata fields
- representation of changed files
- whether the packet includes only diff text or also full contents of changed
  files
- representation of repository metadata
- optional versus required fields

### Webhook Versus Sync Boundary

Still needs a dedicated spec:

- which payload fields are accepted directly from the webhook
- which data is always refreshed from GitHub during sync
- how much trust the system places in webhook payload data

### Persistence Model

Still needs a dedicated spec:

- PR record shape
- event ledger for idempotency
- whether review packets or snapshots are persisted
- minimum status model for ingest-owned state

### Failure Handling

Still needs a dedicated spec:

- duplicate event behavior
- malformed payload behavior
- sync retry rules
- terminal versus retryable errors

### Security Boundaries

Still needs a dedicated spec or section:

- webhook signature validation
- credential handling
- trusted versus untrusted fields

## Provisional End-to-End Flow

1. GitHub sends a `pull_request.opened` webhook.
2. The system validates and records the webhook event idempotently.
3. The system performs PR sync against GitHub.
4. The system builds a normalized `ReviewPacket`.
5. The system stores enough state to show the PR as available for manual review.
6. A user manually starts the review flow later.

## Out Of Scope For This MVP

- local repository ingest
- automatic review start
- PR update handling after additional commits
- forked pull request support
- advanced policy logic
- optimization for token efficiency or selective chunk routing

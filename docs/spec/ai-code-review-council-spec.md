# AI Code Review Council

## Overview

AI Code Review Council is a multi-agent code review system that analyzes a pull request or diff through multiple specialized reviewer agents and produces a single synthesized review.

The project is designed to maximize practice with:

- multi-agent systems
- agent protocols
- Python
- LangGraph
- structured artifacts
- human-in-the-loop workflows

This is a strong multi-agent use case because the agents are differentiated by real evaluation criteria rather than superficial personas.

## Core Value Proposition

The system reviews the same code change through several distinct lenses:

- architecture quality
- Rust correctness and performance
- security risks
- test quality

A synthesis layer then merges, deduplicates, prioritizes, and formats the findings into a final review artifact.

## Core Flow

At its core, the system follows a simple flow:

1. the application receives a PR or diff
2. the input is normalized into a shared `ReviewPacket`
3. specialized reviewer agents run in parallel
4. the system merges and deduplicates their findings
5. a synthesis layer prepares the final review output
6. the UI shows the results to the user

In short:

```text
input -> parallel review -> merge -> UI
```

All surrounding infrastructure such as watched repositories, webhooks, local repository mode, and review policies exists to reliably feed this core pipeline.

## Goals

- Build a realistic multi-agent workflow instead of a single-agent demo
- Use LangGraph as the orchestration backbone
- Integrate agent protocols in a meaningful way
- Support structured outputs and traceable evidence
- Keep a human reviewer in the loop for approval, rejection, and steering
- Create a strong portfolio project for applied AI and agent systems

## Initial Build Decisions

The following decisions are explicitly accepted for the initial implementation phase.

### MVP Boundary

The MVP should stay focused and avoid unnecessary breadth.

Accepted direction:

- a working backend review pipeline
- a CLI or developer-focused UI for triggering and inspecting reviews
- GitHub PR ingestion as the primary source
- Rust-first review quality
- Postgres-backed persistence

If time becomes constrained, GitHub PR plus webhook ingestion can remain the only source in the first version.

### Primary Ingestion Path

The primary ingestion path is:

- GitHub pull requests
- GitHub App and webhook integration
- GitHub `pull_request` events such as `opened` and `synchronize`
- MCP-enabled repository access where useful

This is the default and sufficient first path even if local repository mode is delayed.

### Agent Graph Shape

The initial orchestration pattern should be:

- supervisor
- parallel specialist reviewers
- synthesis

This means the system should use a supervisor node to prepare and route review work, run specialist reviewer agents in parallel, and then pass their outputs into synthesis.

### Initial PR Delivery Strategy

The initial implementation should optimize for learning speed and simplicity rather than token efficiency.

Accepted direction:

- send the whole PR context to each reviewer agent
- run all specialist agents against the same full pull request
- focus early testing on small pull requests
- delay smarter chunking or routing until it becomes clearly useful

This is an intentional tradeoff. The project objective is to deepen multi-agent and protocol skills first, not to prematurely optimize the system into a production-grade review platform.

If a simple and fast-to-implement improvement becomes obvious during development, the ingestion strategy can evolve later.

### Model Configuration

The architecture should support selecting models per agent.

Even if the first implementation uses the same default model in many places, the system should be designed so that each agent can have its own model configuration.

This applies especially to:

- supervisor
- architecture reviewer
- Rust reviewer
- security reviewer
- testing reviewer
- synthesis agent

### Development Interface

The initial development path should be backend-first.

Accepted direction:

- build the backend review pipeline first
- use CLI or developer-facing UI for early interaction
- delay a fuller product UI until the workflow is stable

### Integrations

The first architecture should assume:

- GitHub App integration
- GitHub webhooks
- MCP usage for repository and tool access

These are not optional stretch goals in the architecture direction; they are part of the intended first-class design.

### Persistence

Persistence should use Postgres from the beginning.

This supports:

- watched repositories
- pull request records
- review runs
- findings
- user decisions
- future evaluation artifacts

### Language Focus

The initial review quality target is Rust-first.

The system can remain extensible to other languages later, but early design, prompts, and examples should optimize for Rust pull requests.

### Evaluation

Evaluation strategy is intentionally still open and should be discussed separately before implementation goes too far.

This remains a planned design decision rather than a finalized one.

## Non-Goals

- Fully autonomous code changes in the first version
- Support for every language from day one
- Perfect static-analysis-level precision
- Replacing existing code review tools completely

## Primary User Story

As a developer, I want to submit a PR or diff to an AI review council, receive specialized review findings from multiple agents, approve or reject those findings, and export a final review summary for GitHub or markdown.

## Ingestion Model

The system should support two primary ingestion channels:

- watched repositories with GitHub webhook events
- local repository mode

The goal is to make the system feel like a real review platform rather than only a manual demo flow.

### Watched Repositories

Users can add repositories to a watched list.

For each watched repository, the system stores enough metadata to receive and manage incoming pull requests, such as:

- repository owner and name
- connection or installation details
- webhook status
- default branch
- enabled review policies

Once a repository is watched, incoming pull requests should appear in the UI under that repository.

### GitHub Webhook Flow

GitHub sends `pull_request` webhook events, especially:

- `opened`
- `synchronize`

When a webhook is received, the system should:

1. validate the webhook
2. create or update the pull request record
3. associate the PR with the watched repository
4. display the PR in the UI under that repository
5. decide whether to auto-start a review run or wait for a manual trigger

This means the product can ingest pull requests automatically without polling the repository continuously.

### Automatic UI Population

When a new PR is opened or updated, it should automatically appear in the interface as a reviewable item.

Suggested states:

- `new`
- `ready`
- `reviewing`
- `reviewed`
- `needs_attention`

### Review Trigger Strategy

The first version should strongly consider:

- automatic PR ingestion
- manual review start from the UI

This provides the benefits of event-driven intake without immediately forcing every PR through full automatic review. It reduces noise and keeps debugging simpler.

Later versions can support auto-review policies on open or synchronize events.

### Local Repository Mode

The system should also support local repository reviews for developer workflows before pushing to GitHub.

Supported local review entry points may include:

- current branch versus base branch
- last commit
- working tree diff

This mode should use local git data to construct the same normalized review input used by GitHub PR reviews.

### Unified Review Input

Even though the sources are different, the downstream review pipeline should work on a single normalized artifact.

The reviewer agents should not care whether the source came from:

- a GitHub pull request
- a webhook-triggered PR sync
- a local git repository

All ingestion paths should be normalized into a shared `ReviewPacket`.

## Reviewer Agents

### Architecture Reviewer

Focus:

- module boundaries
- cohesion and coupling
- separation of concerns
- responsibility leakage
- layering violations

### Rust Reviewer

Focus:

- ownership and borrowing issues
- async misuse
- error handling quality
- unnecessary cloning or allocations
- API and trait ergonomics

### Security Reviewer

Focus:

- authentication and authorization risks
- secrets handling
- trust boundaries
- unsafe input and output flows
- injection and exposure risks

### Testing Reviewer

Focus:

- missing tests
- weak assertions
- missing edge cases
- regression coverage gaps
- flaky test patterns

### Synthesis Agent

Focus:

- merge findings from all specialists
- deduplicate overlapping comments
- normalize severity
- rank evidence
- produce final review output

## Protocols

### MCP

Use MCP to connect agents to external tools and context sources such as:

- GitHub MCP
- filesystem MCP
- repository tools

This lets the system fetch PR metadata, changed files, file contents, repository context, and related test information in a structured way.

### A2A

Each reviewer agent can be modeled as a specialist with an Agent Card describing:

- capabilities
- accepted input artifact types
- output schema
- constraints
- escalation behavior

This makes the reviewer fleet feel like a real agent ecosystem rather than just internal prompt branches.

### AG-UI

Use AG-UI patterns for human steering and approval flows, for example:

- focus on security only
- rerun architecture and testing
- show only high-severity findings
- approve or reject selected findings

## Multi-Agent Patterns

The project intentionally exercises several important patterns:

- parallelization
- supervisor-workers
- evaluator-optimizer
- structured artifacts
- human-in-the-loop

## High-Level Workflow

```text
Ingestion
-> Diff Normalizer
-> Review Planner / Router
-> Parallel Reviewer Agents
-> Finding Normalizer
-> Deduper / Evaluator
-> Synthesis Agent
-> Human Review Node
-> Optional Re-run / Steering Loop
-> Final Review Artifact
```

## Product Scope

### MVP

- add repositories to a watched list
- receive GitHub `pull_request` webhook events for watched repositories
- automatically show incoming PRs in the UI under the correct repository
- support local repository review mode
- run 3 to 5 reviewer agents in parallel
- collect findings into a unified review feed
- allow approve and reject actions
- export final review as markdown or GitHub-ready comment

### V1+

- review modes such as `quick`, `deep`, and `security-only`
- file-aware routing such as Rust review only for `.rs` files
- baseline comparison between single-agent and council mode
- evaluation dashboard
- reviewer feedback memory based on accepted and rejected findings
- auto-review policies on PR open or synchronize

## Structured Artifacts

The project should avoid free-form agent output whenever possible.

### Finding Schema

```json
{
  "finding_id": "string",
  "title": "string",
  "severity": "low|medium|high|critical",
  "confidence": 0.0,
  "category": "architecture|rust|security|testing",
  "file_path": "string",
  "line_start": 0,
  "line_end": 0,
  "summary": "string",
  "why_it_matters": "string",
  "suggested_fix": "string",
  "evidence": ["string"],
  "duplicate_of": null
}
```

### Review Packet

The review packet should include:

- source type such as `github_pr` or `local_repo`
- PR metadata
- changed files
- diff chunks
- repository context
- language detection
- risk flags

### Finding Ledger

The ledger should track:

- all proposed findings
- finding status such as `proposed`, `approved`, `rejected`, `merged`
- source agent
- confidence
- evidence
- synthesis lineage

## Core Domain Entities

### Watched Repository

Represents a repository that the system tracks for pull request activity.

Suggested fields:

- repository identifier
- owner and name
- default branch
- webhook status
- enabled reviewers
- review policy settings

### Pull Request Record

Represents a PR known to the system.

Suggested fields:

- repository identifier
- PR number
- title
- current status
- base ref
- head ref
- head SHA
- last synchronized time

### Review Run

Represents one execution of the multi-agent review flow for a specific PR state or local diff snapshot.

Suggested fields:

- review run identifier
- source type
- source reference
- commit SHA or local snapshot identifier
- run status
- timestamps

### User Decision

Represents a human-in-the-loop action applied to findings or review flow.

Examples:

- approve finding
- reject finding
- rerun selected reviewers
- focus on security only

## Backend Service Direction

The backend can be split into the following logical services or modules:

- `Repository Service` for watched repositories
- `Webhook Ingest Service` for GitHub events
- `PR Sync Service` for fetching full PR context
- `Local Diff Service` for local git comparisons
- `Review Orchestrator` for LangGraph execution
- `Findings Service` for findings and user decisions
- `UI API` for repository, PR, run, and finding views

## Review Policies

Each watched repository should be able to define lightweight review policies.

Examples:

- automatically ingest PRs
- auto-review on PR open
- auto-review on PR synchronize
- enable only selected reviewers
- choose default review mode

Example policy shape:

```text
auto_ingest_prs = true
auto_review_on_open = false
auto_review_on_sync = false
enabled_reviewers = [architecture, security, testing, rust]
default_mode = deep
```

## Suggested Tech Stack

- Python
- LangGraph
- Pydantic
- FastAPI
- Postgres
- React frontend
- AG-UI-compatible interaction model
- Langfuse or OpenTelemetry
- `uv`
- `pytest`
- `ruff`
- `mypy`

## UI Direction

The UI should feel like a review console rather than a generic chatbot.

### Layout

- left panel: watched repositories with nested PR lists
- center panel: findings feed with severity and agent badge
- right panel: diff viewer, evidence, and suggested fix
- top bar: review mode toggle such as `Quick`, `Deep`, `Security`
- action bar: `Approve`, `Reject`, `Re-run`, `Synthesize again`

The UI should also include a dedicated area for local reviews so that GitHub PR reviews and local repository workflows can coexist cleanly.

### Visual Style

- light-first interface
- editorial or analyst feel rather than neon AI dashboard
- clear severity colors
- agent cards with strong specialization cues
- visible timeline or trace panel for agent runs

## Evaluation Strategy

To make the project strong beyond demo quality, evaluation should be built in early.

Key metrics:

- precision and recall of findings
- false positive rate
- duplicate rate
- finding acceptance rate
- synthesis quality
- cost per run
- time per run

Suggested evaluation assets:

- golden PR dataset
- expected findings set
- accepted versus rejected findings history
- comparison between single-agent and council mode

## Roadmap

### Phase 1

- add watched repositories
- ingest PR events from GitHub webhooks
- show PRs in the UI under repositories
- support local repository mode
- implement 3 reviewer agents
- implement synthesis agent
- define structured finding artifacts
- build simple review UI

### Phase 2

- add MCP integration
- add A2A agent cards
- add steering controls
- rerun selected agents
- build evaluation dataset
- add optional auto-review policies

### Phase 3

- post reviews back to GitHub
- add reviewer memory and personalization
- improve confidence calibration
- add smarter routing by file type and risk

## Why This Project Is Strong

This project is compelling because it demonstrates:

- genuine multi-agent specialization
- practical orchestration patterns
- protocol-aware system design
- measurable evaluation strategy
- human-centered review workflows

It has the potential to feel like a real applied AI system rather than a thin wrapper around a single model call.

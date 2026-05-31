# AI Code Review Council Architecture

## Overview

This document captures the high-level architecture of AI Code Review Council.

The goal is to define strong system boundaries early without overcommitting to low-level implementation details. The architecture should guide implementation while leaving room to refine component internals during development.

## Architectural Intent

The system should be designed around a simple core flow:

```text
input -> parallel review -> merge -> UI
```

At a high level, the architecture should:

- accept GitHub pull requests as the primary input source
- normalize external input into shared internal artifacts
- run multi-agent review orchestration through LangGraph
- persist review state and findings in Postgres
- expose results through a CLI or developer-oriented UI

## Major Layers

### 1. Ingestion Layer

The ingestion layer is responsible for bringing pull request data into the system.

Main components:

- GitHub App integration
- webhook receiver
- PR sync adapter
- review packet builder

Responsibilities:

- receive GitHub `pull_request` events
- validate incoming webhook payloads
- fetch or sync pull request context
- normalize the pull request into a shared internal artifact

Output:

- `ReviewPacket`

Important boundary:

This layer knows about GitHub, but it should not know how reviewer agents operate internally.

### 2. Orchestration Layer

The orchestration layer is the core reasoning and workflow engine of the system.

Main components:

- supervisor node
- parallel specialist reviewer nodes
- synthesis node

Responsibilities:

- manage the review workflow
- decide which reviewer agents run
- execute specialist reviewers in parallel
- collect and combine findings
- produce the final review result

Output:

- `ReviewRun`
- `Finding`
- `FinalReview`

Important boundary:

This layer owns flow control, but should remain independent from the user interface.

### 3. Agent Layer

The agent layer contains the specialized reviewers and synthesis logic.

Main components:

- architecture reviewer
- Rust reviewer
- security reviewer
- testing reviewer
- synthesis agent

Responsibilities:

- evaluate pull request changes from specialized perspectives
- apply domain-specific rubrics
- return structured findings
- optionally use different model configurations per agent

Output:

- domain-specific structured findings

Important boundary:

Agents should own judgment, not lifecycle orchestration.

### 4. Persistence Layer

The persistence layer is the system of record for review lifecycle and user interaction.

Main components:

- Postgres database
- repository records
- pull request records
- review run records
- finding records
- user decision records

Responsibilities:

- store watched repositories
- store known PRs and their states
- store review runs and findings
- store human approvals, rejections, and steering actions

Output:

- durable review state
- review history
- auditability for human and agent actions

Important boundary:

Persistence stores state, but should not contain orchestration behavior.

### 5. Interaction Layer

The interaction layer is how users observe and control the system.

Main components:

- CLI
- developer-focused UI
- backend API
- review actions API

Responsibilities:

- show watched repositories and pull requests
- start review runs
- display findings and final review output
- accept human decisions such as approve, reject, and rerun

Output:

- human-in-the-loop control surface

Important boundary:

This layer should talk to review state and review actions rather than directly to internal agent execution details.

## Core Data Flow

```text
GitHub Webhook
-> Ingestion Layer
-> ReviewPacket
-> LangGraph Orchestration
-> Parallel Reviewer Agents
-> Synthesis
-> Postgres
-> CLI / Dev UI
```

## Initial Review Input Strategy

The initial system should favor a simple review input strategy:

- ingest the full pull request
- build one shared PR-level review artifact
- provide that full PR context to each specialist reviewer
- rely on small pull requests during early development and testing

This keeps the architecture simple while the project focuses on multi-agent orchestration, agent roles, protocols, and review synthesis.

Smarter scope selection, chunking, or selective routing can be introduced later if they become clearly useful and quick to implement.

## Core Artifacts

The system should center around a small set of shared artifacts rather than ad hoc message passing.

- `ReviewRequest`
- `ReviewPacket`
- `ReviewRun`
- `Finding`
- `FinalReview`
- `UserDecision`

These artifacts should serve as the stable contract between major parts of the system.

## Key Architectural Boundaries

- `Ingestion` knows external platforms and inputs.
- `Orchestration` knows workflow and review flow control.
- `Agents` know expert judgment and specialized evaluation criteria.
- `Persistence` knows durable state and history.
- `Interaction` knows user-facing control and visibility.

This separation allows the system to evolve without tightly coupling transport, reasoning, storage, and UI concerns.

## Extension Points

The architecture should leave room for future expansion without redesigning the core flow.

Likely extension points:

- local repository mode
- additional reviewer agents
- evaluation layer
- GitHub comment publishing
- per-agent model routing
- auto-review policies

## Guiding Principle

The architecture should make it easy to evolve details during implementation.

That means:

- input sources can change without rewriting agent logic
- agent composition can evolve without rewriting ingestion
- UI can grow without changing orchestration internals
- storage models can expand without redefining the core review pipeline

The system should remain modular, review-centered, and artifact-driven from the start.

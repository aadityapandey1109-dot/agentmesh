<p align="center">
  <img src="docs/assets/agentmesh-banner.svg" alt="AgentMesh — collaborative AI engineering; animated proposed architecture" width="100%">
</p>

<h1 align="center">AgentMesh</h1>

<p align="center"><strong>Coordinate AI coding agents in one local development workspace.</strong></p>

<p align="center">
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-0ea5e9?style=flat-square"></a>
  <img alt="Status: design preview" src="https://img.shields.io/badge/status-design%20preview-64748b?style=flat-square">
  <img alt="Deployment: local first" src="https://img.shields.io/badge/deployment-local%20first-0891b2?style=flat-square">
  <img alt="Target: macOS" src="https://img.shields.io/badge/initial%20target-macOS-475569?style=flat-square">
</p>

> **Publication status:** This repository is currently a project design and documentation preview. The application source from the development machine has not yet been uploaded. Features, diagrams and acceptance criteria below describe the intended MVP, not verified production behavior. Installation and live-provider tests will be documented after the source arrives.

## Overview

AgentMesh is designed to let independently authenticated AI coding agents coordinate on a software project without requiring a separate cloud orchestrator. Each worker receives a bounded task, produces reviewable changes, reports blockers and saves checkpoints. A central coordinator manages state, validates completed work and transfers unfinished assignments when an eligible worker is available.

The first target is **Codex and Google Antigravity on one Mac**, with a localhost dashboard. Multi-device networking, other AI providers and local models are deliberately out of scope for this MVP.

## Implementation master prompt

The complete [AgentMesh V2 implementation, integration and testing master prompt](docs/IMPLEMENTATION_MASTER_PROMPT.md) is available for engineering agents and contributors. It documents source recovery, provider integrations, scheduling, checkpoints, collaboration, security, acceptance tests and a broader multi-device roadmap. Its extended Claude Code and four-laptop targets are future scope beyond the initial Codex + Antigravity localhost MVP; the document is a specification, not evidence of a working release.

## Contents

- [Implementation master prompt](#implementation-master-prompt)
- [Why AgentMesh?](#why-agentmesh)
- [Architecture](#architecture)
- [How agents collaborate](#how-agents-collaborate)
- [Failure recovery](#failure-recovery)
- [Provider compatibility](#provider-compatibility)
- [Installation and prerequisites](#installation-and-prerequisites)
- [Security](#security)
- [Verification plan](#verification-plan)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License and attribution](#license-and-attribution)

## Why AgentMesh?

| Challenge | Intended approach |
|---|---|
| Independent agents lack shared context | Versioned task specifications, interface contracts and checkpoint metadata |
| Two workers edit the same files | Isolated Git worktrees and controlled integration |
| A provider runs out of quota | Wait for or reassign to an eligible, authorized worker |
| A subprocess stops unexpectedly | Bounded retries, durable acknowledged checkpoints and explicit error states |
| Agents report success without proof | Validate actual changes and acceptance tests before completion |
| AI communication consumes unnecessary tokens | Compact structured messages and bounded iterations |

## Architecture

The architecture is local-first. Only the provider requests leave the laptop; no paid orchestration service, tunnel or external database is mandatory.

```mermaid
flowchart TD
    U[Developer] --> UI[Local dashboard]
    UI --> H[AgentMesh coordinator]
    H --> DB[(Durable local state)]
    H --> Q[Task scheduler and recovery]
    Q --> C[Codex adapter]
    Q --> A[Antigravity adapter]
    C --> W1[Isolated worktree A]
    A --> W2[Isolated worktree B]
    W1 --> V[Validation and controlled integration]
    W2 --> V
    V --> R[Project repository]
    W1 --> CP[Verified checkpoints]
    W2 --> CP
    CP --> Q
```

**Reference stack:** FastAPI, SQLite, React, Python connectors and Git worktrees are used by the original AgentMesh reference project. The exact versions and component paths of this repository will be confirmed when the implementation is uploaded.

## How agents collaborate

1. The developer defines an objective and bounded acceptance criteria.
2. The coordinator creates compatible tasks with explicit dependencies.
3. Authorized workers claim independent tasks and use isolated worktrees.
4. Workers return structured progress, decisions, interface contracts and artifacts.
5. The coordinator validates candidate changes and tests.
6. Integration occurs only after checks pass; conflicts are surfaced rather than overwritten.

```mermaid
sequenceDiagram
    participant H as Coordinator
    participant C as Codex
    participant A as Antigravity
    participant G as Git and validation
    H->>C: Assign backend task and contract
    H->>A: Assign frontend task and contract
    C-->>H: Checkpoint and API contract
    H->>A: Deliver verified contract
    A-->>H: Candidate frontend changes
    C-->>H: Candidate backend changes
    H->>G: Validate and integrate candidates
    G-->>H: Test evidence or conflict
```

This is an illustrative workflow, not a recording of a working deployment.

## Failure recovery

A checkpoint must contain recoverable code, not just a summary or commit identifier. The intended coordinator persists acknowledged artifacts and dispatches only to an eligible worker. An expired assignment must not be allowed to overwrite newer work.

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Running: Eligible worker
    Running --> Validating: Candidate received
    Validating --> Completed: Checks pass
    Validating --> Blocked: Tests or conflict
    Running --> Waiting: Worker unavailable
    Waiting --> Running: Restore verified checkpoint
    Waiting --> Blocked: Retry budget exhausted
    Blocked --> Pending: Authorized retry
    Completed --> [*]
```

If no eligible worker is available, AgentMesh should preserve acknowledged progress and wait. Uncheckpointed work may be lost in a crash; zero data loss is not promised.

## Provider compatibility

| Provider | Target interface | Current verification |
|---|---|---|
| OpenAI Codex | Official CLI, authorized local authentication | Pending source upload |
| Google Antigravity | Official headless CLI, authorized local authentication | Pending source upload |
| Deterministic test worker | Local simulation for scheduler tests | Planned; not a live AI provider |

Provider authentication, account entitlements and quotas remain governed by their respective services. AgentMesh does not provide unlimited AI usage, pool accounts or bypass authorization. No paid API fallback should run without explicit approval.

## Installation and prerequisites

**The application is not yet installable from this repository.** The following are planned prerequisites, not tested installation commands:

- macOS; Apple Silicon is the initial development target.
- Git, a compatible Python installation and Node.js for the reference frontend.
- Official Codex and Antigravity command-line tools.
- Authorized accounts eligible for their respective CLI usage.
- Internet connectivity for cloud AI inference.

Clone this documentation preview:

```bash
git clone https://github.com/aadityapandey1109-dot/agentmesh.git
cd agentmesh
```

After the source is uploaded, this section will provide exact dependency versions, setup commands, localhost URL, startup/shutdown instructions and troubleshooting. Do not attempt to run commands from an unrelated version of the reference repository.

### Cost and network model

The planned local coordinator and dashboard avoid mandatory hosting or networking subscriptions. Provider access may still require existing entitlements, and its availability is subject to current limits. No additional API spending is a design constraint, not a guarantee of free inference.

## Security

The intended implementation will:

- Bind exclusively to loopback by default; no public service exposure.
- Use official provider authentication and keep credentials out of project files.
- Redact logs and prevent secret-bearing files from being committed.
- Restrict worker execution to authorized project workspaces.
- Enforce subprocess timeouts, bounded retries and cancellation.
- Reject stale assignments, unsafe artifact paths and conflicting changes.
- Require review for destructive actions and external deployment.

Security features are acceptance criteria until implementation is verified.

## Verification plan

| Scenario | Required evidence |
|---|---|
| Local startup | Exact commands and successful health checks |
| Two real providers | Authenticated workers and actual file changes |
| Task coordination | Delivered contract and compatible outputs |
| Worker interruption | Restored acknowledged checkpoint; stale updates rejected |
| Recovery | Host restart and persisted state consistency |
| Code integration | Actual test/build results before merge |
| Quota exhaustion | Waiting state or eligible worker takeover |
| Security | No credentials in tracked source; authorized loopback access |

No live test results or production-readiness claims have been published.

## Roadmap

### Phase 1 — Local implementation

- [ ] Import and audit the current development source.
- [ ] Verify both provider adapters using official interfaces.
- [ ] Verify safe parallel scheduling and structured collaboration.
- [ ] Demonstrate durable checkpoint recovery and dashboard controls.
- [ ] Document reproducible macOS startup.

### Phase 2 — Hardening and release

- [ ] Test worker failure, duplicate claims, cancellation and restarts.
- [ ] Validate Git integration and conflict handling.
- [ ] Add regression tests and document actual results.
- [ ] Publish a real dashboard demonstration and setup guide.

## Contributing

Until the implementation is published, contributions can focus on reviewing the design and documenting reproducible workflows. Once the code arrives, use scoped branches, meaningful commits, test evidence and pull requests. Never include credentials, generated dependency folders or private project data.

## License and attribution

This repository is licensed under the [Apache License 2.0](LICENSE).

The project takes architectural reference from [aarav-pb02/AgentMesh](https://github.com/aarav-pb02/AgentMesh). Any imported source must preserve its original license and applicable attribution notices.

<p align="center"><sub>AgentMesh • Local-first AI coordination • Built around verifiable engineering workflows</sub></p>

# Agent Core v2 — Architecture and delivery gates

The existing static-analysis supervisor remains read-only. The local development agent is a separate explicitly authorized mode. The static SDD continues to apply to static analysis; it does not authorize runtime execution. Runtime code must never be enabled implicitly from a scan.

## Delivered in this increment

- Typed tool registry and explicit read/write/runtime modes.
- Bounded source exploration, path exclusions and human-approved atomic file replacement.
- Opt-in SQLite task/summary persistence and session resume.
- Multiline tasks, step budget and bounded returned command output.
- Tinker output capture for local PHP with conservative SQLite development preflight.
- Regression tests and a Windows/Linux CI matrix.

## Remaining delivery gates (not implemented)

1. P0: run existing and new tests, fix baseline failures, resolve any DB migrations and Windows launcher integration defects.
2. P0: real runtime isolation with restricted filesystem, network, CPU, memory, process tree and disk usage. Host commands remain explicitly trusted only. Validate effective Laravel connection in an isolated runtime, including Docker/Sail. Never use production credentials.
3. P0: centralize secret detection and file policies across existing analyzers, Bug Hunter exploration and code generation. Adversarial fixtures for symlinks, prompt injection, special files, resource exhaustion and malicious repositories.
4. P1: unify model adapters and tool dispatch across existing analyzers, repair, Bug Hunter and the interactive agent. Add structured planner, task DAG, cancellation, resumable execution, token/cost budgets and model capability tests.
5. P1: incremental AST/symbol index for Java/Spring, PHP/Laravel, Python and TypeScript. Build source-to-sink and cross-service evidence graphs; use supported language-specific parsers and benchmark precision/recall.
6. P1: versioned findings, evidence correlation, stable IDs, confidence/risk separation, false-positive review and analysis comparisons. Follow existing MINAGENT backlog for detector details.
7. P1: isolated reproduction tests and patch workflow using Git worktrees, verified diffs, regression tests and explicit PR approval. Connect report bug selection to investigation tasks.
8. P2: shared API and local authenticated web interface, live progress, approval queue, history, searchable architecture and finding reports. Preserve CLI and offline reports. Add GitHub/GitLab integrations and scoped MCP tools.
9. P2: observability, incremental analysis, performance measurements, packaging and end-to-end fixtures.

No item is complete merely because code exists. Record test evidence and known limitations before release. Current persistence stores selected metadata and redacted summaries, not a full replay or immutable audit. Current runtime is not isolated; configuration preflight is not proof of actual database connection. Redaction is heuristic.

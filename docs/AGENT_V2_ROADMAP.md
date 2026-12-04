# Agent V2 roadmap

This development branch extends the read-only analyzer with a separate opt-in development agent. Do not execute or edit untrusted repositories. Reconcile the existing SDD before extending the analyzer's execution boundary.

| Workstream | Status |
|---|---|
| Shared tool registry, validation, read/write/runtime modes | Initial implementation |
| Session persistence | Initial implementation |
| Task planning | Initial plan generation; evidence-based step transitions and replanning pending |
| Per-file undo | Session-local implementation; concurrency and persistent checkpoints pending |
| Docker runner | Experimental, partial read-only copy; integration tests and output limits pending |
| Tinker | Captured output, restrictive SQLite preflight; actual runtime connection verification pending |
| Semantic graph and incremental indexing | Initial Python AST graph; incremental indexing pending |
| Autonomous Bug Hunter | Pending |
| Repair and independent validation | Pending |
| Test generation | Pending |
| Database intelligence | Pending |
| Multi-repository impact analysis | Initial single-repository Python imports; cross-repository pending |
| Agent Studio UI | Local read-only chat, sessions, findings, patch preview, architecture diagrams; validation pending |
| Model routing and budget accounting | Pending |
| Agent delegation and collaboration | Sequential investigations with up to 3 specialists and consolidated synthesis; parallel execution and durable team sessions pending |
| MCP integration | Pending |
| Environment provisioning | Pending |
| PR review | Pending |
| Historical quality comparisons | Comparison primitives; persistence and UI pending |
| Migration workflows | Pending |
| Living documentation | Pending |
| Business rule extraction | Pending |

## Validation gates

Run the existing suite and new regression tests on Windows and Linux. Record actual outcomes. Validate Docker isolation using a trusted local image; never mount the Docker socket, host credentials or original repository. The current runner captures output in memory and copies only supported files, so it is not suitable for arbitrary hostile workloads. Trusted runtime is not isolated. Checkpoints cover agent writes only, not side effects of commands. Session storage is optional and redaction is heuristic.

Do not merge until the regression suite and security review are complete. Preserve the existing static analysis workflows.

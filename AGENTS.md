# AGENTS

See [`CLAUDE.md`](./CLAUDE.md) for build, configuration, architecture, and coding-convention guidance for this
repository — it is the canonical instructions file; this file intentionally just points to it to avoid drift.

Two rules apply to every agent working here:

- Validate gameplay changes autonomously on a real server and client (`docs/qa/AUTONOMOUS_RUNTIME_TESTING.md`); never
  ask the owner to type commands or capture screenshots before the automated options are exhausted.
- Every commit on `main` that changes what ships is released automatically (`docs/ci/CONTINUOUS_RELEASES.md`) and every commit passes the local
  SonarQube gate; do not push, merge or bypass either without the owner's approval.

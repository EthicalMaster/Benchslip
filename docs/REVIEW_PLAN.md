# Independent review and release plan

Use after each implementation phase and before any release. Review the actual diff against the last accepted baseline. Keep `REVIEW_LOG.md` with date, commit, scope, exact test commands/results, findings, evidence, decision and owner. Record uncertainty and distinguish tests run from tests suggested. Never claim a feature works because UI renders or because code was generated.

## Review passes
| Pass | Questions / concrete validation |
|---|---|
| Scope and correctness | Does the implementation satisfy acceptance criteria? Is each button connected? Are error, empty, loading, cancellation and retry states correct? |
| Simplicity | Ponytail-style review: remove unnecessary wrappers/duplicate code/dependencies only after reference search and tests. Keep readable code; shorter is not always better. Record why alternatives were rejected. |
| Architecture | Boundaries between UI, runner, adapter, storage and policy. Avoid hidden global state, cross-project leakage, unbounded concurrency. Check migration and rollback. |
| Security and privacy | Threat model for untrusted repo, config, malicious findings, shell injection, path/symlink escape, local HTTP CSRF/host attacks, secrets, reports, dependency install, sandbox, outbound network, provider data. No secret values in output. |
| Execution reliability | Missing executable, nonzero/unknown status, malformed JSON, huge logs, crash, stale lock, timeout, cancellation, orphaned process, disk full, duplicate runs, restart. |
| Evidence and policy | Real results with tool version/exit status/coverage; no fabricated scores. Required skipped/manual/error/cancelled checks block release. Not-applicable reason is explicit. Waivers must be scoped and expire. |
| Functional testing | Unit tests for pure functions, fixture-driven adapter tests, runner integration, browser e2e with synthetic data; prove negative controls fail as expected. |
| UX and accessibility | Keyboard, focus, contrast, screen-reader labels, reduced motion, responsive and compact density, readable failures, no misleading controls. |
| Performance | Time and memory on representative laptop, bounded child processes/output and DB size, no polling overload. Load only local isolated fixture. |
| Compatibility | Windows PowerShell clean checkout with spaces in paths, Python/Node versions, Docker optional, offline mode, installer/uninstall and upgrades. Linux CI separate. |
| Maintainability | Tool/license/redistribution inventory, pinned compatible versions, documentation, tests near adapter, no unused packages, reproducibility. |
| Release | Clean git diff, no private .env/database/logs, artifact hash, test matrix and actual results, rollback instructions, user approval before deployment. |

## Required adversarial fixture tests
- Project paths with spaces, Unicode, symlink/junction outside root and malformed manifests; reject or correctly normalize.
- Untrusted Git remote/protocol, dependency lifecycle script, command-looking arguments and fake tool executable; refuse execution outside trusted policy.
- Host header and cross-origin POST rejection; local web endpoint not public; state changes require confirmation.
- Scanner output containing injected HTML or commands; render text and redact secrets, never execute it. Structured parsers fail closed on invalid or unsupported schema.
- Outbound requests from browser tests and synthetic messaging/LLM fixtures; ensure no real sends or external calls.
- Cancellation kills subprocess descendants; resource ceilings; simultaneous runs and restart preserve consistent status.
- Known good vs bad fixtures: a passing suite and intentionally failing tests, API mismatch, vulnerable dummy code, missing tool and skipped mandatory check. Verify exit statuses differ.
- Compare reports from two revisions; fingerprints stable, counts honest, secrets not in exports; delete report/history with deliberate confirmation.

## Release policy
P0: safety/privacy/security boundary breach, destructive data behavior, real unsolicited send, execution of untrusted code, false green; block immediately. P1: required test failure, core workflow broken, packaging/install failure, migration corruption; block release. P2: significant usability/performance or optional capability issue; require documented mitigation or scoped waiver. P3: minor cosmetic/documentation issue; backlog with evidence. Severity labels are not universal scanner truth: retain original severity and reviewer rationale. No arithmetic average should override required blockers. Release only after required checks passed for the declared profile, manual review evidence recorded, coverage gaps disclosed and the owner accepts residual risk.

## Review report template
- Scope, revision, environment, policy version, artifacts
- Results table: check, required?, tool/version, executed command, status, evidence path, duration, limitations
- Findings: severity, title, file/line or endpoint, reproduction, impact, suggested fix, owner, status
- Decision: eligible / blocked / incomplete; rationale and waivers
- Tests not run, external accounts/infrastructure unverified, follow-up, rollback

The implementation agent must keep these plans updated, never remove tests to turn a failed run green, and never claim 100% assurance. Ask for credentials or manual setup only when essential; use synthetic fixtures otherwise. Do not upload source or personal data to remote AI or scanners without explicit consent. Deliver the artifact in the current session, not promises of future work.
Current increment: exercise both original suites, packaged CLI and negative controls. Require explicit evidence for Windows and target workflows.

Benchslip scope: review the standalone product. The owner excluded the Copilot-specific patch and workflows. Validate two independent stacks, retain external attestations as such, and keep native Windows acceptance open.

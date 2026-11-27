# Universal local software verification utility — implementation plan

Benchslip 0.1.0 | 27 November 2026 | Windows-first | working name only

## 1. Product charter
Build a durable local developer utility that coordinates existing testing tools, converts their real outputs to evidence, and reports whether a specific release satisfies a declared policy. It must not merely be an AI wrapper, a fake readiness dashboard, or a collection of shell shortcuts. It must work without Claude, cloud subscriptions, or AI credentials. Initially support trusted local Python/FastAPI, plain JS, Vite/React, Next.js and Docker repositories, including independent synthetic fixtures. Extend using adapters, not one hardcoded branch per application. Other languages and arbitrary remote repositories are explicitly unsupported until their adapters and isolation are tested. The user is the primary developer and must be able to explain significant decisions.

Name: propose five short, natural names that sound like ordinary developer utilities; avoid formulaic AI product names, fashionable suffixes, invented etymologies and trademark confusion. Check repository/package name availability before selection; pick one and record rationale, keep the working name until verified. No need to pretend that AI was not involved.

## 2. Inputs and acceptance workflow
- Import a local folder through a file picker or explicit path. Optionally clone an authorized Git repository into a dedicated workspace, only after user consent; no execution on import, no automatic dependency installation, no following symlinks outside scope. Record commit, dirty state, detected manifests, target origin and version. Clone without user-supplied shell commands; validate scheme and restrict remote protocols; never embed access tokens in URLs/logs.
- Show proposed checks and applicability, requirements, network access, expected artifacts, resource intensity and execution risk. User selects Quick, Standard, Release or custom profiles. Non-applicable checks explain why. Executable checks on third-party repositories require reviewed isolation; never run arbitrary repo scripts on the host by default.
- A running website is optional for static analysis. Browser/API/load checks require a local synthetic-data test instance or explicitly approved isolated target. Never load test production or third-party services. For an app that sends mail, messages or model calls, use fixture adapters and disabled outbound delivery.
- Execute checks asynchronously with cancellation, bounded timeouts/output, controlled concurrency, streaming progress, process-tree cleanup and disk/memory ceilings. Use structured command arrays with verified executable paths, no arbitrary shell execution. Explicit install flow separately shows source, pinned tool version, size, commands and permissions.
- Collect structured results and local reports with redaction; store per-run history and baseline diffs, export Markdown, JSON and SARIF when applicable. Findings need file/line or endpoint, source tool, rule, severity, evidence and reproduction. No raw secrets or personal account data in reports.
- Retest selected findings. Do not silently apply fixes. Export a compact repair brief to a coding agent; require user approval, diff and regression run before changes.

## 3. Architecture decision record (initial proposal, validate before commitment)
| Layer | Candidate | Why / trade-off |
|---|---|---|
| Desktop shell | Tauri + React/TS vs local browser shell | Tauri avoids bundled Chromium but Python sidecar, signing and Windows installer add complexity. Prove process lifecycle, packaging and update first. Local browser prototype is fallback, not a failure. |
| Backend | Python FastAPI or standard-library CLI service | Python scanner ecosystem; FastAPI for typed contracts if needed; no mandatory remote server. Keep core CLI independent of frontend. |
| Persistence | SQLite (local only) | Simple history and indexes, WAL for reads; single-writer semantics, schema migrations and backups. |
| Execution | Adapter registry + subprocess + isolated workers | Reuse tools; separate capability manifest and parser from runner. Avoid Docker socket exposure in untrusted workloads. |
| Browser | Playwright | Real browser testing, separate test contexts; not a security sandbox for malicious applications. |
| Frontend | React/TS + restrained Tailwind/shadcn + optional Anime.js | Consistent density, compact fonts, accessible motion and reduced-motion support; no animation that obscures evidence. |
| Optional AI | Local Ollama or authorized OpenAI-compatible gateway | Off by default; redact inputs and request consent for remote data; no AI authority over factual findings or release decisions. |

Suggested module boundaries: `core/` (models, policies, registry, scheduler), `adapters/` (manifest, runner arguments, parser), `discovery/`, `security/` (paths, secrets, isolation), `reports/`, `storage/`, `api/`, `ui/`, `cli/`, `fixtures/`, `tests/`, `docs/`, `packaging/`. Keep a minimal working vertical slice; don't create empty layers or duplicate libraries just to satisfy the diagram.

Canonical records: Project(id, root, revision, trust, stack, target); Tool(id, version, supported_stacks, requirements, risk, network_policy); Run(id, project, revision, policy_version, environment, started, ended); Check(run, adapter, status, duration, exit_code, coverage, artifact_refs); Finding(check, rule, severity, confidence, path, line, message, fingerprint, remediation, evidence); Policy(required checks, thresholds, waivers with expiration and reasons). Store no tokens in DB; use OS secret storage where supported. Status: queued/running/pass/fail/error/skip/manual/not_applicable/cancelled. Unknown exit code is error, not success. A pass only establishes the specified check.

## 4. Tool integration matrix
Select complementary adapters by profile; do not force all tools into every run. Verify upstream current docs/license, actual local version, CLI exit codes and machine-readable output before integration. Never auto-download binaries or copy arbitrary third-party install scripts.
| Area | Initial tools | Evidence and conditions |
|---|---|---|
| Code | Ruff, ESLint, Vulture, Knip | Structured findings; Vulture/Knip candidates require human verification. |
| Simplicity | Ponytail-inspired review; optional upstream skill with compatible agent | Not a test runner. Source-grounded review, no invented scoring or automatic deletion. |
| Duplicates/architecture | jscpd, dependency-cruiser | Add only for applicable JS/TS; configurable exclusions, no raw LOC targets. |
| Unit/regression | Pytest, Vitest, project-specific test commands | Executable code only in trusted isolated environment; explicit test configuration. |
| Browser | Playwright | Real assertions, screenshots/traces only with synthetic data; mobile/desktop, keyboard and state. |
| API | Schemathesis, Keploy | OpenAPI contract fuzzing and capture/replay on synthetic isolated targets; no private traffic or mutation endpoints without scoped fixtures. Windows Keploy via reviewed WSL/Linux path. |
| Security | Bandit, Gitleaks, OSV-Scanner or Trivy; Semgrep if justified | Mask secrets, distinguish first-party and dependencies, allow explicit network update for advisory DB. Validate license/redistribution. |
| UI and speed | Lighthouse, axe-core, visual regression via Playwright | Report actual measurements with environment; compare repeatable baselines, accessibility is not exhausted by automated scans. |
| Load | k6 or Locust | Rate/time caps, explicit local isolated target, no stress against third-party servers. |
| AI eval | Promptfoo or deterministic fixture-based evals | Optional model call, budget controls, injection and grounding tests; synthetic examples only. |
| Build/deploy | Native build command, Docker, GitHub Actions | Test artifact and environment; no deploy on audit by default. |

Upstream reference starting points: https://github.com/DietrichGebert/ponytail ; https://github.com/keploy/keploy ; https://playwright.dev/ ; https://github.com/GoogleChrome/lighthouse ; https://github.com/schemathesis/schemathesis ; https://github.com/astral-sh/ruff ; https://github.com/webpro-nl/knip ; https://github.com/gitleaks/gitleaks ; https://github.com/aquasecurity/trivy ; https://github.com/grafana/k6 . Reverify before implementation.

## 5. Ten implementation phases and explicit exit criteria
1. **Discovery and baseline:** inspect attached v0.1/v0.2 sources, run tests, inventory actual Windows hardware/tools, define supported scope, threat model and ADRs. Deliver `IMPLEMENTATION_PLAN.md`, `REVIEW_PLAN.md`, `DECISIONS.md`, `RISK_REGISTER.md`, `TEST_MATRIX.md` and `PROGRESS.md`; no false completion. Gate: baseline reproduced; unknowns recorded.
2. **Core and packaging spike:** typed models, adapter contract, CLI, mock adapter, safe subprocess runner, cancellation and process cleanup, SQLite migration; desktop sidecar proof. Gate: deterministic unit tests and Windows packaging spike or documented fallback.
3. **Projects and profiles:** local import, Git provenance, manifests (monorepo support), read-only remote clone opt-in, tool inventory and approved install manager. Gate: missing tools and unsupported stacks cannot appear as passed; path traversal and malformed manifests rejected.
4. **Source verification:** Ruff/Bandit/Vulture and ESLint/Knip adapters, Git diff hygiene, JS/Python syntax, duplicate code as justified. Gate: known-good and known-bad fixtures with expected rules and line evidence; safe parser handling.
5. **Functional and API:** Pytest/Vitest with fixtures, Playwright workflow templates, OpenAPI/Schemathesis, Keploy adapter or explicit external-session integration. Gate: demonstrate real failures, replay and safe action boundaries; no fabricated coverage.
6. **Security and isolation:** secret scans, dependency audit and selected container/semantic scans, worker isolation, credential handling, permissions, outbound deny-by-default for execution. Gate: no real secrets in artifacts, tests for hostile paths/config and timeout/cancel. If robust isolation is unavailable, disable untrusted execution.
7. **Performance and UI:** Lighthouse, axe, browser visual diffs, bounded load adapter. Gate: measured local fixture baselines, explicit budgets, responsive/keyboard UX, no production load.
8. **Reports and optional AI:** normalized findings, fingerprint/dedup, historical comparisons, release policy, exports and repair briefs; opt-in local AI review. Gate: known findings survive parser/export; prompt injection cannot execute tools; skipped/manual required checks block release. AI cannot overwrite evidence.
9. **Integration and CI:** documented portable CLI and GitHub Actions examples with least privilege, pinned actions reviewed, no secret upload or auto-deploy. Run independent synthetic projects on two different stacks. Gate: CI/local status consistent, reproducible exit codes (0 policy pass, 1 failed, 2 incomplete/configuration).
10. **Desktop release:** installer with clean uninstall, no admin unless justified, signed or clearly marked unsigned artifacts, startup/shutdown, recovery, upgrade/migration/rollback, accessibility, disk footprint and performance. Gate: clean Windows install and smoke test, no unexplained failures, release checklist and residual risk. Never call a release production-ready solely from tests.

## 6. UI and product requirements
- Projects sidebar: add folder, authorized clone, pinned/recent, target URL, revision/dirty state. Never silently change project while run active.
- Overview: readiness decision with reasons, required checks, coverage, finding counts and previous baseline. No fake percentages or invented charts.
- Engines: applicable checks, installed versions, install instructions and risk labels; allow disabling optional checks; required disabled checks mean incomplete.
- Run: timeline, elapsed time, queue, progress based on completed checks (not fake precision), cancel, retry and clear explanations.
- Findings: severity filters, file/line and copy reproduction, masked evidence, compare previous run, optional review notes.
- Reports: local history, JSON/Markdown/SARIF, artifact retention and deletion, privacy controls.
- Settings: executable paths, resources, trusted roots, browser/isolated worker, offline mode, optional AI, explicit network consent. Accessible keyboard navigation, focus, reduced motion, readable compact typography, light/dark support. No generic marketing hero, unnecessary animation, decorative status badges or mock UI claiming real execution.

## 7. Initial independent acceptance targets

Owner scope decision, 27 November 2026: the Copilot patch and its test target remain separate. Verify the new utility against independent trusted Python and JavaScript fixtures and its own source. Use no credentials or account access. Record the difference between parsing, executing authorized synthetic tests and importing external evidence.

## 8. Deliverables and definition of done
Source code, reproducible install/run commands, versioned configuration, changelog, release artifact, migration/rollback, unit/integration/e2e tests, fixtures, CI example, documented coverage and limitations, threat model, evidence-backed review, and report from a real synthetic audit. Each phase records changed files, tests with exact commands/results, decisions and trade-offs, unresolved risks, no claims for unexecuted checks. Keep changes focused and avoid rewrites when current code suffices. Use the companion review plan as mandatory release gates. No paid dependencies by default, no unnecessary external services, no real outreach automation.
Current increment: reproduce both baselines, prove zipapp packaging, use offline static checks first, record actual exits in PROGRESS.md.

Accepted product name: Benchslip. See DECISIONS.md for the search results, PROGRESS.md for phase exits, and TEST_MATRIX.md for evidence.

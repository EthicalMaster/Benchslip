Portable 0.2.0-rc1 delivery and current acceptance are recorded in [DELIVERY.md](DELIVERY.md). The ledger below records version 0.1.0.

# Review log · 27 November 2026

| Review boundary | Observation | Resolution / evidence |
|---|---|---|
| Baseline | Legacy launcher is HTTP-based and has a non-strict compatibility mode. | Both baseline suites passed unchanged. Independent product keeps its own stricter entry point. |
| Packaging | A prototype relying on a desktop wrapper would delay the first usable artifact. | Ran a zipapp packaging smoke, then rebuilt and ran the actual package. |
| Adapters | Vulture reports a two-component version. Initial strict version pattern rejected its valid output. | Accepted validated two- or three-component tokens. Reran real standard positive/negative fixtures. |
| Resource review | Source-derived diagnostic output could grow in memory. Directory-list membership could become quadratic. | Dual bounded pipe readers, timeouts, work limits and set-based membership. Output overflow and timeout regressions exercised. |
| Policy | Results from external suites need their execution state and provenance preserved. | Kept original release run immutable. Derived review binds evidence hashes, snapshot and explicit owner acceptance. Unknown XML, inconsistent counts and missing scanner coverage remain incomplete. |
| Privacy | Scanner stdout can contain code, comments and private text. | Structured fields only, no excerpts. HTML-escaping regression, no live integrations or credentials in tests. |
| Self-review | Real Bandit flagged subprocess import/launch (B404/B603), the literal status “pass” (B105), and ElementTree import/parse (B405/B314). | Subprocess arguments are built locally, use approved tools and no shell. “pass” is a status literal. XML has a byte cap and rejects DTD/entities and alternate encodings; depth limits apply after parsing. Preserve all five findings in evidence/self-review.json. The strict self-scan remains blocked. No suppression or waiver. |
| UX/platform | Tk imports, but there is no graphical display in the executor. Local display startup failed. Sandboxed Chromium launch also failed. | No claim of GUI or browser execution. Validate with the Windows checklist. |
| End-of-increment | Reviewed changed application modules and runner paths with static tools and regression tests. No external human review or signed release. | See TEST_MATRIX.md and evidence/. Keep broad release phases open. |

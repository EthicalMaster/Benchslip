<div align="center">

<img src="docs/readme-assets/banner.svg" width="100%" alt="BENCHSLIP — Audit. Verify. Correct. Repeat.">

# BENCHSLIP

**Audit. Verify. Correct. Repeat.**

![Status](https://img.shields.io/badge/status-Portable%20verification%20tool-e4a978?style=flat-square) [![GitHub Actions](https://github.com/EthicalMaster/Benchslip/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/EthicalMaster/Benchslip/actions/workflows/verify.yml) [![Last commit](https://img.shields.io/github/last-commit/EthicalMaster/Benchslip?style=flat-square)](https://github.com/EthicalMaster/Benchslip/commits/main)

Python · Node.js · SQLite · Docker · Playwright

Upstream references: [Keploy](https://github.com/keploy/keploy) · [Ponytail](https://github.com/DietrichGebert/ponytail).

</div>

## Open the web application

[Open Benchslip](https://benchslip-audit-desk.celestialamber2.chatgpt.site/) and sign in with the owner's ChatGPT account. Paste a public GitHub link or choose a local project folder. Browser audits parse Python, JavaScript, JSX and TypeScript syntax. Type checking, framework builds and functional tests require their own evidence. Local folder files are processed in the tab. Reports persist in this browser profile.

Enable watching for a GitHub repository or a folder selected with a supported live directory picker. Browsers with a snapshot-only file picker require you to select the folder again after editing. Reselecting the same directory with a supported live picker resumes its audit history in that browser. Snapshot-only pickers and older unlinked reports start a separate baseline. To audit a GitHub project while the site is closed, download the workflow in the dashboard and commit it under that project's `.github/workflows/benchslip.yml`. Each push or pull request produces a GitHub Actions artifact with JSON, HTML and a scoped correction prompt. These CI reports are stored on the target project's workflow run.



---

## Overview

A portable local project auditor that inventories sources, performs bounded checks, compares revisions and produces correction prompts or evidence reports. A green syntax check is never represented as a complete release verification.

## Capabilities

| Area | Details |
|---|---|
| **Audit targets** | Local folders or public GitHub revision archives; private projects through local checkouts. |
| **Check profiles** | Quick syntax and metadata checks; Standard adds configured Python analysis; Release requires functional, security, deployment and owner evidence. |
| **Tracking and repair** | Change detection, historical runs, check-level outcomes and correction briefs. |
| **Tool interoperability** | Optional reviewed Docker suites, Keploy JUnit import and Ponytail-inspired simplicity review; upstream tools are not bundled. |
| **Exports** | HTML, JSON, SARIF, brief and diff reports; SQLite run history. |

## Architecture

```mermaid
flowchart TD
  A[Local folder or public revision] --> B[Bounded inventory]
  B --> C[Quick or Standard scanners]
  C --> D[Check-level evidence]
  E[External reviewed test receipts] --> D
  D --> F{Profile requirements met?}
  F -->|Failed| G[Blocked]
  F -->|Missing| H[Incomplete]
  F -->|Satisfied| I[Eligible]
  G --> J[Correction brief and retest]
  H --> J
```

*Conceptual flow, not a screenshot, performance graph or proof of live integration.*

## Quick start and verification

Python 3.11+. Clone or extract the portable release, then double-click `Start-Benchslip.cmd` or run:

```powershell
py -3 -I .\Benchslip.pyz dashboard
py -3 -I .\Benchslip.pyz track "C:\Projects\my-app" --watch --interval 60
```
Developer verification:

```powershell
py -3 build.py
py -3 -m unittest discover -s tests -v
.\Verify-Windows.ps1
```
Use `Update-Benchslip.cmd` for fast-forward upgrades after reviewing local changes. Compare the packaged hash with `SHA256SUMS.txt`. Run optional browser smoke separately using `scripts/browser_smoke.py`.

## Repository map

| Path | Responsibility |
|---|---|
| `app/` | Inventory, scanners, evidence, dashboard and tracking |
| `app/web/` | Local dashboard UI |
| `hosted/` | Hosted adapter, gateway and browser runner source |
| `tests/` | Core engine and integration regressions |
| `evidence/` | Synthetic examples and review receipts |
| `docs/` | Decisions, test matrix, delivery and risks |

## Boundaries and release notes

- Eligible means the selected profile requirements were met, not that all project behavior is correct. Exit codes: eligible 0, blocked 1, incomplete 2.
- Missing, unsupported, skipped or unreviewed checks cannot be treated as passing. TypeScript/JSX/Docker coverage has explicit limitations.
- Optional external test execution must be reviewed and isolated. No automatic repairs or deployment. Hosted source exists; live availability is not verified.

## Documentation

- [Delivery and limitations](docs/DELIVERY.md)
- [Test matrix](docs/TEST_MATRIX.md)
- [Risk register](docs/RISK_REGISTER.md)
- [Decisions](docs/DECISIONS.md)
- [Example report](evidence/example-report.html)
- [Changelog](CHANGELOG.md)

## Repository activity

[Commit history](https://github.com/EthicalMaster/Benchslip/commits/main) · [Pulse / activity graph](https://github.com/EthicalMaster/Benchslip/pulse) · [Issues](https://github.com/EthicalMaster/Benchslip/issues)

## License

No root license file was visible in the reviewed tree. Do not assume unrestricted redistribution. Third-party components retain their own terms.

<details>
<summary>Previous README and documentation provenance</summary>

[Original README at the reviewed revision](https://github.com/EthicalMaster/Benchslip/blob/3e8c990126a4873c378c530ff9b6cd8941ad01f3/README.md). The previous file remains in Git history, including detailed historical commands and release notes. This overview reflects the inspected default branch, not unpublished local work.

</details>

---

<div align="center"><sub>ETHICALMASTER · DOCUMENTATION SERIES / 13</sub></div>

### Building the adjustable glass dashboard

The portable and hosted editions share the compiled dashboard. From `ui/`, run `npm ci`, `npm run typecheck`, then `npm run build`. Run `python build.py` from the repository root to package the desktop app. The React appearance controls live in `ui/components/ui/adjustable-glass-dashboard.tsx`; the shadcn configuration maps `@/components/ui` to this folder. Tailwind styles are authored in `ui/glass.css`, and the existing audit interactions in `ui/audit.js`. The supplied room photograph is bundled for offline use.

# Benchslip

Audit a local project folder or public GitHub repository, compare changes, and export a correction prompt with the failing checks. The desktop launcher opens a private browser dashboard on your own computer. The portable release requires Python 3.11+.

## Start on Windows

Extract the package. Double-click **Start-Benchslip.cmd** and keep its console open. Paste your project path or the root URL of a public GitHub repository. Select **Run audit**. Use **Check for changes** to refresh every minute while the dashboard is open. The last source and engine settings are saved locally. Private repositories work through a local checkout.

**Quick** checks source syntax. **Standard** adds the selected Python analysis engines. **Release** also requires functional, security, deployment and owner evidence. The dashboard shows actual counts, file changes, history, check-level evidence, and downloadable reports. Open **Troubleshooter** from any screen. Ctrl+C in the console stops the server.

```powershell
py -3 -I .\Benchslip.pyz dashboard
py -3 -I .\Benchslip.pyz track "C:\Projects\my-app" --watch --interval 60
py -3 -I .\Benchslip.pyz track https://github.com/DietrichGebert/ponytail
```

Local tracking hashes files within the permitted inventory, including styles and assets. Generated directories, most hidden directories, key files and dotenv files are excluded from ancillary tracking. A revision change retriggers GitHub checks against the pinned default-branch archive. Manual runs always retest. Remote requests use HTTPS. The dashboard uses a loopback-only HTTP listener and a per-launch session secret. No account or model service is required.

## Engines and evidence

| Choice | When to use it | What appears in the report |
|---|---|---|
| Python, Node, Ruff, Bandit, Vulture | Source syntax and targeted diagnostics | Executed checks with statuses, paths, lines and rule IDs where available |
| Optional Docker image | Explicitly reviewed local Python unittest or Node fixture suites | Runner exit and discovered count. Supply an installed image ID containing the runner. Only scanner-selected files are staged. |
| Keploy | Regression testing for an API with recorded test cases | After a replay, export JUnit with an upstream version supporting `keploy report --format junit`. In Results, attach the XML and confirm the snapshot. A new report retains the original and stores the evidence hash and aggregate counts. |
| Ponytail-inspired review | Keep a proposed repair focused | Expand the simplicity review in Results. It gives the fixing assistant source-grounded constraints and asks it to verify callers and tests. The prompt is advisory. |
| Playwright | Exercise the dashboard itself | The smoke script covers a real Chromium workflow, export, replay import, history and error recovery. |

Upstream references: https://github.com/keploy/keploy and https://github.com/DietrichGebert/ponytail. Benchslip stores the Keploy report summary, and does not bundle either upstream tool. Actual recording, replay, and coding-agent work run separately. A passing import never clears another missing check. Re-audit after applying a fix.

## Developer verification

```powershell
py -3 build.py
py -3 -m unittest discover -s tests -v
.\Verify-Windows.ps1
```

For the optional browser smoke, install Playwright in a developer environment, set TEST_CHROME to a local Chromium executable, then run `python scripts/browser_smoke.py`. The ZIP includes an unsigned portable launcher. See docs/DELIVERY.md for release acceptance, limits and recovery.

## How to read a run

| Profile | Required evidence |
|---|---|
| Quick | Python compiler syntax check, Node syntax check on applicable plain JS and detected manifest checks. The Node path is explicit. |
| Standard | Quick plus Ruff, Bandit and Vulture on each Python file. Python tools operate on one file at a time. Vulture uses its 100%-confidence filter and leaves candidates for review. |
| Release | Standard plus a functional report, external dependency/secret review, build/deployment rehearsal and explicit owner acceptance. |

Any failed required check yields **blocked (exit 1)**. Missing, unsupported, cancelled, manual or errored coverage yields **incomplete (exit 2)** unless a failure already blocks the run. Only satisfied requirements yield **eligible (exit 0)** for the named profile. A quick pass covers the enumerated sources and checks. Static checks parse source. A separately selected local Docker fixture suite executes tests. Planning recognizes certain React, Next.js, Vite, FastAPI and Docker markers. TypeScript, JSX and Docker sources encountered in scope produce incomplete coverage. A manifest alone cannot establish that a framework works.

## Optional Python checks

Reuse trusted, separately installed executables. If you choose to download these tools, the following example installs the three versions verified on Linux. Windows wheels and transitive dependency resolution have not been validated. The app does not invoke these commands. Keep the venv outside the target. Only select a tool installation and plugins you trust.

```powershell
py -3 -m venv .scanner-tools
.\.scanner-tools\Scripts\python.exe -m pip install "ruff==0.17.6" "bandit==1.9.4" "vulture==2.16"
$bin = (Resolve-Path .scanner-tools\Scripts).Path
py -3 -I .\Benchslip.pyz scan .\fixtures\python-negative --profile standard --ruff "$bin\ruff.exe" --bandit "$bin\bandit.exe" --vulture "$bin\vulture.exe"
```

Expected exit 1. Look for F401 at line 1, B101 at line 5 and a Vulture review at line 7. Source lines, raw diagnostics and local absolute paths are omitted from the report. Relative filenames remain visible. Review them before sharing.

## History, retest and repair

Repeat the same scan after a change. The source digest identifies the inspected files and bytes. It excludes other project inputs, including files outside the coverage inventory. The app retains the latest 100 records globally in SQLite under %LOCALAPPDATA%\Benchslip. An interrupted scan has no completed record. Historical reports from the old prototype stay separate.

```powershell
py -3 -I .\Benchslip.pyz history
py -3 -I .\Benchslip.pyz export RUN_ID --format brief
py -3 -I .\Benchslip.pyz export RUN_ID --format html | Out-File report.html -Encoding utf8
py -3 -I .\Benchslip.pyz export RUN_ID --format json
py -3 -I .\Benchslip.pyz export RUN_ID --format sarif
py -3 -I .\Benchslip.pyz export RUN_ID --format diff
```

Replace RUN_ID with a saved ID. Write exports outside the target. The diff compares failed findings from the previous run on the same folder, policy and profile. A change in line number changes a finding's identity. A missing finding can reflect reduced coverage. HTML is a standalone, escaped, script-free report. Reports cannot trigger repairs.

## Owner-reviewed release evidence

Use `review` only after checking the actual synthetic test environment, the exact target revision (including dependencies and build inputs outside the digest), the applicability of its coverage and the evidence for both reviews. The release review reads local evidence and never deploys the project. Tests from trusted external runners may supply UTF-8 JUnit with explicit testcases. Missing tests, skips, malformed data and inconsistent counts cannot pass. This supports a limited JUnit dialect.

Supply two local JSON receipts. Each must contain `category`, the original run's `snapshot`, nonempty `basis` explaining the real review, and `outcome` equal to pass, fail or incomplete. Exact categories are **Dependency and secrets review** and **Build and deployment rehearsal**. See evidence/*-receipt.json for deliberately incomplete examples. The checker saves evidence hashes and classifications. The owner is responsible for verifying receipt provenance. An attestation is labelled separately from scanner execution.

```powershell
py -3 -I .\Benchslip.pyz review RUN_ID PROJECT_FOLDER --junit results.xml --security-evidence security.json --deployment-evidence deployment.json --accept-reviewed-snapshot
```

This appends a derived record and leaves the original intact. Static failures, skips and pending dead-code candidates survive review. No waiver flow in this version.

## Build, upgrade and rollback

```powershell
py -3 build.py
py -3 -m unittest discover -s tests -v
Get-FileHash .\Benchslip.pyz -Algorithm SHA256
```

Compare the packaged hash with SHA256SUMS.txt. A local rebuild needs the same Python/compression environment for byte identity. Use the ZIP as a side-by-side installation. No patch against QualityGate or Network Copilot is required. To roll back, close Benchslip and launch your earlier tool from its original folder. To uninstall, close it and remove its extracted folder. If you deliberately want to erase its history too, remove only the Benchslip directory under LOCALAPPDATA. Optional scanner environments are managed separately.

The docs directory records decisions, risks, exact tests and remaining phases. The evidence directory holds synthetic examples and the checker's own review. The packaged web dashboard has a Chromium smoke test. Native Windows acceptance, live API capture, container execution and additional tool adapters are open in docs/DELIVERY.md.

### Patch 3 · Verify a correction

Open Engine settings to select an installed Node or scanner executable discovered on PATH. Run an audit to inventory candidate Python and Node test files. To execute reviewed local tests, select the runner and an installed Docker image ID containing its dependencies. Enable watching, correct the failing implementation, and look for the named test under **Now passing**. A remote GitHub scan accepts JUnit evidence for the displayed commit through **Attach test evidence**. The quick syntax results and individual test outcomes appear separately.

## Update in the same folder

Close the running launcher. Double-click **Update-Benchslip.cmd** for the latest GitHub main. To use an offline full Git bundle, drag it onto that updater. Git and Python 3.11+ are required. Updates use fast-forward merges. If tracked files have local edits, review them with git status. Audit history and settings remain in the per-user database.

For an older extracted copy, open PowerShell in the folder containing Start-Benchslip.cmd. Download update_benchslip.py from this release to your temporary directory, then run it there using Python while keeping the project as your current directory. It identifies the old release by its package hash. A checkout made from the original offline bundle can retain its old branch while switching to an equivalent published tree.

Quick, Standard and Release also check OpenAPI 3.0/3.1 JSON path structure and duplicate operation IDs in openapi.json or swagger.json. For npm lockfiles v2/v3 they compare the root dependency declarations to the sibling package.json. These offline checks cover metadata consistency. API requests and dependency installation are separate checks.

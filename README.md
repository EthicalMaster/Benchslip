# Benchslip 0.1.0

A portable local project checker for trusted Python and plain JavaScript source. Start it when you want a repeatable record of what worked, what failed and what still needs a test. No account, subscription, server, telemetry or automatic installer. The app uses the installed Python runtime. Its scanner binaries are optional, separately installed tools.

## First run on Windows

1. Extract the whole ZIP into a local folder such as Documents\Benchslip. Keep the checker outside the projects it scans. Use a local, stationary folder and a local temporary directory. Avoid network shares or cloud-synced targets.
2. Check `py -3 --version`. Use CPython 3.11 or later. The graphical launcher needs Tk. The CLI works without Tk. If you only have the `python` command, substitute it for `py -3`.
3. Double-click **Start-Benchslip.cmd** or use PowerShell in the extracted folder.

```powershell
py -3 -I .\Benchslip.pyz gui
```

Choose **Browse** beside Project folder, pick `fixtures\python`, select **Plan**, then **Run checks**. Quick should report eligible for Python syntax. Set Release and rerun to see the outstanding requirements. History shows the last eight saved runs. Cancel stops after an active parser returns. The CLI lists all retained runs. GUI startup and operation on Windows still require validation.

```powershell
py -3 -I .\Benchslip.pyz plan .\fixtures\python
py -3 -I .\Benchslip.pyz scan .\fixtures\python
py -3 -I .\Benchslip.pyz scan .\fixtures\plain-js --node (Get-Command node.exe).Source
.\Verify-Windows.ps1
```

The PowerShell script runs against bundled synthetic files and adds reports to your local history. If your machine blocks scripts, the individual commands can be run directly. No admin rights or execution-policy change is needed by the CLI.

## How to read a run

| Profile | Required evidence |
|---|---|
| Quick | Python compiler syntax check, Node syntax check on applicable plain JS and detected manifest checks. The Node path is explicit. |
| Standard | Quick plus Ruff, Bandit and Vulture on each Python file. Python tools operate on one file at a time. Vulture uses its 100%-confidence filter and leaves candidates for review. |
| Release | Standard plus a functional report, external dependency/secret review, build/deployment rehearsal and explicit owner acceptance. |

Any failed required check yields **blocked (exit 1)**. Missing, unsupported, cancelled, manual or errored coverage yields **incomplete (exit 2)** unless a failure already blocks the run. Only satisfied requirements yield **eligible (exit 0)** for the named profile. A quick pass covers the enumerated sources and checks. No project scripts execute. Planning recognizes certain React, Next.js, Vite, FastAPI and Docker markers. TypeScript, JSX and Docker sources encountered in scope produce incomplete coverage. A manifest alone cannot establish that a framework works.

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

Use `review` only after checking the actual synthetic test environment, the exact target revision (including dependencies and build inputs outside the digest), the applicability of its coverage and the evidence for both reviews. Benchslip never launches the target or submits a deployment. Tests from trusted external runners may supply UTF-8 JUnit with explicit testcases. Missing tests, skips, malformed data and inconsistent counts cannot pass. This supports a limited JUnit dialect.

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

The docs directory records decisions, risks, exact tests and remaining phases. The evidence directory holds synthetic examples and the checker's own review. Native Windows, the interactive GUI, hostile target execution, browser navigation, live API capture, container scanning and AI integrations have no release sign-off here.

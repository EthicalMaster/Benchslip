# Two-patch delivery

| Patch | Contents | Acceptance |
|---|---|---|
| 1 · Audit engine | Public GitHub snapshots, folder/change inventory, comparisons, content-bound evidence, repair brief, replay importer, optional local suite runner, advisory review | Source-change regressions, real public imports, passing/failing synthetic fixtures, evidence validation |
| 2 · Application | Local web dashboard, settings, cancellation, watch controls, result distributions, filtering, history, downloads, replay attachment, custom recovery views, troubleshooting, portable launcher and CI | Packaged Chromium workflow, mobile viewport, JSON export, custom 404 and unauthorized API access |

## What still requires evidence

The archived 0.1 plans describe a broader native release. This portable release candidate has no signed installer. GitHub Actions exercises Windows and Ubuntu portability, Docker correction and Chrome dashboard flows. Native signed installation and recording/replaying a real instrumented target service with Keploy require separate acceptance. This build imports existing Keploy evidence. Go, Java, Rust, full JSX/TypeScript, deployment rehearsals, managed vulnerability databases, accessibility and load tools need external evidence or additional adapters. A detected toolchain with missing coverage leaves the run incomplete. The application cannot certify every GitHub repository.

## Recovery

Stop the console to stop the dashboard and watcher. Keep the previous portable folder to roll back the program. Saved reports are under %LOCALAPPDATA%/Benchslip on Windows. Close the application before backing up the folder. A stale browser session requires reopening the launcher. Runs are retained locally up to the last 100. Preserve exports if you need longer retention. A new audit does not modify the audited project.

## Integration decisions

- Keploy covers API behavior that a parser cannot observe. Import a reviewed JUnit export and preserve the original run. Setup for live recording belongs to the target application.
- Ponytail addresses repair scope. Supply a targeted review prompt and keep any suggestion outside the pass/fail policy.
- Hash assets and project configuration as well as parseable code. Otherwise a stylesheet-only change can leave a browser result looking current.
- Track absent findings as no longer observed. A changed line, removed file or disabled check can remove a finding from the list without proving a repair.
- A temporary directory and a read-only container mount provide different execution environments. Only explicit local suites can enter the Docker runner. Public repository scans use static parsers.

## Verification record

The core passed 28 automated regression tests on Linux using Python 3.12. Chromium opened the packaged dashboard, ran a broken Python fixture, displayed its line-level syntax failure, exported JSON, attached replay evidence, read history, recovered from a missing folder, rejected unauthenticated history access and displayed the custom 404. The troubleshooter fit a 390px viewport. GitHub input measurements and exact revisions are in evidence/upstream-inputs.json.


## Hosted edition

The private website follows successful main-branch builds. Its browser integration test runs the actual WebAssembly engine against good and broken sources, downloads JSON, reloads the stored report and audits a selected folder. Public repository monitoring runs while open. A project can opt into unattended checks by committing the workflow offered in the dashboard. Browser syntax coverage includes JavaScript, TypeScript and JSX. Native whole-project type checks, service replay and deployment rehearsal still require the target's own toolchain and evidence.

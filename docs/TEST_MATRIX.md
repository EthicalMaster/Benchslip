Portable 0.2.0-rc1 delivery and current acceptance are recorded in [DELIVERY.md](DELIVERY.md). The ledger below records version 0.1.0.

# Verification matrix

Commands below run from the extracted project. The Linux validation used Python 3.12.14, Node 24.22.3, Ruff 0.17.6, Bandit 1.9.4 and Vulture 2.16. Scanner downloads were explicitly approved into a disposable build environment. First PyPI attempt timed out, the retry installed all three. No third-party binaries are redistributed.

| Check | Observed result | Evidence |
|---|---|---|
| Original v0.1 baseline | 4 passed | baseline01.txt |
| Clean v0.2 patch application and original suite | 12 passed | baseline02.txt |
| Standalone regression suite | 21 passed, including real Node, timeout, missing engine, Unicode/spaces, malformed manifests, selected links, cancellation, output overflow, report and JUnit contracts | tests.txt |
| Python Standard, known good | 4 check records passed, exit 0 | python-standard.json |
| Python Standard, known bad | B101 line 5, F401 line 1, Vulture candidate line 7; blocked, exit 1 | negative-standard.json |
| Plain JS Quick | Manifest and two syntax checks passed, exit 0 | javascript.json |
| Node functional test | One actual test passed | node-junit.xml |
| Release evidence review | JUnit passed. Two external reviews outstanding. Incomplete, exit 2. | js-release.json, reviewed-js.json |
| Application source through own Standard scanner | Five Bandit findings. Blocked, exit 1. | self-review.json |
| Report exports | Real negative exported to HTML, SARIF, repair brief | example-report.html, example.sarif, example-brief.txt |
| Windows/desktop/browser | Unverified. No clean Windows host, Tk display or successful browser session. | Verify-Windows.ps1; follow-up below |

## Reproduce in Bash

Baseline commands run inside each reference-source folder were `python3 -m unittest -v`, with `git apply --check ../../inputs/qualitygate-v0.2-network-copilot.patch` and `git apply ../../inputs/qualitygate-v0.2-network-copilot.patch` between the two baselines. Those reference sources are separate from Benchslip.

```bash
python3 build.py
python3 -m unittest discover -s tests -v
# P points to the absolute bin directory of the approved scanners' virtual environment
python3 -I Benchslip.pyz scan fixtures/python --profile standard --ruff "$P/ruff" --bandit "$P/bandit" --vulture "$P/vulture"
python3 -I Benchslip.pyz scan fixtures/python-negative --profile standard --ruff "$P/ruff" --bandit "$P/bandit" --vulture "$P/vulture"
python3 -I Benchslip.pyz scan app --profile standard --ruff "$P/ruff" --bandit "$P/bandit" --vulture "$P/vulture"
python3 -I Benchslip.pyz scan fixtures/plain-js --node "$(command -v node)"
node --test --test-reporter=junit fixtures/plain-js/sum.test.mjs
python3 -I Benchslip.pyz scan fixtures/plain-js --node "$(command -v node)" --profile release
```

Use the original release run ID with the README review command and the files in evidence. The recorded receipt snapshot is specific to the bundled fixture. Review text is a human assertion. Absolute paths inside Node's native XML came from synthetic fixture execution. Benchslip itself retains only evidence hashes and counts.

## Windows acceptance pending

Extract into a local folder containing spaces. Run the smoke script and confirm 0/1/2 cases (the all-scanner negative control is separate). Open the native launcher, browse via keyboard, preview a plan, run, cancel during a large scan, retest, open history and close. Check Task Manager for child cleanup, check project files for changes, and reopen history after restarting. Test a local junction, locked history, per-user permissions, offline startup, high DPI, screen reader navigation and uninstall/rollback. Record actual OS, Python, Tk and engine versions before a desktop release.

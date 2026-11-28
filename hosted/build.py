"""Assemble the hosted desk with the same client and engine as the desktop release."""
from pathlib import Path
from shutil import copyfile
import sys

root = Path(__file__).resolve().parents[1]
dest = Path(sys.argv[1])
dest.mkdir(parents=True, exist_ok=True)
for name in ("adapter.py", "runner.js", "bridge.js", "team.js"):
    copyfile(root / "hosted" / name, dest / name)
for name in ("app.js", "style.css", "workbench.css", "barlow.woff", "barlow-semibold.woff", "Barlow-LICENSE.txt"):
    copyfile(root / "app/web" / name, dest / name)
copyfile(root / "Benchslip.pyz", dest / "Benchslip.pyz")
page = (root / "app/web/index.html").read_text()
page = page.replace('href="/style.css"', 'href="./style.css"').replace('src="/app.js"', 'src="./bridge.js"></script><script defer src="./app.js"')
page = page.replace('src="./bridge.js"', 'src="./team.js"></script><script defer src="./bridge.js"')
page = page.replace('href="/workbench.css"', 'href="./workbench.css"')
page = page.replace('Project folder or GitHub URL','<span id="sourceLabel">Public GitHub repository</span>').replace('C:\\Projects\\my-app or ','')
page = page.replace('<details><summary>Engine settings','<details hidden><summary>Engine settings')
page = page.replace('<div id="activity"', '<p id="release"></p><div id="activity"')
page = page.replace('<details open><summary>GitHub request failed', '<p>Browser audits support public GitHub repositories. History stays in this browser. Use the desktop runner for private folders, native scanners and Docker test suites.</p><details open><summary>GitHub request failed')
page = page.replace('<form id="setup">', '<div class="actions"><button type="button" id="chooseFolder">Choose local folder</button><input type="file" id="folderFiles" webkitdirectory multiple hidden><button type="button" id="useRepo" hidden>Use GitHub instead</button></div><form id="setup">')
page = page.replace("Use the desktop runner for private folders, native scanners and Docker test suites.", "Choose a local folder for a private browser audit. Native scanners and Docker suites use the desktop runner.")
page=page.replace('<div id="activity"', '<details><summary>Check this repository when the dashboard is closed</summary><p>Save the workflow in your project as .github/workflows/benchslip.yml and commit it. GitHub will audit each push and pull request and save a report with the run.</p><button type="button" id="workflow">Download GitHub workflow</button></details><div id="activity"')
start=page.index('<details><summary>Engine missing')
end=page.index('</section>',start)
page=page[:start]+page[end:]
(dest / "index.html").write_text(page)

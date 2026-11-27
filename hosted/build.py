"""Assemble the hosted desk with the same client and engine as the desktop release."""
from pathlib import Path
from shutil import copyfile
import sys

root = Path(__file__).resolve().parents[1]
dest = Path(sys.argv[1])
dest.mkdir(parents=True, exist_ok=True)
for name in ("adapter.py", "runner.js", "bridge.js"):
    copyfile(root / "hosted" / name, dest / name)
for name in ("app.js", "style.css"):
    copyfile(root / "app/web" / name, dest / name)
copyfile(root / "Benchslip.pyz", dest / "Benchslip.pyz")
page = (root / "app/web/index.html").read_text()
page = page.replace('href="/style.css"', 'href="./style.css"').replace('src="/app.js"', 'src="./bridge.js"></script><script defer src="./app.js"')
page = page.replace('Project folder or GitHub URL','Public GitHub repository').replace('C:\\Projects\\my-app or ','')
page = page.replace('<details><summary>Engine settings','<details hidden><summary>Engine settings')
page = page.replace('<div id="activity"', '<p id="release"></p><div id="activity"')
page = page.replace('<details open><summary>GitHub request failed', '<p>Browser audits support public GitHub repositories. History stays in this browser. Use the desktop runner for private folders, native scanners and Docker test suites.</p><details open><summary>GitHub request failed')
start=page.index('<details><summary>Engine missing')
end=page.index('</section>',start)
page=page[:start]+page[end:]
(dest / "index.html").write_text(page)

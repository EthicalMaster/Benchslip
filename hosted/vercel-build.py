"""Build a self-contained, revision-addressed public dashboard."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
sha = os.environ.get("VERCEL_GIT_COMMIT_SHA") or subprocess.check_output(
    ["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
if not re.fullmatch("[a-f0-9]{40}", sha):
    raise ValueError("Missing deployment revision")
public = root / "public"
subprocess.run([sys.executable, root / "hosted/build.py", public / "v" / sha], check=True)
(public / "version.json").write_text(json.dumps({"sha": sha}))
target = "/v/" + sha + "/"
(public / "index.html").write_text(
    f'<!doctype html><meta charset="utf-8"><title>Benchslip</title>'
    f'<meta http-equiv="refresh" content="0;url={target}"><a href="{target}">Open Benchslip</a>')

page=public / "v" / sha / "index.html"
shutil.copyfile(root / "hosted/github-connection.js",page.parent / "github-connection.js")
html=page.read_text().replace('src="./bridge.js"', 'src="./github-connection.js"></script><script defer src="./bridge.js"')
html=html.replace('<div class="actions"><button type="button" id="chooseFolder">','<details id="github-connection" open><summary>GitHub connection settings</summary></details><div class="actions"><button type="button" id="chooseFolder">')
page.write_text(html)

# Use native function URLs on Vercel. Directory slash redirects can shadow rewrites.
bridge=page.parent / "bridge.js"
js=bridge.read_text().replace('request("/version")','request("/version.json")')
js=js.replace('"/source/"+repo+"/head"', '"/api/source?"+new URLSearchParams({owner:repo.split("/")[0],repo:repo.split("/")[1],ref:"head"})')
js=js.replace('"/source/"+repo+"/"+sha', '"/api/source?"+new URLSearchParams({owner:repo.split("/")[0],repo:repo.split("/")[1],ref:sha})')
bridge.write_text(js)

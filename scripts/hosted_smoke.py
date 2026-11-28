"""Exercise the browser edition, including the real WASM engine, on a pinned fixture."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHA = "a" * 40
BASE = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/"
PACKAGES = {name: BASE + name for name in (
    "pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip",
    "sqlite3-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl")}
PACKAGES.update({"typescript.js": "https://cdn.jsdelivr.net/npm/typescript@5.9.3/lib/typescript.js",
                 "acorn.js": "https://cdn.jsdelivr.net/npm/acorn@8.15.0/dist/acorn.js"})


def main():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        version = base / "v" / SHA
        subprocess.run([sys.executable, ROOT / "hosted/build.py", version], check=True)
        vendor = base / "vendor"
        vendor.mkdir()

        def prepare(item):
            name, url = item
            cache = os.environ.get("BENCHSLIP_BROWSER_ASSETS")
            if cache:
                shutil.copy(Path(cache) / name, vendor / name)
            else:
                with urlopen(url, timeout=60) as response:
                    (vendor / name).write_bytes(response.read())

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(prepare, PACKAGES.items()))
        source = base / "source/example/project"
        source.mkdir(parents=True)
        (source / "head").write_text(json.dumps({"sha": SHA}))
        with ZipFile(source / SHA, "w") as archive:
            for name, content in {"test.py":"pass", "valid.js":"const x=1", "view.tsx":"export const V=()=> <b/>", "broken.ts":"const ="}.items():
                archive.writestr("project/" + name, content)
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=base))
        origin = f"http://127.0.0.1:{server.server_port}"
        runner = version / "runner.js"
        text = runner.read_text().replace(BASE, origin + "/vendor/")
        for name in ("typescript.js", "acorn.js"):
            text = text.replace(PACKAGES[name], origin + "/vendor/" + name)
        runner.write_text(text)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as play:
                browser = play.chromium.launch(executable_path=os.environ["TEST_CHROME"], args=["--no-sandbox"])
                page = browser.new_page()
                page.goto(f"{origin}/v/{SHA}/")
                page.locator("#source").fill("https://github.com/example/project")
                page.get_by_role("button", name="Run audit").click()
                page.get_by_role("heading", name="quick audit · blocked").wait_for(timeout=90000)
                expect(page.get_by_role("heading", name="Correction required")).to_be_visible()
                page.get_by_role("button", name="Agents", exact=True).click()
                expect(page.get_by_role("heading", name="Agent review available")).to_be_visible()
                page.get_by_role("button", name="Checks", exact=True).click()
                assert "broken.ts" in page.locator("#report").inner_text()
                page.get_by_text("Export", exact=True).click()
                with page.expect_download() as download:
                    page.get_by_role("button", name="Save JSON").click()
                report = json.loads(download.value.path().read_text())
                for path in ["valid.js", "view.tsx", "test.py"]:
                    assert any(r["path"] == path and r["status"] == "pass" for r in report["checks"]), report
                page.reload()
                page.get_by_role("heading", name="quick audit · blocked").wait_for()
                folder = base / "private-project"
                folder.mkdir()
                (folder / "sample.py").write_text("pass")
                page.locator("#folderFiles").set_input_files(str(folder))
                page.get_by_role("button", name="Run audit").click()
                page.get_by_role("heading", name="quick audit · passed").wait_for(timeout=90000)
                page.get_by_role("button", name="History", exact=True).click()
                expect(page.locator("#runs button")).to_have_count(2)
                # OPFS supplies real serializable browser directory handles without an OS picker.
                def choose(parent):
                    page.evaluate("""async parent => {
                      const root=await navigator.storage.getDirectory();
                      const outer=await root.getDirectoryHandle(parent,{create:true});
                      const dir=await outer.getDirectoryHandle('shared-name',{create:true});
                      const file=await dir.getFileHandle('same.py',{create:true});
                      const out=await file.createWritable();await out.write('pass');await out.close();
                      window.showDirectoryPicker=async()=>dir;
                    }""",parent)
                    page.get_by_role("button", name="Choose local folder").evaluate("(button)=>button.onclick()")
                    expect(page.locator("#source")).to_have_value("shared-name")

                page.get_by_role("button", name="Audit desk", exact=True).click()
                async_id = """async () => {
                  await window.benchslipHosted('run',{source:'',profile:'quick'});
                  for(let i=0;i<600;i++){
                    const s=await window.benchslipHosted('state');
                    if(s.state==='error')throw Error(s.stage);
                    if(s.state==='done')return (await window.benchslipHosted('report/'+s.id)).report;
                    await new Promise(resolve=>setTimeout(resolve,100));
                  }
                  throw Error('Audit timed out');
                }"""
                choose("first")
                first=page.evaluate(async_id)
                page.reload()
                page.get_by_role("heading", name="quick audit · passed").wait_for()
                choose("first")
                second=page.evaluate(async_id)
                assert second["previous"] == first["id"]
                choose("different")
                other=page.evaluate(async_id)
                assert other["project"] != first["project"] and other["previous"] is None
                page.locator(".agent-shortcut").click()
                page.get_by_role("button", name="Run audit").click()
                editor = page.get_by_role("heading", name="Editor", exact=True)
                editor.wait_for(timeout=90000)
                expect(page.get_by_role("button", name="Agents", exact=True)).to_have_attribute("aria-pressed", "true")
                page.evaluate("""() => {
                    window.LanguageModel = {availability: async () => 'available', create: async () => ({
                      clone: async () => ({prompt: async data => JSON.parse(data).agent, destroy() {}}),
                      prompt: async data => JSON.parse(data).handoffs.map(x => x.report).join(' + '),
                      destroy() {}
                    })};
                }""")
                page.get_by_role("button", name="Generate AI correction prompt").click()
                expect(page.get_by_text("Trace + Relay + Guard + Launch", exact=True)).to_be_visible()
                browser.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()

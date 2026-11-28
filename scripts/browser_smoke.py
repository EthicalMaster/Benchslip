import os, re, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

with tempfile.TemporaryDirectory() as temp:
    fixture = Path(temp, "project")
    fixture.mkdir()
    (fixture / "example.py").write_text("if:")
    env = dict(os.environ, LOCALAPPDATA=temp, BROWSER="true")
    proc = subprocess.Popen(
        [sys.executable, "-I", "Benchslip.pyz", "dashboard"],
        stdout=subprocess.PIPE,
        text=True,
        env=env,
    )
    try:
        url = proc.stdout.readline().strip().split()[-1]
        with sync_playwright() as play:
            b = play.chromium.launch(
                executable_path=os.environ["TEST_CHROME"], args=["--no-sandbox"]
            )
            page = b.new_page()
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(url)
            page.get_by_role("button", name="Adjust glass").click()
            page.get_by_role("button", name="Solid", exact=True).click()
            page.keyboard.press("Escape")
            page.get_by_role("button", name="Use dark theme").click()
            page.reload()
            page.get_by_role("button", name="Use light theme").wait_for()
            assert page.evaluate("document.documentElement.style.getPropertyValue('--opacity')") == "0.86"
            response = page.request.get(url.split("/#")[0] + "/api/history")
            assert response.status == 403

            page.locator("#source").fill(str(fixture))
            page.get_by_role("button", name="Run audit").click()
            page.get_by_role("heading", name="quick audit · blocked").wait_for()
            assert page.get_by_role(
                "cell", name=re.compile("Syntax error")
            ).is_visible()
            page.get_by_text("Read correction prompt").click()
            assert "minimal diff" in page.locator("#report").inner_text()
            page.get_by_text("Export",exact=True).click()
            with page.expect_download() as item:
                page.get_by_role("button", name="Save JSON", exact=True).click()
            page.get_by_role("button",name="Tests",exact=True).click()
            page.get_by_text("Attach test evidence (JUnit or Keploy)").click()
            xml = Path(temp, "replay.xml")
            xml.write_text('<testsuite tests="1"><testcase/></testsuite>')
            page.get_by_label("Keploy JUnit XML").set_input_files(str(xml))
            page.get_by_text(
                "I verified the replay covers this source snapshot."
            ).click()
            page.get_by_role("button", name="Import replay").click()
            page.get_by_text("Keploy replay · imported · 1").click()
            page.get_by_role("cell", name="Keploy replay · imported").wait_for()
            page.get_by_role("button", name="History", exact=True).click()
            page.locator("#runs button").first.click()
            page.get_by_role("heading", name="quick audit · blocked").wait_for()
            (fixture/"example.py").write_text("pass")
            (fixture/"app.js").write_text("const count = 11;")
            page.get_by_role("button",name="Run audit").click()
            page.get_by_role("button",name="1 skipped").click()
            page.get_by_role("button",name="Configure Node").click()
            assert page.locator("#node").evaluate("(el)=>el===document.activeElement")
            page.get_by_role("button",name="Use this Node",exact=True).click()
            page.get_by_role("button",name="Run audit").click()
            page.get_by_role("heading",name="quick audit · passed").wait_for()
            page.get_by_role("button",name="0 tests executed locally").click()
            assert page.get_by_text("No local test cases executed in this audit.").is_visible()
            page.get_by_role("button",name="Changes",exact=True).click()
            page.set_viewport_size({"width":390,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.locator("#source").fill("/nonexistent-benchslip-fixture")
            page.get_by_role("button", name="Run audit").click()
            page.get_by_role("button", name="Open troubleshooter").click()
            page.get_by_role("heading", name="Troubleshooter").wait_for()
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.goto(url.split("/#")[0] + "/missing").status == 404
            assert not errors, errors
            b.close()
            print(
                "PASS packaged dashboard: audit, result table, prompt, download, history, error recovery, mobile layout, HTTP 404."
            )
    finally:
        proc.terminate()
        proc.wait()

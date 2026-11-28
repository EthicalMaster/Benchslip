"""Per-launch local dashboard. No remote listener or filesystem-serving routes."""

import hmac
import json
import re
import secrets
import shutil
import sqlite3
import subprocess
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zipfile import ZipFile

from engine import CoverageError
from integrations import attach_keploy, simplicity_prompt
from records import brief, differences, html_report, records, sarif, save, settings
from tracking import refresh


def asset(name):
    here = Path(__file__).parent
    if here.is_file():
        with ZipFile(here) as archive:
            return archive.read("web/" + name)
    return (here / "web" / name).read_bytes()


class Dashboard(ThreadingHTTPServer):
    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.secret = secrets.token_urlsafe(32)
        self.origin = f"http://127.0.0.1:{self.server_port}"
        self.lock = threading.Lock()
        self.stop_run = threading.Event()
        self.job = {"state": "idle"}

    def update(self, **fields):
        with self.lock:
            self.job.update(fields)

    def start(self, data):
        source = data.get("source")
        profile = data.get("profile", "quick")
        if (
            not isinstance(source, str)
            or not source.strip()
            or len(source) > 4096
            or profile not in ("quick", "standard", "release")
        ):
            raise ValueError(
                "Enter a folder or a GitHub repository and choose a profile."
            )
        with self.lock:
            if self.job["state"] == "running":
                return False
            self.job = {"state": "running", "stage": "Preparing audit"}
            self.stop_run.clear()

        def worker():
            try:
                settings(
                    {
                        k: data[k]
                        for k in (
                            "source",
                            "profile",
                            "node",
                            "ruff",
                            "bandit",
                            "vulture",
                            "suiteImage",
                            "suiteKind",
                        )
                        if isinstance(data.get(k), str)
                        and (
                            k != "source"
                            or "://" not in data[k]
                            or re.fullmatch(
                                r"https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+/?",
                                data[k],
                            )
                        )
                    }
                )
                engines = {
                    k: data[k]
                    for k in ("node", "ruff", "bandit", "vulture")
                    if data.get(k)
                }
                report = refresh(
                    source,
                    profile,
                    changed_only=data.get("changedOnly") is True,
                    suite_image=data.get("suiteImage") or None,
                    suite_kind=data.get("suiteKind", "python"),
                    notify=lambda s: self.update(stage=s),
                    cancelled=self.stop_run.is_set,
                    **engines,
                )
                self.update(
                    state="done",
                    id=report["id"] if report else None,
                    stage="Report saved" if report else "Source is current",
                )
            except (CoverageError, ValueError, OSError, sqlite3.Error) as exc:
                self.update(
                    state="error",
                    stage=str(exc)
                    if isinstance(exc, CoverageError)
                    else "Check the source, file permissions and available disk space.",
                )
            except (RuntimeError, TypeError, KeyError, subprocess.SubprocessError):
                self.update(
                    state="error",
                    stage="Audit interrupted. Check the runner and try again.",
                )

        threading.Thread(target=worker, daemon=True).start()
        return True


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, body, mime="application/json"):
        if mime == "application/json":
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def allowed(self, private=True):
        if self.headers.get("Host") != self.server.origin[7:]:
            self.reply(403, {"error": "Use the local Benchslip address."})
            return False
        if private and (
            not hmac.compare_digest(
                self.headers.get("X-Benchslip", "").encode(),
                self.server.secret.encode(),
            )
            or self.headers.get("Origin", self.server.origin) != self.server.origin
        ):
            self.reply(
                403, {"error": "Session expired. Reopen Benchslip from its launcher."}
            )
            return False
        return True

    def do_GET(self):
        if not self.allowed(private=self.path.startswith("/api/")):
            return
        pages = {
            "/": ("index.html", "text/html"),
            "/barlow.woff": ("barlow.woff", "font/woff"),
            "/barlow-semibold.woff": ("barlow-semibold.woff", "font/woff"),
            "/workbench.css": ("workbench.css", "text/css"),
            "/style.css": ("style.css", "text/css"),
            "/app.js": ("app.js", "text/javascript"),
        }
        if self.path in pages:
            name, mime = pages[self.path]
            self.reply(200, asset(name), mime)
            return
        try:
            if self.path == "/api/state":
                with self.server.lock:
                    job = self.server.job.copy()
                self.reply(200, job)
            elif self.path == "/api/engines":
                self.reply(
                    200,
                    {
                        name: shutil.which(name)
                        for name in ("node", "ruff", "bandit", "vulture")
                    },
                )
            elif self.path == "/api/settings":
                self.reply(200, settings())
            elif self.path == "/api/history":
                self.reply(
                    200,
                    [
                        {
                            k: r.get(k)
                            for k in ("id", "profile", "started", "project", "project_name", "decision")
                        }
                        for r in records()
                    ],
                )
            elif self.path.startswith("/api/report/"):
                history = records()
                r = next(
                    (v for v in history if v["id"] == self.path.split("/")[-1]), None
                )
                if not r:
                    self.reply(
                        404, {"error": "This run is no longer in local history."}
                    )
                    return
                previous = next(
                    (v for v in history if v["id"] == r.get("previous")), None
                )
                self.reply(
                    200,
                    {
                        "report": r,
                        "brief": brief(r),
                        "simplicity": simplicity_prompt(r),
                        "html": html_report(r),
                        "sarif": sarif(r),
                        "diff": differences(r, previous) if previous else None,
                    },
                )
            elif self.path.startswith("/api/"):
                self.reply(404, {"error": "Unknown dashboard operation."})
            else:
                self.reply(404, asset("error.html"), "text/html")
        except (OSError, sqlite3.Error, ValueError):
            self.reply(
                500,
                {
                    "error": "History is unavailable. Check disk space and local folder permissions."
                },
            )

    def do_POST(self):
        if not self.allowed():
            return
        try:
            size = int(self.headers.get("Content-Length", "-1"))
            if (
                not 0 <= size <= (3 * 1024**2 if self.path == "/api/replay" else 16384)
                or self.headers.get_content_type() != "application/json"
            ):
                self.reply(400, {"error": "Send a small JSON request."})
                return
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise TypeError()
            if self.path == "/api/replay":
                original = next(
                    (r for r in records() if r["id"] == data.get("id")), None
                )
                if (
                    original is None
                    or data.get("confirmed") is not True
                    or not isinstance(data.get("xml"), str)
                ):
                    raise ValueError()
                updated = attach_keploy(
                    original,
                    data["xml"].encode(),
                    data.get("snapshot"),
                    generic=data.get("kind") == "junit",
                )
                save(updated, None)
                self.reply(201, {"id": updated["id"]})
                return
            if self.path == "/api/run":
                if not self.server.start(data):
                    self.reply(409, {"error": "An audit is already running."})
                    return
            elif self.path == "/api/cancel":
                self.server.stop_run.set()
            else:
                self.reply(404, {"error": "Unknown operation."})
                return
            self.reply(202, {"accepted": True})
        except CoverageError as exc:
            self.reply(422, {"error": str(exc)})
        except (OSError, sqlite3.Error):
            self.reply(
                500,
                {
                    "error": "Could not save the evidence. Check local storage and retry."
                },
            )
        except (TypeError, ValueError):
            self.reply(400, {"error": "Check your source and profile, then try again."})


def launch():
    with Dashboard() as server:
        url = server.origin + "/#" + server.secret
        print("Open this private local dashboard:", url, flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            server.stop_run.set()

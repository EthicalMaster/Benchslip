import queue
import sqlite3
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from engine import CoverageError, run
from planning import plan
from records import brief, records, save


def launch():
    win = tk.Tk()
    win.title("Benchslip")
    win.geometry("850x540")
    panel = ttk.Frame(win, padding=16)
    panel.pack(fill="both", expand=True)
    panel.columnconfigure(1, weight=1)
    panel.rowconfigure(8, weight=1)
    root, node, ruff, bandit, vulture = (tk.StringVar() for _ in range(5))
    profile = tk.StringVar(value="quick")
    active = False
    events = queue.Queue()
    cancel = threading.Event()
    controls = []
    for i, (name, variable) in enumerate(
        (
            ("Project folder", root),
            ("Node executable", node),
            ("Ruff executable", ruff),
            ("Bandit executable", bandit),
            ("Vulture executable", vulture),
        )
    ):
        ttk.Label(panel, text=name).grid(row=i, column=0, sticky="w", pady=3)
        entry = ttk.Entry(panel, textvariable=variable)
        entry.grid(row=i, column=1, sticky="ew", padx=8)

        def choose(v=variable, folder=i == 0):
            value = (
                filedialog.askdirectory() if folder else filedialog.askopenfilename()
            )
            if value:
                v.set(value)

        button = ttk.Button(panel, text="Browse", command=choose)
        button.grid(row=i, column=2)
        controls.extend((entry, button))
    ttk.Label(panel, text="Profile").grid(row=5, column=0, sticky="w")
    picker = ttk.Combobox(
        panel,
        textvariable=profile,
        values=("quick", "standard", "release"),
        state="readonly",
    )
    picker.grid(row=5, column=1, sticky="w", padx=8)
    status = tk.StringVar(value="Select a trusted project. Engine paths are optional.")
    ttk.Label(panel, textvariable=status, wraplength=700).grid(
        row=7, column=0, columnspan=3, sticky="w", pady=8
    )
    log = tk.Text(panel, wrap="word", height=12, state="disabled")
    log.grid(row=8, column=0, columnspan=3, sticky="nsew")

    def display(value, clear=False):
        log.configure(state="normal")
        if clear:
            log.delete("1.0", "end")
        log.insert("end", value + "\n")
        log.see("end")
        log.configure(state="disabled")

    def history():
        try:
            display(
                "\n\n".join(brief(r) for r in records()[:8]) or "No saved runs.", True
            )
        except (OSError, ValueError, sqlite3.Error, CoverageError):
            status.set("Unable to read history.")

    def preview():
        try:
            info = plan(root.get()) if root.get().strip() else None
            if info:
                display(
                    "Detected: "
                    + (", ".join(info["stacks"]) or "unknown")
                    + "\n"
                    + info[profile.get()]
                    + "\n"
                    + info["permissions"]
                    + "\n"
                    + "\n".join(info["warnings"]),
                    True,
                )
        except (OSError, ValueError, sqlite3.Error, CoverageError):
            status.set("Unable to inventory project.")

    def execute():
        nonlocal active
        if active or not root.get().strip():
            return
        args = (root.get(), profile.get(), node.get() or None, ruff.get() or None)
        extra = {"bandit": bandit.get() or None, "vulture": vulture.get() or None}
        if not messagebox.askokcancel(
            "Run verification",
            "Read this trusted folder and use the selected installed engines? Results stay in local history.",
        ):
            return
        active = True
        cancel.clear()
        for w in controls + [picker]:
            w.configure(state="disabled")
        stop.configure(state="normal")
        status.set("Running " + args[1] + " checks")
        display("Run started", True)

        def worker():
            try:
                report = run(
                    *args,
                    notify=lambda s: events.put(("row", s)),
                    cancelled=cancel.is_set,
                    **extra,
                )
                save(report, args[0])
                events.put(("done", brief(report)))
            except (OSError, ValueError, sqlite3.Error, CoverageError):
                events.put(("done", "Incomplete — unable to finish or save this run."))

        threading.Thread(target=worker, daemon=True).start()

    bar = ttk.Frame(panel)
    bar.grid(row=6, column=0, columnspan=3, sticky="w", pady=8)
    for label, callback in (
        ("Plan", preview),
        ("Run checks", execute),
        ("History", history),
    ):
        b = ttk.Button(bar, text=label, command=callback)
        b.pack(side="left", padx=2)
        controls.append(b)
    stop = ttk.Button(bar, text="Cancel", command=cancel.set, state="disabled")
    stop.pack(side="left")

    def poll():
        nonlocal active
        for _ in range(200):
            try:
                kind, value = events.get_nowait()
            except queue.Empty:
                break
            display(value)
            if kind == "done":
                active = False
                status.set(value.splitlines()[0])
                for w in controls:
                    w.configure(state="normal")
                picker.configure(state="readonly")
                stop.configure(state="disabled")
        win.after(80, poll)

    def close():
        if active:
            cancel.set()
            status.set(
                "Stopping after current parser exits. Close again when finished."
            )
        else:
            win.destroy()

    win.protocol("WM_DELETE_WINDOW", close)
    poll()
    win.mainloop()

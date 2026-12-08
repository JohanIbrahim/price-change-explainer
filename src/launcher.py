"""STEP 6: launcher.py - what the Start menu shortcut runs (SUBMISSION.md 3.2 and 3.3).

1. No saved settings yet -> the first-run window: key (masked) + Test key, the two folders or Use sample data.
2. Starts the page on 127.0.0.1 (a free port if 8501 is busy) and opens the browser.
3. The small "running" window stays open; closing it stops the page.
There is no setup web endpoint at all: the window writes settings.json directly, on this computer only.
"""
import os
import socket
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import settings

KEY_HELP = "https://platform.openai.com/api-keys"
READABLE = {".csv", ".txt", ".xlsx", ".xlsm"}


def describe_folder(folder: str) -> tuple[bool, str]:
    """Plain words about what a chosen folder holds. Empty or missing folders are refused."""
    path = Path(folder)
    if not folder or not path.is_dir():
        return False, "Folder not found."
    files = [f for f in path.rglob("*") if f.is_file() and f.suffix.lower() in READABLE]
    if not files:
        return False, "No CSV or Excel files in this folder. Is it the right one?"
    kinds = {}
    for f in files:
        kinds[f.suffix.lower()] = kinds.get(f.suffix.lower(), 0) + 1
    return True, "Found " + ", ".join(f"{n} {ext} file(s)" for ext, n in sorted(kinds.items())) + "."


def free_port(preferred: int = 8501) -> int:
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ---- the first-run window
class FirstRun(tk.Tk):
    def __init__(self, current: dict):
        super().__init__()
        self.title("Price Change Explainer - first start")
        self.resizable(False, False)
        self.saved = False
        self.key_ok = False
        self.v = {name: tk.StringVar(value=current.get(name, "")) for name in settings.NAMES}
        self.v["LLM_API_KEY"].set("")  # never show a saved key again
        self.v["LLM_API_KEY"].trace_add("write", lambda *_: self._key_changed())
        pad = {"padx": 10, "pady": 4, "sticky": "w"}

        ttk.Label(self, text="AI service key (your own; the service charges your account)").grid(row=0, column=0, **pad)
        ttk.Entry(self, textvariable=self.v["LLM_API_KEY"], show="•", width=52).grid(row=1, column=0, **pad)
        link = ttk.Label(self, text="Where do I get a key?", foreground="#0b5cad", cursor="hand2")
        link.grid(row=1, column=1, **pad)
        link.bind("<Button-1>", lambda _: webbrowser.open(KEY_HELP))
        ttk.Button(self, text="Test key", command=self.test_key).grid(row=2, column=0, **pad)
        self.key_msg = ttk.Label(self, text="Press Test key before you start.")
        self.key_msg.grid(row=3, column=0, columnspan=2, **pad)

        advanced = ttk.LabelFrame(self, text="Advanced")
        advanced.grid(row=4, column=0, columnspan=2, padx=10, pady=6, sticky="we")
        for row, (label, name) in enumerate((("Model", "LLM_MODEL"), ("Service address", "LLM_BASE_URL"))):
            ttk.Label(advanced, text=label).grid(row=row, column=0, padx=6, pady=2, sticky="w")
            ttk.Entry(advanced, textvariable=self.v[name], width=44).grid(row=row, column=1, padx=6, pady=2)

        self.folder_msgs = {}
        for row, (label, name) in enumerate((("Folder with the SAP export files", "EXPORTS_DIR"),
                                             ("Folder with the company's Excel files", "COMPANY_DIR")), start=5):
            box = ttk.LabelFrame(self, text=label)
            box.grid(row=row, column=0, columnspan=2, padx=10, pady=6, sticky="we")
            ttk.Entry(box, textvariable=self.v[name], width=52).grid(row=0, column=0, padx=6, pady=2)
            ttk.Button(box, text="Choose…", command=lambda n=name: self.pick(n)).grid(row=0, column=1, padx=6)
            self.folder_msgs[name] = ttk.Label(box, text="")
            self.folder_msgs[name].grid(row=1, column=0, columnspan=2, padx=6, sticky="w")

        buttons = ttk.Frame(self)
        buttons.grid(row=8, column=0, columnspan=2, pady=10)
        ttk.Button(buttons, text="Use sample data", command=self.use_sample).grid(row=0, column=0, padx=6)
        self.start_btn = ttk.Button(buttons, text="Save and start", command=self.save, state="disabled")
        self.start_btn.grid(row=0, column=1, padx=6)

    def _key_changed(self):
        self.key_ok = False
        self.start_btn.state(["disabled"])

    def test_key(self):
        values = {name: var.get().strip() for name, var in self.v.items()}
        if not values["LLM_API_KEY"]:
            self.key_msg.config(text="Paste your key first.")
            return
        self.key_msg.config(text="Testing…")
        self.update_idletasks()
        from explain import test_key  # imported late so the window opens fast
        ok, message = test_key(values)
        self.key_ok = ok
        self.key_msg.config(text=message)
        self.start_btn.state(["!disabled"] if ok else ["disabled"])

    def pick(self, name: str):
        folder = filedialog.askdirectory(title="Choose the folder")
        if folder:
            self.v[name].set(folder)
            self.v["USE_SAMPLE_DATA"].set("0")
            self.folder_msgs[name].config(text=describe_folder(folder)[1])

    def use_sample(self):
        self.v["USE_SAMPLE_DATA"].set("1")
        for msg in self.folder_msgs.values():
            msg.config(text="The built-in sample (3 products) will be used.")

    def save(self):
        values = {name: var.get().strip() for name, var in self.v.items()}
        if not self.key_ok:
            messagebox.showwarning("Key", "Press Test key first.")
            return
        if values["USE_SAMPLE_DATA"] != "1":
            for name in ("EXPORTS_DIR", "COMPANY_DIR"):
                ok, message = describe_folder(values[name])
                if not ok:
                    messagebox.showwarning("Folder not accepted", message)
                    return
        settings.save(values)
        self.saved = True
        self.destroy()


# ---- start the page and keep a small window while it runs
def serve(port: int) -> None:
    """Runs inside the child process: the Streamlit page bound to this computer only."""
    from streamlit.web import cli as stcli
    if sys.stdout is None:  # the installed program has no console: keep the page's messages in the data folder
        log = settings.data_home() / "logs"
        log.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(log / "page.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115
    parent = os.environ.get("PCX_PARENT_PID")
    if parent and sys.platform == "win32":
        threading.Thread(target=watch_parent, args=(int(parent),), daemon=True).start()
    app = settings.HERE / "app.py"
    sys.argv = ["streamlit", "run", str(app), "--server.address=127.0.0.1", f"--server.port={port}",
                "--server.headless=true", "--browser.gatherUsageStats=false", "--server.maxUploadSize=25",
                "--global.developmentMode=false", "--client.toolbarMode=minimal", "--client.showErrorDetails=none"]
    sys.exit(stcli.main())


def watch_parent(pid: int) -> None:
    """If the launcher is killed (not closed), stop the page too instead of leaving it running."""
    import ctypes
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE: allowed to wait on it
    if handle:
        kernel.WaitForSingleObject(handle, 0xFFFFFFFF)  # returns when the launcher ends
    os._exit(0)


def running_window(port: int, child: subprocess.Popen) -> None:
    url = f"http://127.0.0.1:{port}"
    win = tk.Tk()
    win.title("Price Change Explainer")
    ttk.Label(win, text=f"Running at {url}\nClose this window to stop it.").pack(padx=20, pady=10)
    ttk.Button(win, text="Open in browser", command=lambda: webbrowser.open(url)).pack(pady=4)
    ttk.Button(win, text="Settings (key and folders)", command=lambda: reopen(win, child)).pack(pady=4)

    def stop():
        child.terminate()
        win.destroy()

    win.protocol("WM_DELETE_WINDOW", stop)
    if not os.environ.get("PCX_NO_BROWSER"):  # set by the tests only
        threading.Timer(2.5, lambda: webbrowser.open(url)).start()
    win.mainloop()


def reopen(win, child):
    child.terminate()
    win.destroy()
    main(force_setup=True)


def main(force_setup: bool = False) -> None:
    current = settings.load()
    if force_setup or not settings.is_configured(current):
        window = FirstRun(current)
        window.mainloop()
        if not window.saved:
            return
    port = free_port()
    command = [sys.executable, "--serve", str(port)] if getattr(sys, "frozen", False) \
        else [sys.executable, __file__, "--serve", str(port)]
    child = subprocess.Popen(command, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                             env={**os.environ, "PCX_LAUNCHED": "1", "PCX_PARENT_PID": str(os.getpid())})
    running_window(port, child)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--serve":
        serve(int(sys.argv[2]))
    else:
        main()

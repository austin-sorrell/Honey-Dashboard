"""Windows setup and session manager for the dashboard."""

import ctypes
from ctypes import wintypes
import hashlib
import guided
import time
import json
from revo_link import discover, open_revolution, EXE
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

from start_session import ROOT, STATE, active_release, launch, listening, wait_ready
from launcher_ui import Splash
from services import prepare
from session_updates import candidate, package_version

URL = "http://localhost:3000"
BG = "#0b0c0f"
FG = "#f4f7fb"
MUTED = "#acaeb4"
ACCENT = "#fafafa"
SLOTS = ("Main", "Alt1", "Alt2", "Alt3", "Alt4")


class Wizard:
    def __init__(self, window, restore_requested=lambda: False):
        self.restore_requested = restore_requested
        self.activation_deadline = 0.0
        self.progress_open = False
        if sys.platform == "win32":
            self.user32 = ctypes.WinDLL("user32")
            self.user32.GetForegroundWindow.restype = ctypes.c_void_p
            self.user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
            self.user32.GetAncestor.restype = wintypes.HWND
            self.user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
            self.user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
            self.user32.SetWindowPos.argtypes = [
                wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                ctypes.c_int, ctypes.c_int, wintypes.UINT,
            ]
            self.user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
            self.user32.IsIconic.argtypes = [wintypes.HWND]
        self.window = window
        self.events = queue.Queue()
        self.processes = []
        self.busy = False
        self.log = STATE / f"wizard-{os.getpid()}.log"
        self.pending_release = None
        self.tray_update = False
        self.check = None
        self.archive = None
        self.tray = None
        self.tray_ready = False
        self.worker = None
        self.manual_mode = "--choose-slot" in sys.argv
        self.setup = True
        self.running = False
        version = ".".join(map(str, package_version(Path(__file__).resolve().parents[1])))
        window.title(f"Dashboard · Launcher {version}")
        window.configure(bg=BG)
        window.withdraw()
        self.logo = tk.PhotoImage(file=str(Path(__file__).resolve().parents[1] / "frontend/public/icon-192.png"))
        window.iconphoto(
            True, self.logo.subsample(6), self.logo.subsample(12), self.logo
        )
        if sys.platform == "win32":
            window.attributes("-toolwindow", True)
        self.splash = Splash(window)
        if sys.platform == "win32":
            self.splash.move_window = self.move_progress
        self.minimize_button = tk.Button(
            self.splash, text="—", bg=BG, fg=FG, relief="flat", cursor="hand2",
            activebackground="#39393b", activeforeground=FG, command=self.minimize_progress,
        )
        self.minimize_button.place(relx=1, x=-52, y=12, height=32, width=36)
        self.skip_button = tk.Button(
            self.splash, text="Skip update", bg=BG, fg=FG, relief="flat",
            activebackground="#39393b", activeforeground=FG, cursor="hand2",
            command=self.skip_check,
        )
        on_blur = self.check_foreground if sys.platform == "win32" else self.dismiss_progress
        window.bind("<FocusOut>", lambda _: window.after_idle(on_blur))
        window.bind("<Escape>", lambda _: self.close() if self.check else None)
        panel = tk.Frame(window, bg=BG, padx=32, pady=26)
        panel.pack(fill="both", expand=True)

        self.heading = self.label(panel, "", 23, FG)
        self.heading.pack(anchor="w", pady=(19, 8))
        self.description = self.label(panel, "", 11, MUTED)
        self.description.pack(anchor="w", fill="x")
        self.bar = tk.Frame(panel, height=1, bg="#28292c")
        self.bar.pack(fill="x", pady=20)
        actions = tk.Frame(panel, bg=BG)
        actions.pack(anchor="w")
        self.primary = tk.Button(
            actions, bg=ACCENT, fg=BG, relief="flat", padx=16, pady=7
        )
        self.primary.pack(side="left")
        self.secondary = tk.Button(
            actions, bg="#27282c", fg=FG, relief="flat", padx=16, pady=7
        )
        self.secondary.pack(side="left", padx=12)
        self.home()
        self.capture_status = ""
        install_key = hashlib.sha256(str(ROOT).casefold().encode()).hexdigest()[:16]
        self.preference = (
            Path(os.environ["LOCALAPPDATA"])
            / "Dashboard"
            / install_key
            / "capture-slot.txt"
        )
        self.source = self.preference.with_name("revolution-folder.txt")
        self.folder = (
            self.source.read_text(encoding="utf-8").strip()
            if self.source.exists()
            else ""
        )
        self.slot = ""
        if self.preference.is_file():
            self.slot = self.preference.read_text(encoding="utf-8").strip()
        self.exe_file = self.preference.with_name("revolution-exe.txt")
        self.exe = (
            self.exe_file.read_text(encoding="utf-8").strip()
            if self.exe_file.is_file()
            else ""
        )
        self.panel = panel
        self.watching = False
        if "--update" in sys.argv:
            window.after_idle(self.choose_update)
        else:
            self.begin(True)
        window.protocol("WM_DELETE_WINDOW", self.close)
        window.after(120, self.poll)

    def position(self, loading=False):
        win = self.window
        win.withdraw()
        self.progress_open = loading
        # Keep an ordinary managed HWND for native drag, taskbar and focus events.
        if sys.platform == "win32":
            win.attributes("-toolwindow", not loading)
        win.resizable(not loading, not loading)
        win.attributes("-topmost", False)
        if loading:
            width, height = 560, 320
        else:
            self.splash.hide()
            win.update_idletasks()
            width, height = (
                max(560, self.panel.winfo_reqwidth()),
                max(310, self.panel.winfo_reqheight()),
            )
        x = max(0, (win.winfo_screenwidth() - width) // 2)
        y = max(0, (win.winfo_screenheight() - height) // 2)
        win.geometry(f"{width}x{height}+{x}+{y}")
        if loading:
            self.restore_progress()
        else:
            win.deiconify()
            win.lift()

    def move_progress(self, dx, dy):
        # Screen coordinates can be negative on secondary monitors. Move by
        # the pointer delta without changing activation or stacking order.
        hwnd = self.progress_handle()
        rect = wintypes.RECT()
        if self.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            self.user32.SetWindowPos(hwnd, None, rect.left + dx, rect.top + dy,
                                     0, 0, 0x15)  # NOSIZE | NOZORDER | NOACTIVATE

    def configure_frame(self):
        hwnd = self.progress_handle()
        # Keep the system caption for native dragging, without a close button.
        style = self.user32.GetWindowLongW(hwnd, -16)
        self.user32.SetWindowLongW(hwnd, -16, style & ~0x000F0000)
        # HWND_NOTOPMOST, FRAMECHANGED | NOACTIVATE | NOMOVE | NOSIZE
        self.user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x33)
        try:
            dark = ctypes.c_int(1)
            ctypes.WinDLL("dwmapi").DwmSetWindowAttribute(
                wintypes.HWND(hwnd), 20, ctypes.byref(dark), ctypes.sizeof(dark))
        except (OSError, AttributeError):
            pass

    def progress_handle(self):
        # GA_ROOT resolves Tk's inner widget to the native top-level window.
        return self.user32.GetAncestor(self.window.winfo_id(), 2)

    def minimized(self):
        if self.window.state() == "withdrawn":
            return True
        if sys.platform == "win32":
            return bool(self.user32.IsIconic(self.progress_handle()))
        return self.window.state() != "normal"

    def restore_progress(self):
        self.activation_deadline = time.monotonic() + 0.75
        self.window.deiconify()
        self.window.update_idletasks()
        if sys.platform == "win32":
            self.configure_frame()
        self.splash.focus_set()
        self.check_foreground()

    def minimize_progress(self):
        if not self.progress_open or self.minimized():
            return
        self.splash.end_drag()
        self.window.iconify()

    def check_foreground(self):
        if (sys.platform != "win32" or not self.progress_open
                or not self.window.winfo_ismapped()):
            return
        hwnd = self.progress_handle()
        if not hwnd or self.user32.IsIconic(hwnd):
            return
        foreground = self.user32.GetForegroundWindow()
        if not foreground:
            return  # Windows briefly reports NULL while switching apps.
        if foreground == hwnd:
            self.activation_deadline = 0.0
        elif time.monotonic() >= self.activation_deadline and self.splash.drag_offset is None:
            self.minimize_progress()

    def dismiss_progress(self):
        # Ignore focus changes between the splash and its own controls.
        focus = self.window.focus_get()
        if (self.progress_open
                and (focus is None or focus.winfo_toplevel() is not self.window)):
            self.minimize_progress()

    def show_progress(self, message, fraction):
        self.busy = True
        # Keep the current window state across all installation phases.
        continuing = self.progress_open
        self.splash.show(message, fraction)
        if not continuing:
            self.position(True)

    def hide_progress(self):
        self.progress_open = False
        self.window.attributes("-topmost", False)
        self.window.withdraw()
        self.splash.hide()

    def choose_update(self):
        file = filedialog.askopenfilename(
            title="Choose a trusted, newer Dashboard ZIP",
            filetypes=[("Dashboard ZIP", "*.zip")],
        )
        if not file:
            if not self.running:
                self.window.destroy()
            return
        if self.running:
            if not messagebox.askyesno(
                "Install update?",
                "This restarts Dashboard. Exit other Dashboard sessions first. Revolution stays open.",
            ):
                return
            self.stop_owned()
            self.worker = None
            self.watching = False
            self.running = False
            self.stop_tray()
        self.archive = Path(file)
        self.begin(True)

    def start_check(self):
        # Network timeouts apply to individual reads. Bound the entire check
        # from Tk and accept results only from the currently displayed attempt.
        check = self.check = threading.Event()
        startup = not self.running
        app = None if startup else self.app
        self.show_progress("Checking for updates…", 0.05)
        if startup:
            self.skip_button.place(x=22, y=12, height=32)
        self.check_timer = self.window.after(
            15000 if startup else 45000,
            lambda: self.finish_check(check, None, "Update check timed out. Please retry from the tray."),
        )

        def lookup():
            try:
                if startup and any(listening(port) for port in (3000, 8000)):
                    release = None
                else:
                    release = candidate(ROOT, app or active_release(), cancelled=check)
            except Exception as exc:
                self.events.put(("update-check", (check, None, str(exc))))
            else:
                self.events.put(("update-check", (check, release, None)))

        threading.Thread(target=lookup, daemon=True).start()

    def end_check(self):
        self.check.set()
        self.check = None
        self.window.after_cancel(self.check_timer)
        self.skip_button.place_forget()
        self.busy = False

    def skip_check(self):
        if self.check:
            self.finish_check(self.check, None, None)

    def finish_check(self, check, release, error):
        if self.check is not check:
            return
        self.end_check()
        if not self.running:
            # Always allow startup with the installed version, even offline.
            if error:
                try:
                    STATE.mkdir(exist_ok=True)
                    with self.log.open("a", encoding="utf-8") as log:
                        print(f"Update skipped. Using the installed version. {error}", file=log)
                except OSError:
                    pass
            self.pending_release = release
            self.begin(True, checked=True)
            return
        if error or not release:
            self.hide_progress()
            self.set_title("Update check failed" if error else "Already up to date")
            if error:
                messagebox.showerror("Auto Update", error)
            return
        self.busy = True
        self.splash.status("Restarting Dashboard…", 0.08)

        def stop_for_update():
            try:
                self.stop_owned()
            except Exception as exc:
                self.events.put(("update-stopped", (None, str(exc))))
            else:
                self.events.put(("update-stopped", (release, None)))

        threading.Thread(target=stop_for_update, daemon=True).start()

    def start_tray(self):
        if self.tray and self.tray.poll() is None:
            self.hide_progress()
            return
        try:
            with self.log.open("a", encoding="utf-8") as log:
                proc = subprocess.Popen(
                    [
                        str(self.app / "backend/.venv/Scripts/python.exe"),
                        str(self.app / "backend/tray.py"),
                    ],
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    text=True,
                    encoding="utf-8",
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=log,
                    env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                )
            self.tray = proc
            self.tray_ready = False

            def check_tray():
                if self.tray is proc and not self.tray_ready:
                    self.tray_action(proc, "failed")

            self.window.after(10000, check_tray)

            def read():
                with proc.stdout:
                    for line in proc.stdout:
                        self.events.put(("tray", (proc, line.strip())))
                self.events.put(("tray", (proc, "failed")))

            threading.Thread(target=read, daemon=True).start()
        except OSError as exc:
            self.tray = None
            self.position()
            messagebox.showwarning("Tray unavailable", str(exc))

    def stop_tray(self):
        proc, self.tray = self.tray, None
        if proc:
            try:
                proc.stdin.close()
            except OSError:
                pass

    def tray_action(self, proc, cmd):
        if self.tray is not proc:
            return
        if self.busy:
            if cmd in ("show", "open"):
                self.restore_progress()
            return
        if cmd == "failed":
            self.stop_tray()
            self.position()
            messagebox.showwarning(
                "Dashboard",
                "The tray icon stopped. Dashboard is still running. See View log for details.",
            )
        elif cmd == "ready":
            self.tray_ready = True
            self.set_title(self.heading.cget("text"))
            self.hide_progress()
        elif cmd == "show":
            self.splash.show(self.status_line(), 1)
            self.position(True)
        elif cmd == "open":
            webbrowser.open(URL)
        elif cmd == "log":
            self.show_log()
        elif cmd == "quit":
            self.close(quit_session=True)
        elif cmd == "auto-update" and self.running:
            if not any(p is not self.worker and p.poll() is None for p in self.processes):
                self.set_title("Run Auto Update on the host desktop")
                return
            self.set_title("Checking for updates…")
            self.start_check()
        elif cmd == "update":
            self.choose_update()
        elif cmd == "account" and self.running:
            if self.worker:
                self.stop_owned(self.worker)
            self.worker = None
            self.stop_tray()
            self.watching = self.running = False
            self.manual_mode = True
            self.configure_link()

    def status_line(self):
        return self.heading.cget("text") + " · " + self.description.cget("text")

    def set_title(self, text):
        if self.tray:
            try:
                self.tray.stdin.write(f"Dashboard · {text}\n")
                self.tray.stdin.flush()
            except OSError:
                pass

    def configure_link(self):
        self.setup = False
        if not self.manual_mode and (self.slot not in SLOTS or "--guided" in sys.argv):
            self.guide()
            self.position()
            return
        if (
            not self.manual_mode
            and self.slot in SLOTS
            and self.folder
            and Path(self.folder).is_dir()
            and (not self.exe or Path(self.exe).is_file())
        ):
            if self.exe:
                try:
                    open_revolution(self.exe)
                except (OSError, subprocess.SubprocessError) as exc:
                    messagebox.showwarning("Open Revolution manually", str(exc))
            self.begin(False)
            return
        self.heading.config(text="Connect Revolution")
        self.description.config(
            text="Select this desktop’s account. Open Revolution and start gathering so Dashboard can find the active log."
        )
        self.link = tk.Frame(self.panel, bg=BG)
        self.link.pack(before=self.bar, fill="x", pady=(12, 0))
        self.choice = ttk.Combobox(self.link, values=SLOTS, state="readonly", width=10)
        self.choice.set(self.slot if self.slot in SLOTS else "Main")
        self.choice.grid(row=0, column=0, sticky="w")
        ttk.Button(
            self.link, text="Choose and open Revolution EXE…", command=self.pick_exe
        ).grid(row=0, column=1, padx=10)
        self.auto = tk.BooleanVar(value=bool(self.exe))
        ttk.Checkbutton(
            self.link, text="Open Revolution with Dashboard", variable=self.auto
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=8)
        self.exe_label = self.label(
            self.link, self.exe or "Already running? Leave the EXE blank.", 10, MUTED
        )
        self.exe_label.grid(row=2, column=0, columnspan=2, sticky="w")
        self.primary.config(text="Find active log", state="normal", command=self.scan)
        self.secondary.config(
            text="Choose log folder…", state="normal", command=self.manual
        )

        self.position()

    def guide(self):
        self.heading.config(text="Link this desktop")
        self.description.config(
            text="Select the account and check the application path before opening Revolution. Copies in Downloads or on the desktop will be kept and copied into your RevolutionMacro folder."
        )
        self.link = tk.Frame(self.panel, bg=BG)
        self.link.pack(before=self.bar, fill="x", pady=(10, 0))
        self.choice = ttk.Combobox(self.link, values=SLOTS, state="readonly", width=11)
        self.choice.set(self.slot if self.slot in SLOTS else "Main")
        self.choice.pack(anchor="w")
        self.user_home = Path(os.environ["USERPROFILE"])
        files = [str(p) for p in guided.candidates(self.user_home)]
        if self.exe and Path(self.exe).is_file() and self.exe not in files:
            files.insert(0, self.exe)
        self.paths = ttk.Combobox(self.link, values=files, state="readonly", width=62)
        self.paths.pack(fill="x", pady=10)
        if self.exe in files:
            self.paths.set(self.exe)
        elif files:
            self.paths.set(files[0])
        self.path_label = self.label(self.link, "", 10, MUTED)
        self.path_label.pack(anchor="w")

        def display(*args):
            self.path_label.config(
                text=self.paths.get() or "Select Browse to locate your EXE."
            )

        self.paths.bind("<<ComboboxSelected>>", display)
        display()
        self.auto = tk.BooleanVar(value=True)
        self.make_link = tk.BooleanVar(value=True)
        self.auto_check = ttk.Checkbutton(
            self.link, text="Open Revolution with Dashboard", variable=self.auto
        )
        self.auto_check.pack(anchor="w", pady=(10, 2))
        self.link_check = ttk.Checkbutton(
            self.link,
            text="Create a Dashboard desktop shortcut",
            variable=self.make_link,
        )
        self.link_check.pack(anchor="w")

        def browse():
            path = filedialog.askopenfilename(
                title="Select your trusted Revolution Macro application",
                filetypes=[("Revolution Macro", "*.exe")],
            )
            if path:
                self.paths.set(path)
                display()

        self.primary.config(
            text="Open and connect", state="normal", command=self.guided_launch
        )
        self.secondary.config(text="Browse…", state="normal", command=browse)

        def manual_setup():
            self.manual_mode = True
            self.link.destroy()
            self.configure_link()

        tk.Button(
            self.link,
            text="Link an existing log manually",
            bg=BG,
            fg=MUTED,
            relief="flat",
            command=manual_setup,
        ).pack(anchor="w")

    def guided_launch(self):
        try:
            target = guided.prepare(Path(self.paths.get()), self.user_home)
            self.exe = str(target)
            self.paths.set(self.exe)
            self.path_label.config(text=self.exe)
            self.since = time.time()
            open_revolution(self.exe)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            messagebox.showerror("Check Revolution", str(exc))
            return
        for control in (self.choice, self.paths, self.auto_check, self.link_check):
            control.config(state="disabled")
        self.primary.config(text="Looking for activity…", state="disabled")
        self.secondary.config(
            text="Choose log folder…", command=self.manual, state="normal"
        )
        self.heading.config(text="Start gathering in Revolution")
        self.description.config(
            text="Waiting for fresh activity from "
            + self.choice.get()
            + ". This window will open Dashboard when it finds a single active log."
        )
        self.position()
        self.searching = True
        self.guided_scan()

    def guided_scan(self):
        if not self.searching:
            return

        def run():
            try:
                result = discover(self.exe)
                fresh = [
                    folder
                    for folder, name in result.items()
                    if (folder / name).stat().st_mtime >= self.since
                ]
            except Exception:
                fresh = []
            self.events.put(("guided", fresh))

        threading.Thread(target=run, daemon=True).start()

    def pick_exe(self):
        file = filedialog.askopenfilename(
            title="Choose the Revolution Macro application you trust",
            filetypes=[("Revolution Macro", "*.exe")],
        )
        if not file:
            return
        if not EXE.fullmatch(Path(file).name):
            messagebox.showerror(
                "Choose Revolution",
                "Select RevolutionMacro.exe or a numbered copy such as RevolutionMacro(1).exe.",
            )
            return
        self.exe = file
        self.exe_label.config(text=file)
        try:
            launched = open_revolution(file)
            self.description.config(
                text=(
                    "Revolution opened."
                    if launched
                    else "Revolution is already running."
                )
                + " Start gathering, then click Find active log."
            )
        except (OSError, subprocess.SubprocessError) as exc:
            messagebox.showwarning("Open Revolution manually", str(exc))

    def scan(self):
        self.primary.config(state="disabled")
        self.secondary.config(state="disabled")
        self.description.config(
            text="Checking this desktop for recent Revolution activity…"
        )
        exe = self.exe

        def run():
            try:
                result = discover(exe)
            except Exception:
                result = {}
            self.events.put(("found", result))

        threading.Thread(target=run, daemon=True).start()

    def manual(self):
        self.picking = True
        folder = filedialog.askdirectory(
            title="Select the folder directly containing the current Revolution .log file",
            mustexist=True,
            initialdir=self.folder
            or (str(Path(self.exe).parent) if self.exe else os.environ["LOCALAPPDATA"]),
        )
        self.picking = False
        if folder:
            self.link_folder(Path(folder))

    def link_folder(self, folder):
        if self.auto.get() and (not self.exe or not Path(self.exe).is_file()):
            messagebox.showerror(
                "Select Revolution", "Choose an EXE or turn off automatic opening."
            )
            return
        if not any(folder.glob("*.log")):
            messagebox.showerror(
                "No logs found",
                "Select the folder directly containing Revolution’s .log files.",
            )
            return
        self.folder = str(folder)
        self.slot = self.choice.get()
        try:
            self.preference.parent.mkdir(parents=True, exist_ok=True)
            self.source.write_text(self.folder, encoding="utf-8")
            self.preference.write_text(self.slot, encoding="utf-8")
            # Keep the update target separate from the auto-open preference.
            self.exe_file.with_name("revolution-selected.txt").write_text(
                self.exe, encoding="utf-8"
            )
            self.exe_file.write_text(
                self.exe if self.auto.get() else "", encoding="utf-8"
            )
        except OSError as exc:
            messagebox.showerror("Save account", str(exc))
            return
        if getattr(self, "searching", False):
            self.searching = False
            if self.make_link.get():
                try:
                    guided.shortcut(ROOT, app=self.app)
                except (OSError, subprocess.SubprocessError):
                    messagebox.showwarning(
                        "Desktop shortcut unavailable",
                        "Use start.bat inside the Dashboard folder instead.",
                    )
        self.link.destroy()
        self.manual_mode = False
        self.home()
        self.begin(False)

    def read_status(self, worker):
        pipe = worker.stdout
        with pipe:
            for line in pipe:
                try:
                    self.events.put(("link", (worker, json.loads(line))))
                except ValueError:
                    continue
        self.events.put(
            (
                "link",
                (
                    worker,
                    ["Offline", "Worker exited. Check View log and restart Dashboard."],
                ),
            )
        )

    def label(self, parent, value, size, color):
        return tk.Label(
            parent,
            text=value,
            font=("Segoe UI", size),
            bg=BG,
            fg=color,
            anchor="w",
            justify="left",
            wraplength=485,
        )

    def home(self):
        self.primary.config(text="Working…", state="disabled")
        self.secondary.config(text="View log", command=self.show_log)

    def begin(self, update, checked=False):
        if update and not checked and not self.archive and not self.pending_release:
            self.start_check()
            return
        self.last_update = update
        if not update:
            self.watching = False
        self.primary.config(state="disabled")

        self.setup = update
        self.show_progress(
            "Preparing Dashboard…" if update else "Starting Dashboard…",
            0.09 if update else 0.76,
        )
        threading.Thread(target=self.work, args=(update,), daemon=True).start()

    def start_services(self, app, env):
        hidden = dict(
            cwd=app,
            env=env,
            creationflags=subprocess.CREATE_NO_WINDOW,
            stdin=subprocess.DEVNULL,
        )
        python = app / "backend/.venv/Scripts/python.exe"
        cmd = [str(python), str(app / "backend/services.py")]
        with self.log.open("a", encoding="utf-8") as log:
            output = dict(stdout=log, stderr=subprocess.STDOUT)
            if self.setup:

                def status(text):
                    self.events.put(("status", text))

                prepare(app, env, log, status)
                return
            self.events.put(("status", "Connecting to Dashboard…"))
            # Only serve the web UI off this PC when a password has been configured.
            password = (
                subprocess.run(
                    [
                        str(python),
                        "-c",
                        "from dotenv import load_dotenv;import os,sys;load_dotenv(sys.argv[1]);sys.exit(0 if os.getenv('DASHBOARD_PASSWORD') else 1)",
                        str(ROOT / "backend/.env"),
                    ],
                    **hidden,
                    **output,
                ).returncode
                == 0
            )
            env["DASHBOARD_LISTEN"] = "0.0.0.0" if password else "127.0.0.1"
            for role, port in (("collector", 8000), ("dashboard", 3000)):
                if not listening(port):
                    self.processes.append(
                        subprocess.Popen(cmd + [role], **hidden, **output)
                    )
            wait_ready()
            self.events.put(("status", "Linking this desktop…"))
            subprocess.run(
                [str(python), "backend/laptop_link.py"], **hidden, **output, check=True
            )

            # A second Windows session still needs its own worker when the HTTP services already exist.
            try:
                worker = subprocess.Popen(
                    [
                        str(python),
                        str(app / "backend/live_capture.py"),
                        self.slot,
                        self.folder,
                    ],
                    **hidden,
                    stdout=subprocess.PIPE,
                    stderr=log,
                    text=True,
                )
                self.worker = worker
                self.processes.append(worker)
                status = worker.stdout.readline().strip()
                self.watching = status == "ready"
                if not self.watching:
                    worker.stdout.close()
                if status in ("ready", "already running"):
                    self.capture_status = f"Monitoring logs for {self.slot}."
                elif status == "desktop busy":
                    self.capture_status = "This desktop already has a worker. Close its original window to change slots."
                elif status == "folder busy":
                    self.capture_status = (
                        "This log folder is already linked to another running account."
                    )
                elif status == "slot in use":
                    self.capture_status = (
                        f"{self.slot} is assigned to another running session."
                    )
                else:
                    self.capture_status = (
                        "Live Capture could not start. Open View log for details."
                    )
            except OSError as exc:
                self.capture_status = f"Live Capture could not start: {exc}"

    def stop_owned(self, only=None):
        for proc in self.processes[:]:
            if only is not None and proc is not only:
                continue
            if proc.poll() is None:
                result = subprocess.run(
                    ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                    timeout=12,
                    capture_output=True,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                if result.returncode and proc.poll() is None:
                    raise RuntimeError(
                        "Windows could not stop a dashboard service. Please retry."
                    )
                proc.wait(timeout=10)
            self.processes.remove(proc)

    def work(self, update):
        try:

            def warn(text):
                with self.log.open("a", encoding="utf-8") as log:
                    print(text, file=log)

            self.app = launch(
                update, start=self.start_services, archive=self.archive, warn=warn,
                staged=self.pending_release if update else None, checked=True,
            )
            if update:
                if (
                    self.preference.exists()
                    and not self.preference.with_name("shortcut-icon-white-v2").exists()
                ):
                    try:
                        guided.shortcut(ROOT, existing_only=True, app=self.app)
                        self.preference.with_name("shortcut-icon-white-v2").touch()
                    except (OSError, subprocess.SubprocessError) as exc:
                        warn(f"Could not update shortcut icon. {exc}")
                self.archive = None
                self.events.put(("installed", ""))
            else:
                worker = self.worker if self.watching else None
                self.events.put(("ready", ""))
                if worker:
                    self.read_status(worker)
        except Exception as exc:
            try:
                self.stop_owned()
            except Exception as cleanup:
                exc = RuntimeError(f"{exc}\n{cleanup}")
            self.events.put(("error", str(exc)))

    def poll(self):
        self.check_foreground()
        if self.restore_requested():
            if self.busy:
                self.restore_progress()
            elif self.running:
                webbrowser.open(URL)
            else:
                self.window.deiconify()
                self.window.lift()
                self.window.focus_force()
        while not self.events.empty():
            event, message = self.events.get()
            if event == "guided":
                if not self.searching:
                    continue
                if getattr(self, "picking", False):
                    self.window.after(3000, self.guided_scan)
                elif len(message) == 1:
                    self.link_folder(message[0])
                elif len(message) > 1:
                    self.description.config(
                        text="More than one log is updating. Choose this account’s log folder to avoid mixing sessions."
                    )
                    self.folder = str(message[0])
                else:
                    if time.time() - self.since > 60:
                        self.description.config(
                            text="Still checking. If Revolution is gathering, choose its active log folder manually."
                        )
                    self.window.after(3000, self.guided_scan)
                continue
            if event == "found":
                self.primary.config(state="normal")
                self.secondary.config(state="normal")
                if len(message) == 1:
                    folder, name = next(iter(message.items()))
                    self.description.config(
                        text="Found a recent Revolution log. Verify the account and folder."
                    )
                    if messagebox.askyesno(
                        "Connect this account?",
                        f"Use this log for {self.choice.get()}?\n\n{folder / name}",
                    ):
                        self.link_folder(folder)
                elif message:
                    self.description.config(
                        text="Multiple active logs found. Choose this desktop’s log folder manually."
                    )
                    self.folder = str(next(iter(message)))
                else:
                    self.description.config(
                        text="No recent log found. Start gathering in Revolution, then retry or choose the log folder manually."
                    )
                continue
            if event == "tray":
                try:
                    self.tray_action(*message)
                except Exception as exc:
                    messagebox.showerror("Dashboard", str(exc))
                if getattr(self, "closed", False):
                    return
                continue
            if event == "link":
                worker, data = message
                if self.worker is not worker:
                    continue
                title = f"{self.slot} · {data[0]}"
                self.heading.config(text=title)
                self.set_title(title)
                self.description.config(text=data[1])
                if not self.busy and self.tray_ready and self.tray and self.splash.winfo_ismapped():
                    self.splash.status(self.status_line(), 1)
                continue
            if event == "status":
                progress = {
                    "Preparing Python…": 0.15,
                    "Installing Dashboard dependencies…": 0.25,
                    "Checking website files…": 0.4,
                    "Installing website dependencies…": 0.5,
                    "Building the dashboard…": 0.64,
                    "Connecting to Dashboard…": 0.84,
                    "Linking this desktop…": 0.94,
                }
                self.splash.status(message, progress.get(message, self.splash.target))
                continue
            if event == "update-check":
                self.finish_check(*message)
                continue
            self.busy = False
            if event == "update-stopped":
                release, error = message
                if error:
                    self.hide_progress()
                    self.set_title("Update failed")
                    messagebox.showerror("Auto Update", error)
                    continue
                self.worker = None
                self.watching = self.running = False
                self.stop_tray()
                self.pending_release = release
                self.tray_update = True
                self.begin(True)
                continue
            if event == "installed":
                self.pending_release = None
                if self.tray_update:
                    self.begin(False)
                else:
                    self.configure_link()
                continue
            if event == "ready":
                self.running = True
                self.splash.status("Dashboard is ready", 1)
                if not self.tray_update and not self.minimized():
                    webbrowser.open(URL)
                self.tray_update = False
                self.heading.config(
                    text="Waiting for Revolution"
                    if self.watching
                    else "Check connection"
                )
                self.description.config(text=self.capture_status)
                self.primary.config(
                    text="Open dashboard",
                    command=lambda: webbrowser.open(URL),
                    state="normal",
                )
                self.secondary.config(
                    text="View log", command=self.show_log, state="normal"
                )
                self.window.after(220, self.start_tray)
            else:
                self.home()
                self.heading.config(text="Setup needs attention")
                self.description.config(text=message)
                self.primary.config(
                    text="Retry",
                    state="normal",
                    command=lambda: self.begin(self.last_update),
                )
                self.secondary.config(
                    text="View log", command=self.show_log, state="normal"
                )
                self.position()
                if self.archive:
                    self.archive = None
                    self.primary.config(text="Use installed version")
        self.window.after(250 if self.running else 100, self.poll)

    def show_log(self):
        if self.log.exists():
            subprocess.Popen(["notepad.exe", str(self.log)])
        else:
            messagebox.showinfo(
                "Setup log", "Setup stopped before the service log was created."
            )

    def close(self, quit_session=False):
        if self.check:
            self.end_check()
            if self.running:
                self.hide_progress()
                self.set_title("Update cancelled")
            else:
                self.closed = True
                self.window.destroy()
            return
        if self.busy:
            return
        if self.running and self.tray and not quit_session:
            self.hide_progress()
            return
        if self.processes:
            if not messagebox.askyesno(
                "End session?", "Stop the dashboard services started by this window?"
            ):
                return
            try:
                self.stop_owned()
            except Exception as exc:
                messagebox.showerror("End session", str(exc))
                return
        self.stop_tray()
        self.closed = True
        self.window.destroy()


def main():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    key = hashlib.sha256(str(ROOT).casefold().encode()).hexdigest()[:16]
    mutex = kernel.CreateMutexW(None, False, "Local\\Dashboard-" + key)
    duplicate = mutex and ctypes.get_last_error() == 183
    # Auto-reset signal shared only by launchers for this install and desktop.
    kernel.CreateEventW.restype = ctypes.c_void_p
    kernel.SetEvent.argtypes = [ctypes.c_void_p]
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    restore = kernel.CreateEventW(None, False, False, "Local\\Dashboard-restore-" + key)
    if duplicate:
        if restore and ctypes.get_last_error() == 183 and kernel.SetEvent(restore):
            return
        if listening(3000):
            webbrowser.open(URL)
        else:
            messagebox.showinfo(
                "Dashboard", "Dashboard is already starting on this desktop."
            )
        sys.exit()
    window = tk.Tk()
    Wizard(window, lambda: bool(restore) and kernel.WaitForSingleObject(restore, 0) == 0)
    window.mainloop()


if __name__ == "__main__":
    main()

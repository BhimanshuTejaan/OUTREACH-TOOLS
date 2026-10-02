import ctypes
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import platform
import queue
import sys
import threading
import tkinter as tk
from tkinter import messagebox
import webbrowser
from PIL import Image
import psutil
import pystray
from app_paths import DATA, RESOURCES, SITE, VERSION
from device_state import DeviceState
from device_client import DeviceClient
from local_services import LocalServices
from windows_shell import Instance, bind_process_tree, set_startup, startup_enabled

def make_log():
    log = logging.getLogger("outreach"); log.setLevel(logging.INFO)
    handler = RotatingFileHandler(DATA / "logs/service.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler); return log

class App(tk.Tk):
    def report_callback_exception(self, kind, error, traceback):
        self.log.error("Window callback failed", exc_info=(kind, error, traceback))

    def __init__(self, instance):
        super().__init__(); self.instance = instance; self.closing = False; self.notification_shown = False
        self.title("Outreach Machine"); self.geometry("610x410"); self.minsize(560, 390)
        self.configure(bg="#f5f6f8"); self.iconbitmap(str(RESOURCES / "OutreachMachine.ico"))
        self.log = make_log(); self.state_data = DeviceState(); self.updates = queue.Queue()
        self.services = LocalServices(self.log); self.client = None
        self.snapshot = {"device_id": self.state_data.value["device_id"], "process_id": os.getpid(), "version": VERSION, "connection": "Preparing", "transcribe": "Loading", "scan": "Loading"}
        outer = tk.Frame(self, bg="white"); outer.pack(fill="both", expand=True, padx=18, pady=18)
        tk.Label(outer, text="OUTREACH MACHINE LOCAL SERVICE", font=("Segoe UI", 14, "bold"), bg="white").pack(anchor="w", padx=18, pady=(18, 12))
        self.message = tk.StringVar(value="Welcome. Preparing the included components…")
        tk.Label(outer, textvariable=self.message, wraplength=530, justify="left", bg="white", fg="#4a5871", font=("Segoe UI", 10)).pack(fill="x", padx=18, pady=(0, 14))
        tk.Label(outer, text="Laptop Access Code", bg="white", font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=18)
        self.code = tk.StringVar(value=self.state_data.code)
        tk.Entry(outer, textvariable=self.code, state="readonly", font=("Consolas", 15), justify="center", readonlybackground="#f5f6f8").pack(fill="x", padx=18, pady=8, ipady=7)
        buttons = tk.Frame(outer, bg="white"); buttons.pack(fill="x", padx=18)
        tk.Button(buttons, text="Copy Code", command=self.copy_code).pack(side="left", padx=(0, 8))
        self.rotate_button = tk.Button(buttons, text="Generate New Access Code", command=self.rotate, state="disabled"); self.rotate_button.pack(side="left")
        tk.Button(buttons, text="Open Website", command=self.open_website).pack(side="right")
        self.labels = {}
        for key, title in (("transcribe", "Local Transcriber"), ("scan", "Instagram Scraper"), ("connection", "Website Connection")):
            label = tk.StringVar(value=title + ": Loading…"); self.labels[key] = (label, title)
            tk.Label(outer, textvariable=label, bg="white", font=("Segoe UI", 10), anchor="w").pack(fill="x", padx=18, pady=(8, 0))
        self.startup = tk.BooleanVar(value=startup_enabled())
        tk.Checkbutton(outer, text="Start Outreach Machine when Windows starts", variable=self.startup, command=self.change_startup, bg="white").pack(anchor="w", padx=14, pady=(10, 0))
        self.protocol("WM_DELETE_WINDOW", self.hide)
        self.tray = pystray.Icon("outreach-machine", Image.open(RESOURCES / "OutreachMachine.ico"), "Outreach Machine", pystray.Menu(
            pystray.MenuItem("Open", lambda *_: self.updates.put(("show", "")), default=True),
            pystray.MenuItem("Open Website", lambda *_: self.open_website()),
            pystray.MenuItem("Copy Access Code", lambda *_: self.updates.put(("copy", ""))),
            pystray.MenuItem("Generate New Access Code", lambda *_: self.updates.put(("rotate", ""))),
            pystray.MenuItem("Restart Local Service", lambda *_: self.updates.put(("restart", ""))),
            pystray.MenuItem("Open Logs", lambda *_: os.startfile(DATA / "logs")),
            pystray.MenuItem("Start with Windows", lambda *_: self.updates.put(("startup", "")), checked=lambda _: startup_enabled()),
            pystray.MenuItem("Quit", lambda *_: self.updates.put(("quit", ""))),
        ))
        self.tray.run_detached(); self.after(100, self.drain)
        if "--background" in sys.argv: self.withdraw()
        threading.Thread(target=self.prepare, daemon=True).start()

    def status(self, key, value): self.updates.put((key, value))
    def prepare(self):
        try:
            memory = psutil.virtual_memory()
            self.log.info("Hardware: %s, %s logical CPUs, %.1f GiB RAM; bundled Whisper uses CPU", platform.machine(), os.cpu_count(), memory.total/1024**3)
            if platform.machine().lower() not in ("amd64", "x86_64") or memory.total < 7 * 1024**3:
                raise RuntimeError("This version requires 64-bit Windows and at least 8 GB of memory.")
            self.services.prepare(lambda message: self.status("message", message))
            self.status("transcribe", "Ready"); self.status("scan", "Ready")
            self.status("message", "Registering this computer and connecting to the website…")
            self.client = DeviceClient(self.state_data, self.services, self.status, self.log); self.client.start()
        except Exception as error:
            self.log.error("Setup failed: %s", type(error).__name__)
            self.status("message", str(error)); self.status("connection", "Setup error")

    def drain(self):
        if self.closing: return
        if self.instance.poll(self.instance.show): self.show()
        if self.instance.poll(self.instance.quit): self.quit_app(force=True); return
        while not self.updates.empty():
            key, value = self.updates.get()
            if key in self.labels:
                variable, title = self.labels[key]; variable.set(title + ": " + value)
                self.snapshot[key] = value
                if key == "connection":
                    online = value == "Connected"
                    self.rotate_button.configure(state="normal" if online else "disabled")
                    self.message.set("Ready. Copy your code, open the website, and keep this app running." if online else value)
            elif key == "message": self.message.set(value)
            elif key == "code": self.code.set(value); self.message.set("New code saved. Your previous code no longer works.")
            elif key == "show": self.show()
            elif key == "copy": self.copy_code()
            elif key == "rotate": self.rotate()
            elif key == "restart": self.restart()
            elif key == "startup": self.startup.set(not startup_enabled()); self.change_startup()
            elif key == "quit": self.quit_app(); return
        temporary = DATA / "runtime-status.tmp"
        try:
            temporary.write_text(json.dumps(self.snapshot), encoding="utf-8")
            os.replace(temporary, DATA / "runtime-status.json")
        except OSError:
            # Diagnostic readers/antivirus may briefly hold the status file.
            # They must never stop the window's controls or Quit event.
            pass
        self.after(250, self.drain)

    def show(self): self.deiconify(); self.state("normal"); self.lift(); self.focus_force()
    def hide(self):
        self.withdraw()
        if not self.notification_shown:
            self.notification_shown = True
            try: self.tray.notify("Outreach Machine is still running. Use the tray menu's Quit to stop it.", "Running in the system tray")
            except Exception: pass
    def open_website(self): webbrowser.open(SITE + "/outreach-machine")
    def copy_code(self):
        self.clipboard_clear(); self.clipboard_append(self.state_data.code); self.update()
        self.message.set("Access code copied. Paste it into the website.")
    def change_startup(self):
        try: set_startup(self.startup.get()); self.tray.update_menu()
        except OSError: self.message.set("Could not change the Windows startup setting.")
    def rotate(self):
        if not self.client or not self.client.connected: self.message.set("Connect to the website before generating a new code."); return
        if not messagebox.askyesno("Generate a new code?", "The previous access code will stop working. Generate a new code?", parent=self): return
        self.rotate_button.configure(state="disabled")
        def work():
            try: self.client.rotate()
            except Exception: self.status("message", "Code change is waiting for the connection. It will retry automatically.")
            self.status("connection", "Connected" if self.client.connected else "Disconnected — reconnecting…")
        threading.Thread(target=work, daemon=True).start()
    def restart(self):
        if self.client and any(self.client.busy.values()): self.message.set("A job is running. Wait for it to finish before restarting."); return
        if self.client: self.client.stop()
        self.client = DeviceClient(self.state_data, self.services, self.status, self.log); self.client.start()
    def quit_app(self, force=False):
        if self.closing: return
        if not force and self.client and any(self.client.busy.values()) and not messagebox.askyesno("Quit Outreach Machine?", "A job is running. Stop it and quit?", parent=self): return
        self.closing = True; self.snapshot["connection"] = "Stopped"
        (DATA / "runtime-status.json").write_text(json.dumps(self.snapshot), encoding="utf-8")
        if self.client: self.client.stop()
        self.services.stop(); self.tray.stop(); self.destroy()

def main():
    instance = Instance()
    if "--quit" in sys.argv:
        instance.signal(quit=True)
        try:
            process_id = json.loads((DATA / "runtime-status.json").read_text())["process_id"]
            if process_id != os.getpid():
                process = psutil.Process(process_id)
                if os.path.normcase(process.exe()) == os.path.normcase(sys.executable):
                    process.wait(timeout=30)
        except (OSError, ValueError, KeyError, psutil.NoSuchProcess):
            pass
        return
    if instance.already_running: instance.signal(); return
    job_handle = bind_process_tree()
    try: App(instance).mainloop()
    except Exception as error:
        root = tk.Tk(); root.withdraw(); messagebox.showerror("Outreach Machine", str(error)); root.destroy()
    finally:
        # Closing this handle terminates any remaining browser/media child processes.
        ctypes.windll.kernel32.CloseHandle(job_handle)

if __name__ == "__main__": main()

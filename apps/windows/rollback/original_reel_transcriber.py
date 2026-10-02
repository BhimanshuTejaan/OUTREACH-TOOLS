import os
import re
import sys
import json
import time
import urllib.error
import urllib.request
import threading
import subprocess
import shutil
import secrets
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox
from PIL import Image
import pystray

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "ggml-small.en.bin"
YTDLP = ROOT / "yt-dlp.exe"
WHISPER = ROOT / "whisper-runtime" / "Release" / "whisper-cli.exe"
FFMPEG = shutil.which("ffmpeg")
DOWNLOADS = ROOT / "downloads"
WORKER_CONFIG = ROOT / "website_worker.json"
WORKER_LOG = ROOT / "website-worker.log"
SITE_API = "https://reel-transcript-simple.onlyfury.chatgpt.site/api/local-worker"
SCAN_API = "https://reel-transcript-simple.onlyfury.chatgpt.site/api/scan-worker"
SCANNER_DIR = Path(os.environ.get("INSTAGRAM_SCANNER_DIR", str(ROOT.parent / "REEL SCRAPER TOOL")))
DOWNLOADS.mkdir(exist_ok=True)
TEMP_FILE = re.compile(
    r"^(?:[A-Za-z0-9_-]+\.(?:mp4|mkv|webm|mov|wav|m4a|mp3|flac|opus|ogg)(?:\.part|\.ytdl)?|[A-Za-z0-9_-]+_transcript\.txt)$",
    re.IGNORECASE,
)

def cleanup_temp_files():
    errors = []
    for path in DOWNLOADS.iterdir():
        if path.is_file() and TEMP_FILE.fullmatch(path.name):
            try:
                path.unlink()
            except OSError:
                errors.append(path.name)
    return errors

BG = "#f5f6f8"
FG = "#17202c"
BLUE = "#2457d6"

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Reel Transcriber")
        self.geometry("780x660")
        self.minsize(380, 580)
        self.configure(bg=BG)
        self.busy = False
        self.scanner_busy = False
        try:
            worker_config = json.loads(WORKER_CONFIG.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            worker_config = {}
        self.pair_code = str(worker_config.get("pair_code", ""))
        self.worker_token = str(worker_config.get("worker_token", ""))
        self.worker_stop = threading.Event()
        self.worker_connected_once = False
        self.worker_last_error = ""
        self._closing = False
        self._tray = None
        self.worker_enabled = tk.BooleanVar(value=bool(self.pair_code and self.worker_token))
        self._make_ui()
        self.protocol("WM_DELETE_WINDOW", self._hide_to_tray)
        self._start_tray_icon()
        if "--background" in sys.argv[1:]:
            self.withdraw()
        self.after(300, self._check_files)
        if self.worker_enabled.get():
            self.after(500, self._toggle_worker)

    def _start_tray_icon(self):
        icon_path = ROOT / "Reel Transcriber.ico"
        try:
            image = Image.open(icon_path)
            menu = pystray.Menu(
                pystray.MenuItem("Open Reel Transcriber", self._tray_show, default=True),
                pystray.MenuItem("Exit", self._tray_exit),
            )
            self._tray = pystray.Icon("reel-transcriber", image, "Reel Transcriber", menu)
            self._tray.run_detached()
        except Exception as exc:
            self.status.set("System tray unavailable: " + str(exc)[:160])

    def _tray_show(self, _icon=None, _item=None):
        self.after(0, self._show_window)

    def _show_window(self):
        if self._closing:
            return
        self.deiconify()
        self.state("normal")
        self.lift()
        self.focus_force()

    def _hide_to_tray(self):
        if self._closing:
            return
        self.withdraw()
        if self._tray:
            self._tray.title = "Reel Transcriber is running in the background"
            try:
                self._tray.notify(
                    "The app and website connection are still running. Right-click the tray icon and choose Exit to close it.",
                    "Reel Transcriber is still running",
                )
            except Exception:
                pass

    def _tray_exit(self, _icon=None, _item=None):
        self.after(0, self._exit_app)

    def _exit_app(self):
        if self._closing:
            return
        if (self.busy or self.scanner_busy) and not messagebox.askyesno(
            "Website job in progress",
            "A website job is still running. Exit and stop it?",
            parent=self,
        ):
            return
        self._closing = True
        self.worker_stop.set()
        if self._tray:
            self._tray.stop()
        self.destroy()

    def _make_ui(self):
        outer = tk.Frame(self, bg="white", highlightbackground="#e0e4eb", highlightthickness=1)
        outer.pack(fill="both", expand=True, padx=20, pady=20)
        tk.Label(outer, text="Reel transcriber", bg="white", fg=FG,
                 font=("Segoe UI", 20, "bold")).pack(anchor="w", padx=22, pady=(22, 26))

        tk.Label(outer, text="Instagram Reel link", bg="white", fg=FG,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=22)
        self.link = tk.Entry(outer, font=("Segoe UI", 11), relief="solid", bd=1,
                             highlightthickness=0)
        self.link.pack(fill="x", padx=22, pady=(8, 10), ipady=10)
        self.link.bind("<Return>", lambda _e: self.transcribe())

        self.run_button = tk.Button(outer, text="Transcribe", command=self.transcribe,
                                    bg=BLUE, fg="white", activebackground="#1b46b0",
                                    activeforeground="white", relief="flat",
                                    font=("Segoe UI", 11, "bold"), cursor="hand2")
        self.run_button.pack(fill="x", padx=22, pady=(0, 8), ipady=8)
        self.clear_button = tk.Button(outer, text="Clear", command=self.clear,
                                      bg="white", fg="#283548", activebackground="#edf1f7",
                                      relief="solid", bd=1, font=("Segoe UI", 10, "bold"),
                                      cursor="hand2")
        self.clear_button.pack(fill="x", padx=22, pady=(0, 16), ipady=7)

        worker_box = tk.Frame(outer, bg="white")
        worker_box.pack(fill="x", padx=22, pady=(0, 12))
        self.worker_check = tk.Checkbutton(
            worker_box, text="Accept requests from the website", variable=self.worker_enabled,
            command=self._toggle_worker, bg="white", fg=FG, activebackground="white",
            font=("Segoe UI", 10), cursor="hand2", anchor="w"
        )
        self.worker_check.pack(anchor="w")
        code_row = tk.Frame(worker_box, bg="white")
        code_row.pack(fill="x", pady=(6, 0))
        tk.Label(code_row, text="Laptop access code", bg="white", fg="#4a5871",
                 font=("Segoe UI", 9)).pack(side="left")
        self.code_entry = tk.Entry(code_row, font=("Consolas", 10), relief="solid", bd=1,
                                   readonlybackground="#f7f8fa")
        self.code_entry.pack(side="left", fill="x", expand=True, padx=(10, 8), ipady=5)
        self.code_entry.insert(0, self.pair_code or "Not configured")
        self.code_entry.configure(state="readonly")
        tk.Button(code_row, text="Copy code", command=self.copy_pair_code,
                  bg="white", fg="#283548", relief="solid", bd=1,
                  font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side="right")
        self.new_code_button = tk.Button(worker_box, text="Generate new code", command=self.generate_pair_code,
                                         bg="white", fg="#283548", relief="solid", bd=1,
                                         font=("Segoe UI", 9, "bold"), cursor="hand2")
        self.new_code_button.pack(anchor="e", pady=(6, 0))

        self.status = tk.StringVar(value="")
        tk.Label(outer, textvariable=self.status, bg="white", fg="#4a5871",
                 anchor="w", font=("Segoe UI", 9), wraplength=700).pack(fill="x", padx=22, pady=(0, 12))

        row = tk.Frame(outer, bg="white")
        row.pack(fill="x", padx=22, pady=(0, 8))
        tk.Label(row, text="Transcription", bg="white", fg=FG,
                 font=("Segoe UI", 10, "bold")).pack(side="left")
        self.copy_button = tk.Button(row, text="Copy text", command=self.copy,
                                     bg="white", fg="#283548", activebackground="#edf1f7",
                                     relief="solid", bd=1, font=("Segoe UI", 9, "bold"),
                                     cursor="hand2", state="disabled")
        self.copy_button.pack(side="right")
        self.output = tk.Text(outer, height=14, wrap="word", font=("Segoe UI", 11),
                              relief="solid", bd=1, padx=12, pady=12, undo=False)
        self.output.pack(fill="both", expand=True, padx=22, pady=(0, 22))
        self.output.insert("1.0", "Your full transcription will appear here.")
        self.output.configure(fg="#737e8d", state="disabled")

    def _check_files(self):
        missing = [str(p.name) for p in (MODEL, YTDLP, WHISPER) if not p.is_file()]
        if not FFMPEG:
            missing.append("ffmpeg (install FFmpeg and add it to PATH)")
        if missing:
            self.status.set("Missing required file(s): " + ", ".join(missing))
            self.run_button.configure(state="disabled")

    def copy_pair_code(self):
        if not self.pair_code:
            self.status.set("Website connection is not configured yet.")
            return
        self.clipboard_clear()
        self.clipboard_append(self.pair_code)
        self.update()
        self.status.set("Laptop access code copied. Paste it into the website.")

    def generate_pair_code(self):
        if not self.worker_token:
            self.status.set("Website connection is not configured yet.")
            return
        self.new_code_button.configure(state="disabled")
        self.status.set("Creating and saving a new access code…")
        threading.Thread(target=self._rotate_pair_code, daemon=True).start()

    def _rotate_pair_code(self):
        new_code = secrets.token_urlsafe(24)
        temporary = WORKER_CONFIG.with_name(WORKER_CONFIG.name + ".tmp")
        old_code = self.pair_code
        try:
            config = json.loads(WORKER_CONFIG.read_text(encoding="utf-8"))
            config["pair_code"] = new_code
            temporary.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
            self._worker_request({"action": "rotate_code", "newCode": new_code})
            try:
                os.replace(temporary, WORKER_CONFIG)
            except OSError:
                # Keep the website and the laptop on the same code if local saving fails.
                if old_code:
                    self._worker_request({"action": "rotate_code", "newCode": old_code})
                raise
        except Exception as exc:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
            self.after(0, lambda message=str(exc): self._pair_code_failed(message))
            return
        self.after(0, lambda: self._pair_code_saved(new_code))

    def _pair_code_saved(self, new_code):
        self.pair_code = new_code
        self.code_entry.configure(state="normal")
        self.code_entry.delete(0, "end")
        self.code_entry.insert(0, new_code)
        self.code_entry.configure(state="readonly")
        self.new_code_button.configure(state="normal")
        self.status.set("New access code saved. Copy it to the website. The previous code no longer works.")

    def _pair_code_failed(self, message):
        self.new_code_button.configure(state="normal")
        self.status.set("Could not change the access code. The current code is still shown above.")
        messagebox.showerror("Access code unchanged", message[:300], parent=self)

    def _toggle_worker(self):
        if self.worker_enabled.get():
            if not (self.pair_code and self.worker_token):
                self.worker_enabled.set(False)
                self.status.set("Website connection is not configured yet.")
                return
            self.worker_stop.clear()
            self._worker_log("Connection started.")
            self.status.set("Connected to the website. Waiting for a request…")
            threading.Thread(target=self._website_worker, daemon=True).start()
            threading.Thread(target=self._scanner_worker, daemon=True).start()
        else:
            self.worker_stop.set()
            self._worker_log("Connection paused.")
            self.status.set("Website requests paused.")

    def _worker_log(self, message):
        try:
            if WORKER_LOG.exists() and WORKER_LOG.stat().st_size > 16000:
                WORKER_LOG.write_text("", encoding="utf-8")
            with WORKER_LOG.open("a", encoding="utf-8") as log:
                log.write(time.strftime("%Y-%m-%d %H:%M:%S ") + message + "\n")
        except OSError:
            pass

    def _worker_request(self, payload, timeout=30, endpoint=SITE_API):
        request = urllib.request.Request(
            endpoint, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), method="POST",
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + self.worker_token,
                     "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"},
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def _scanner_worker(self):
        """Poll scan jobs separately so a Light scan overlaps local transcription."""
        last_error = ""
        while not self.worker_stop.is_set():
            try:
                response = self._worker_request({"action": "claim"}, endpoint=SCAN_API)
                last_error = ""
                job = response.get("job")
                if job:
                    self.scanner_busy = True
                    self._worker_log("Received a website Instagram scan request.")
                    try:
                        if not SCANNER_DIR.is_dir():
                            raise RuntimeError("Instagram Scanner is not installed at the configured location.")
                        if str(SCANNER_DIR) not in sys.path:
                            sys.path.insert(0, str(SCANNER_DIR))
                        from website_bridge import run_website_job
                        result = run_website_job(job["kind"], job["value"])
                        metadata = result.get("scan_metadata") or {}
                        self._worker_log("Scan timing " + json.dumps({
                            "owner_resolution_ms": result.get("owner_resolution_ms"),
                            "timing_ms": metadata.get("timing_ms"),
                            "request_counts": metadata.get("request_counts"),
                        }, separators=(",", ":")))
                        self._worker_request({"action": "finish", "id": job["id"], "result": result},
                                             timeout=60, endpoint=SCAN_API)
                        self._worker_log("Website Instagram scan finished successfully.")
                    except Exception as exc:
                        self._worker_log("Website Instagram scan failed: " + type(exc).__name__ + ": " + str(exc)[:240])
                        message = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else "The laptop could not complete the Instagram scan. Please try again."
                        try:
                            self._worker_request({"action": "finish", "id": job["id"], "error": message[:400]},
                                                 timeout=30, endpoint=SCAN_API)
                        except Exception:
                            pass
                    finally:
                        self.scanner_busy = False
            except Exception as exc:
                message = type(exc).__name__ + ": " + str(exc)[:180]
                if message != last_error:
                    self._worker_log("Scanner connection retrying: " + message)
                    last_error = message
            self.worker_stop.wait(1.5)

    def _website_worker(self):
        while not self.worker_stop.is_set():
            if self.busy:
                self.worker_stop.wait(1.5)
                continue
            try:
                result = self._worker_request({"action": "claim"})
                self.worker_last_error = ""
                if not self.worker_connected_once:
                    self._worker_log("Connected to the website successfully.")
                    self.worker_connected_once = True
                job = result.get("job")
                if job:
                    media_match = re.fullmatch(
                        r"https://www\.instagram\.com/(reel|p)/([A-Za-z0-9_-]+)/?", job.get("url", ""), re.I
                    )
                    if not media_match:
                        self._worker_request({"action": "finish", "id": job.get("id", ""), "error": "Invalid Reel URL."})
                    else:
                        self._worker_log("Received a website transcription request.")
                        self.busy = True
                        self.after(0, lambda: self._set_busy(True, "Website request: transcribing on your laptop…"))
                        self._work(media_match.group(2), website_job=job["id"], media_kind=media_match.group(1).lower())
            except Exception as ex:
                message = str(ex)
                if message != self.worker_last_error:
                    self._worker_log("Connection error: " + message[:300])
                    self.worker_last_error = message
                if not self.worker_stop.is_set():
                    self.after(0, lambda message=message: self.status.set("Website connection retrying… " + message[:120]))
            self.worker_stop.wait(1.5)

    def _set_busy(self, busy, message=""):
        self.busy = busy
        self.run_button.configure(state="disabled" if busy else "normal", text="Transcribing…" if busy else "Transcribe")
        self.clear_button.configure(state="disabled" if busy else "normal")
        if message:
            self.status.set(message)

    def _set_output(self, text):
        self.output.configure(state="normal", fg=FG)
        self.output.delete("1.0", "end")
        self.output.insert("1.0", text)
        self.output.configure(state="disabled")

    def clear(self):
        if self.busy:
            return
        self.link.delete(0, "end")
        self.status.set("")
        self.link.focus_set()

    def copy(self):
        text = self.output.get("1.0", "end-1c").strip()
        if text and text != "Your full transcription will appear here.":
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update()
            self.copy_button.configure(text="Copied!")
            self.after(1500, lambda: self.copy_button.configure(text="Copy text"))

    def transcribe(self):
        if self.busy:
            return
        raw = self.link.get().strip()
        match = re.fullmatch(r"https?://(?:www\.)?instagram\.com/(reel|reels|p)/([A-Za-z0-9_-]+)/?(?:\?.*)?", raw, re.I)
        if not match:
            messagebox.showerror("Invalid Reel link", "Paste a valid public Instagram Reel link.")
            return
        self.busy = True
        self.run_button.configure(state="disabled", text="Transcribing…")
        self.clear_button.configure(state="disabled")
        self.copy_button.configure(state="disabled", text="Copy text")
        self.status.set("Downloading Reel…")
        self._set_output("Working…")
        threading.Thread(target=self._work, args=(match.group(2),),
                         kwargs={"media_kind": "p" if match.group(1).lower() == "p" else "reel"}, daemon=True).start()

    def _work(self, shortcode, website_job=None, media_kind="reel"):
        timing = {}
        started = time.perf_counter()
        try:
            stage = time.perf_counter()
            self.after(0, lambda: self.status.set("Clearing the previous temporary download…"))
            stale = cleanup_temp_files()
            timing["temporary_cleanup_before_ms"] = round((time.perf_counter() - stage) * 1000)
            if stale:
                raise RuntimeError("Could not clear these old temporary files: " + ", ".join(stale))
            self.after(0, lambda: self.status.set("Downloading Reel…"))
            stem = DOWNLOADS / shortcode
            video = stem.with_suffix(".mp4")
            wav = stem.with_suffix(".wav")
            base = stem.with_name(stem.name + "_transcript")
            txt = Path(str(base) + ".txt")
            stage = time.perf_counter()
            self._run([str(YTDLP), "--no-warnings", "--no-playlist", "-f", "bestaudio/best",
                       "--force-overwrites", "-o", str(stem) + ".%(ext)s",
                       "https://www.instagram.com/" + media_kind + "/" + shortcode + "/"], 600)
            timing["video_download_ms"] = round((time.perf_counter() - stage) * 1000)
            if not video.exists():
                candidates = list(DOWNLOADS.glob(shortcode + ".*"))
                candidates = [p for p in candidates if p.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov", ".m4a", ".mp3", ".opus", ".ogg")]
                if not candidates:
                    raise RuntimeError("The Reel downloaded in an unsupported format.")
                video = candidates[0]
            self.after(0, lambda: self.status.set("Preparing audio…"))
            stage = time.perf_counter()
            self._run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i",
                       str(video), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)], 120)
            timing["audio_extraction_ms"] = round((time.perf_counter() - stage) * 1000)
            self.after(0, lambda: self.status.set("Transcribing locally…"))
            threads = str(max(2, min(8, (os.cpu_count() or 4) - 1)))
            stage = time.perf_counter()
            inference = self._run([str(WHISPER), "-m", str(MODEL), "-f", str(wav),
                       "-otxt", "-of", str(base), "-t", threads, "-l", "en",
                       "-nt"], 1800)
            timing["whisper_process_ms"] = round((time.perf_counter() - stage) * 1000)
            for name, value in re.findall(r"whisper_print_timings:\s*(load time|total time|encode time|decode time)\s*=\s*([\d.]+) ms", inference.stderr):
                timing["model_" + name.replace(" ", "_") + "_ms"] = round(float(value))
            stage = time.perf_counter()
            if not txt.exists() or not txt.read_text(encoding="utf-8", errors="replace").strip():
                raise RuntimeError("Whisper finished but did not return any spoken text.")
            text = txt.read_text(encoding="utf-8", errors="replace").strip()
            timing["transcript_cleanup_ms"] = round((time.perf_counter() - stage) * 1000)
            if website_job:
                stage = time.perf_counter()
                self._worker_request({"action": "finish", "id": website_job, "text": text}, timeout=60)
                timing["response_delivery_ms"] = round((time.perf_counter() - stage) * 1000)
                self._worker_log("Website request finished successfully.")
            self.after(0, lambda: self._success(text))
        except Exception as ex:
            message = str(ex)
            if website_job:
                self._worker_log("Website request failed: " + message[:300])
                try:
                    self._worker_request({"action": "finish", "id": website_job, "error": message}, timeout=30)
                except Exception:
                    pass
                self.after(0, lambda: self._website_failure(message))
            else:
                self.after(0, lambda: self._failure(message))
        finally:
            stage = time.perf_counter()
            leftovers = cleanup_temp_files()
            timing["temporary_cleanup_after_ms"] = round((time.perf_counter() - stage) * 1000)
            timing["total_ms"] = round((time.perf_counter() - started) * 1000)
            timing["subprocess_launches"] = 3
            timing["model_loaded_fresh"] = True
            if website_job:
                self._worker_log("Transcription timing " + json.dumps(timing, separators=(",", ":")))
            if leftovers:
                names = ", ".join(leftovers)
                self.after(0, lambda: self.status.set("Temporary files could not be removed: " + names))

    def _run(self, args, timeout):
        result = subprocess.run(args, cwd=str(ROOT), capture_output=True, text=True,
                                errors="replace", timeout=timeout,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode:
            details = (result.stderr or result.stdout or "").strip()
            raise RuntimeError(details[-1100:] if details else "A processing step failed.")
        return result

    def _success(self, text):
        self._set_output(text)
        self.status.set("Done. The transcript is ready to copy." if not self.worker_enabled.get()
                        else "Done. Website connected; the transcript is ready to copy.")
        self.copy_button.configure(state="normal")
        self._finish()

    def _failure(self, message):
        self._set_output("Your full transcription will appear here.")
        self.output.configure(fg="#737e8d")
        self.status.set("Could not transcribe this Reel.")
        messagebox.showerror("Transcription failed", message)
        self._finish()

    def _finish(self):
        self.busy = False
        self.run_button.configure(state="normal", text="Transcribe")
        self.clear_button.configure(state="normal")

    def _website_failure(self, message):
        self._set_output("Your full transcription will appear here.")
        self.output.configure(fg="#737e8d")
        self.status.set("A website request failed: " + message[:240])
        self._finish()

if __name__ == "__main__":
    App().mainloop()

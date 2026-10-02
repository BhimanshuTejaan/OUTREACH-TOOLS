"""The existing yt-dlp -> FFmpeg -> Whisper pipeline, with portable paths.

The scanner functions are vendored unchanged except resource/output path adapters.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time
from app_paths import DATA, MODEL, RESOURCES, configure_browser

MEDIA_URL = re.compile(r"https://www\.instagram\.com/(reel|p)/[A-Za-z0-9_-]+/", re.I)

class LocalServices:
    def __init__(self, log):
        self.log = log
        self.children = set()
        self.lock = threading.Lock()

    def prepare(self, progress):
        configure_browser()
        for path in (RESOURCES / "media/yt-dlp.exe", RESOURCES / "media/ffmpeg.exe", RESOURCES / "whisper/whisper-cli.exe"):
            if not path.is_file(): raise RuntimeError("An included component is missing. Please reinstall Outreach Machine.")
        if not MODEL.exists():
            source = RESOURCES / "ggml-small.en.bin"
            if not source.is_file(): raise RuntimeError("The transcription model is missing. Please reinstall Outreach Machine.")
            temporary = MODEL.with_suffix(".tmp")
            total = source.stat().st_size
            with source.open("rb") as incoming, temporary.open("wb") as outgoing:
                copied = 0
                while chunk := incoming.read(4 * 1024 * 1024):
                    outgoing.write(chunk); copied += len(chunk)
                    progress(f"Preparing model: {copied//1_000_000} / {total//1_000_000} MB ({copied*100//total}%)")
            os.replace(temporary, MODEL)
        if MODEL.stat().st_size != 487614201:
            raise RuntimeError("The transcription model is incomplete. Please reinstall Outreach Machine.")

    def run(self, arguments, timeout):
        child = subprocess.Popen(arguments, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 text=True, errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
        with self.lock: self.children.add(child)
        try:
            stdout, stderr = child.communicate(timeout=timeout)
            if child.returncode: raise RuntimeError("A local processing step failed. Please retry or open the logs.")
            return stdout, stderr
        finally:
            if child.poll() is None: child.kill(); child.wait()
            with self.lock: self.children.discard(child)

    def stop(self):
        with self.lock:
            for child in list(self.children):
                if child.poll() is None: child.kill()

    def transcribe(self, url):
        if not isinstance(url, str) or not MEDIA_URL.fullmatch(url): raise ValueError("Unsupported Instagram media URL.")
        started = time.perf_counter(); stages = {}
        with tempfile.TemporaryDirectory(prefix="transcribe-", dir=DATA / "tmp") as directory:
            directory = Path(directory); stem = directory / "media"
            stage = time.perf_counter()
            self.run([str(RESOURCES / "media/yt-dlp.exe"), "--no-warnings", "--no-playlist", "-f", "bestaudio/best",
                      "--ffmpeg-location", str(RESOURCES / "media"), "--force-overwrites", "-o", str(stem)+".%(ext)s", url], 600)
            stages["download_ms"] = round((time.perf_counter()-stage)*1000)
            files = [path for path in directory.iterdir() if path.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov", ".m4a", ".mp3", ".opus", ".ogg")]
            if not files: raise RuntimeError("Instagram returned no supported audio or video.")
            wav = directory / "audio.wav"; stage = time.perf_counter()
            self.run([str(RESOURCES / "media/ffmpeg.exe"), "-hide_banner", "-loglevel", "error", "-y", "-i", str(files[0]),
                      "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)], 120)
            stages["audio_ms"] = round((time.perf_counter()-stage)*1000)
            base = directory / "transcript"; stage = time.perf_counter()
            self.run([str(RESOURCES / "whisper/whisper-cli.exe"), "-m", str(MODEL), "-f", str(wav), "-otxt", "-of", str(base),
                      "-t", str(max(2, min(8, (os.cpu_count() or 4)-1))), "-l", "en", "-nt"], 1800)
            stages["whisper_ms"] = round((time.perf_counter()-stage)*1000)
            text = base.with_suffix(".txt").read_text(encoding="utf-8", errors="replace").strip()
            if not text: raise RuntimeError("No spoken text was returned.")
        stages["total_ms"] = round((time.perf_counter()-started)*1000)
        self.log.info("Transcription timing %s", stages)
        return text

    def scan(self, kind, value):
        if kind not in ("profile", "outreach") or not isinstance(value, str) or len(value) > 2048:
            raise ValueError("Unsupported scan request.")
        from website_bridge import run_website_job
        return run_website_job(kind, value)

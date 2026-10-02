import json
import threading
import uuid
from pathlib import Path
import requests
from app_paths import DATA, SITE, VERSION
from device_state import new_code, read_private, write_private

class DeviceClient:
    def __init__(self, state, services, status, log):
        self.state = state; self.services = services; self.status = status; self.log = log
        self.stop_event = threading.Event(); self.lock = threading.Lock()
        self.connected = False; self.busy = {"transcribe": False, "scan": False}
        self.threads = []

    def request(self, path, payload, timeout=20):
        identity = self.state.value
        response = requests.post(SITE + path, json=payload, timeout=timeout, headers={
            "Authorization": "Bearer " + identity["device_id"] + "." + identity["device_token"],
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OutreachMachine/" + VERSION,
        })
        if not response.ok:
            error = requests.HTTPError("Website request failed (HTTP %s)." % response.status_code)
            error.response = response; raise error
        return response.json()

    def register(self):
        self.request("/api/devices", {"action": "register", **{key: self.state.value[key] for key in
                     ("device_id", "device_token", "access_code", "app_version")}})
        self.state.value["registered"] = True; self.state.save()
        if self.state.value.get("pending_code"): self.commit_rotation(self.state.value["pending_code"])

    def start(self):
        for function in (self.heartbeat, lambda: self.worker("transcribe"), lambda: self.worker("scan")):
            thread = threading.Thread(target=function, daemon=True); self.threads.append(thread); thread.start()

    def heartbeat(self):
        pause = 1
        while not self.stop_event.is_set():
            try:
                if not self.state.value.get("registered"): self.register()
                if self.state.value.get("pending_code"): self.commit_rotation(self.state.value["pending_code"])
                self.request("/api/devices", {"action": "heartbeat", "ready": True})
                self.connected = True; self.status("connection", "Connected")
                self.flush_outbox(); pause = 10
            except Exception as error:
                self.connected = False; self.status("connection", "Disconnected — reconnecting…")
                if isinstance(error, requests.HTTPError) and error.response is not None and error.response.status_code == 401:
                    self.state.value["registered"] = False; self.state.save()
                self.log.warning("Connection retry: %s", type(error).__name__)
                pause = min(pause * 2, 15)
            self.stop_event.wait(pause)

    def commit_rotation(self, code):
        self.request("/api/devices", {"action": "rotate_code", "access_code": code})
        with self.lock:
            self.state.value["access_code"] = code
            self.state.value.pop("pending_code", None); self.state.save()
        self.status("code", code)

    def rotate(self):
        if not self.connected: raise RuntimeError("Connect to the website before generating a new code.")
        with self.lock:
            code = self.state.value.get("pending_code") or new_code()
            self.state.value["pending_code"] = code; self.state.save()
        self.commit_rotation(code)

    def finish(self, payload):
        path = DATA / "outbox" / (payload["id"] + ".dat")
        write_private(path, payload)
        self.flush_outbox()

    def flush_outbox(self):
        # Two job branches may finish together; one sender owns the encrypted outbox.
        with self.lock:
            for path in (DATA / "outbox").glob("*.dat"):
                try:
                    payload = read_private(path)
                    self.request("/api/device-worker", payload, timeout=30)
                    path.unlink()
                except requests.HTTPError as error:
                    if error.response is not None and error.response.status_code == 409: path.unlink()
                    else: raise

    def worker(self, channel):
        while not self.stop_event.is_set():
            if not self.connected:
                self.stop_event.wait(1); continue
            try:
                job = self.request("/api/device-worker", {"action": "claim", "channel": channel}).get("job")
                if job:
                    uuid.UUID(job.get("id", ""))
                    self.busy[channel] = True; self.status(channel, "Working…")
                    payload = {"action": "finish", "channel": channel, "id": job["id"]}
                    try:
                        if channel == "transcribe": payload["text"] = self.services.transcribe(job.get("url"))
                        else: payload["result"] = self.services.scan(job.get("kind"), job.get("value"))
                    except Exception as error:
                        self.log.error("%s failed: %s", channel, type(error).__name__)
                        payload["error"] = str(error)[:400] if isinstance(error, (ValueError, RuntimeError)) else "Local processing failed. Please retry."
                    if not self.stop_event.is_set(): self.finish(payload)
                    self.busy[channel] = False; self.status(channel, "Ready")
            except Exception as error:
                self.log.warning("%s connection retry: %s", channel, type(error).__name__)
                self.stop_event.wait(3)
            finally:
                if self.busy[channel]:
                    self.busy[channel] = False
                    self.status(channel, "Ready")
            self.stop_event.wait(1.5)

    def stop(self):
        self.stop_event.set(); self.services.stop()
        try: self.request("/api/devices", {"action": "disconnect"}, timeout=3)
        except Exception: pass

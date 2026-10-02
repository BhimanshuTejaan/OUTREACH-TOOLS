"""Random device identity; secrets protected for the current Windows user with DPAPI."""
import base64
import ctypes
from ctypes import wintypes
import json
import os
import secrets
import uuid
from pathlib import Path
from app_paths import DATA, VERSION

class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]

def protect(data: bytes, decrypt=False) -> bytes:
    buffer = ctypes.create_string_buffer(data)
    incoming = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    outgoing = Blob()
    function = ctypes.windll.crypt32.CryptUnprotectData if decrypt else ctypes.windll.crypt32.CryptProtectData
    function.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    ctypes.windll.kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    if not function(ctypes.byref(incoming), None, None, None, None, 1, ctypes.byref(outgoing)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(outgoing.data, outgoing.size)
    finally:
        ctypes.windll.kernel32.LocalFree(outgoing.data)

def new_code():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    raw = "".join(secrets.choice(alphabet) for _ in range(20))
    return "-".join(raw[index:index+4] for index in range(0, 20, 4))

def write_private(path: Path, value):
    encrypted = protect(json.dumps(value).encode("utf-8"))
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(encrypted)
    os.replace(temporary, path)

def read_private(path: Path):
    return json.loads(protect(path.read_bytes(), decrypt=True))

class DeviceState:
    def __init__(self):
        self.path = DATA / "device.dat"
        if self.path.exists():
            try:
                self.value = read_private(self.path)
            except Exception:
                raise RuntimeError("This device's saved identity cannot be opened. Restore the original Windows user or contact support.") from None
        else:
            self.value = {"device_id": str(uuid.uuid4()), "device_token": secrets.token_urlsafe(32),
                          "access_code": new_code(), "registered": False, "app_version": VERSION}
            self.save()
        self.value["app_version"] = VERSION

    def save(self):
        write_private(self.path, self.value)

    @property
    def code(self): return self.value["access_code"]

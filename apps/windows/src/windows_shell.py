import ctypes
from ctypes import wintypes
import hashlib
from pathlib import Path
import sys
import winreg
from app_paths import DATA

kernel = ctypes.windll.kernel32
kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel.CreateMutexW.restype = wintypes.HANDLE
kernel.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
kernel.CreateEventW.restype = wintypes.HANDLE
kernel.SetEvent.argtypes = [wintypes.HANDLE]
kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
kernel.CreateJobObjectW.restype = wintypes.HANDLE
kernel.GetCurrentProcess.restype = wintypes.HANDLE
kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
kernel.CloseHandle.argtypes = [wintypes.HANDLE]

def executable_command(background=False):
    if getattr(sys, "frozen", False): command = '"' + sys.executable + '"'
    else: command = '"' + sys.executable + '" "' + str(Path(__file__).with_name("main.py")) + '"'
    return command + (" --background" if background else "")

def startup_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
            winreg.QueryValueEx(key, "OutreachMachine")
        return True
    except FileNotFoundError: return False

def set_startup(enabled):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
        if enabled: winreg.SetValueEx(key, "OutreachMachine", 0, winreg.REG_SZ, executable_command(True))
        else:
            try: winreg.DeleteValue(key, "OutreachMachine")
            except FileNotFoundError: pass

class Instance:
    def __init__(self):
        kernel = ctypes.windll.kernel32
        kernel.CreateMutexW.restype = wintypes.HANDLE
        kernel.CreateEventW.restype = wintypes.HANDLE
        prefix = "Local\\OutreachMachine-" + hashlib.sha256(str(DATA).lower().encode()).hexdigest()[:24]
        self.mutex = kernel.CreateMutexW(None, False, prefix)
        self.already_running = kernel.GetLastError() == 183
        self.show = kernel.CreateEventW(None, False, False, prefix + "-show")
        self.quit = kernel.CreateEventW(None, False, False, prefix + "-quit")
    def signal(self, quit=False): ctypes.windll.kernel32.SetEvent(self.quit if quit else self.show)
    def poll(self, event): return ctypes.windll.kernel32.WaitForSingleObject(event, 0) == 0

def bind_process_tree():
    """Windows closes the app's browser and media children when this process exits."""
    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]
    class IO(ctypes.Structure): _fields_ = [(name, ctypes.c_uint64) for name in ("r", "w", "o", "rb", "wb", "ob")]
    class Extended(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]
    kernel = ctypes.windll.kernel32
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    handle = kernel.CreateJobObjectW(None, None)
    information = Extended(); information.BasicLimitInformation.LimitFlags = 0x2000
    if not kernel.SetInformationJobObject(handle, 9, ctypes.byref(information), ctypes.sizeof(information)) or not kernel.AssignProcessToJobObject(handle, kernel.GetCurrentProcess()):
        raise ctypes.WinError()
    return handle

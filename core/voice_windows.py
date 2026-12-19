"""Windows-only voice actions. Core Audio endpoint volume uses the system scalar."""
import ctypes as c
import os
import subprocess
import threading
import uuid

from core.config import TEST_MODE
from core.input_protocol import InputError

_speaking = threading.Lock()
_volume = threading.Lock()


def speak(message):
    """Speak plain text via the installed Windows voice. Never queue overlapping replies."""
    if TEST_MODE or not _speaking.acquire(False):
        return
    try:
        exe = os.path.join(os.environ["SystemRoot"], "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
        subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command",
                        "Add-Type -AssemblyName System.Speech; "
                        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                        "$s.Speak([Environment]::GetEnvironmentVariable('MOM_REPLY'))"],
                       env={**os.environ, "MOM_REPLY": message[:130].replace("\0","")},
                       timeout=15, creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, check=True)
    except (OSError, subprocess.SubprocessError):
        return
    finally:
        _speaking.release()


def volume(action, amount=10):
    if TEST_MODE:
        return "Volume " + action
    with _volume:
        try:
            return _endpoint(action, amount)
        except OSError as exc:
            raise InputError("audio", "Check the Windows audio output.") from exc


def _endpoint(action, amount):
    def guid(value):
        return c.create_string_buffer(uuid.UUID(value).bytes_le)

    def call(obj, index, types=(), *args):
        # IUnknown-derived interface slots, HRESULT checked before using outputs.
        table = c.cast(obj, c.POINTER(c.POINTER(c.c_void_p))).contents
        fn = c.WINFUNCTYPE(c.c_long, c.c_void_p, *types)(table[index])
        if fn(obj, *args) < 0:
            raise OSError("Core Audio call failed")

    ole = c.OleDLL("ole32")
    ole.CoInitializeEx(None, 0)
    devices, endpoint, audio = c.c_void_p(), c.c_void_p(), c.c_void_p()
    ptr = c.c_void_p
    try:
        ole.CoCreateInstance(guid("bcde0395-e52f-467c-8e3d-c4579291692e"), None, 1,
                             guid("a95664d2-9614-4f35-a746-de8db63617e6"), c.byref(devices))
        call(devices, 4, (c.c_int,c.c_int,ptr), 0, 1, c.byref(endpoint))
        call(endpoint, 3, (ptr,c.c_int,ptr,ptr), guid("5cdf2c82-841e-4546-9722-0cf74078229a"),
             23, None, c.byref(audio))
        if action in {"mute","unmute"}:
            call(audio,14,(c.c_int,ptr),int(action=="mute"),None)
            return "Muted" if action=="mute" else "Unmuted"
        level = c.c_float()
        call(audio,9,(ptr,),c.byref(level))
        if action=="read":
            return f"Volume {round(level.value*100)}%"
        target = amount if action=="set" else round(level.value*100) + (amount if action=="up" else -amount)
        call(audio,7,(c.c_float,ptr),max(0,min(100,target))/100,None)
        call(audio,9,(ptr,),c.byref(level))
        return f"Volume {round(level.value*100)}%"
    finally:
        for obj in (audio,endpoint,devices):
            if obj:
                call(obj,2)
        c.windll.ole32.CoUninitialize()

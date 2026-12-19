"""
core/win32_input.py — Low-Level Windows Input Simulation & Power Controls
Responsibilities: Virtual keystroke injection, text typing via SendInput, cursor parking, and display standby.
"""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from core.config import VK_MAP, TEST_MODE

__all__ = [
    "user32",
    "powrprof",
    "KEYEVENTF_KEYUP",
    "KEYEVENTF_UNICODE",
    "INPUT_KEYBOARD",
    "MOUSEEVENTF_MOVE",
    "MOUSEEVENTF_LEFTDOWN",
    "MOUSEEVENTF_LEFTUP",
    "MOUSEEVENTF_RIGHTDOWN",
    "MOUSEEVENTF_RIGHTUP",
    "MOUSEEVENTF_WHEEL",
    "KEYBDINPUT",
    "INPUT",
    "press_vk",
    "combo",
    "send_unicode_text",
    "park_cursor",
    "handle_volume",
    "handle_power",
]

user32 = ctypes.WinDLL("user32", use_last_error=True)
powrprof = ctypes.WinDLL("powrprof", use_last_error=True)
user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))

KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
INPUT_KEYBOARD = 1
LIVE_POINTER_MARKER = 0x4D4F4D54
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_WHEEL = 0x0800


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG), ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
    ]


class INPUT(ctypes.Structure):
    class _INPUT(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]
    _anonymous_ = ("_input",)
    _fields_ = [("type", wintypes.DWORD), ("_input", _INPUT)]


user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))

BUTTONS = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040)}
EXTENDED_KEYS = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B, 0xA3, 0xA5, 0xA6}


def inject(*events):
    if not events:
        return
    array = (INPUT * len(events))(*events)
    ctypes.set_last_error(0)
    inserted = user32.SendInput(len(events), array, ctypes.sizeof(INPUT))
    if inserted != len(events):
        raise OSError(ctypes.get_last_error(), f"Windows accepted {inserted} of {len(events)} input events")


def key_event(vk, down, *, scan=0, unicode=False):
    event = INPUT(type=INPUT_KEYBOARD)
    flags = KEYEVENTF_UNICODE if unicode else int(vk in EXTENDED_KEYS)
    event.ki = KEYBDINPUT(vk, scan, flags | (0 if down else KEYEVENTF_KEYUP), 0, 0)
    return event


def mouse_event(flags, x=0, y=0, data=0):
    event = INPUT(type=0)
    event.mi = MOUSEINPUT(x, y, data & 0xFFFFFFFF, flags, 0, 0)
    return event


def press_vk(vk_code):
    combo([vk_code])


def combo(vk_list):
    try:
        inject(*(key_event(vk, True) for vk in vk_list),
               *(key_event(vk, False) for vk in reversed(vk_list)))
    except OSError:
        inject(*(key_event(vk, False) for vk in reversed(vk_list)))
        raise


def unicode_units(text):
    encoded = text.encode("utf-16-le")
    return [int.from_bytes(encoded[i:i + 2], "little") for i in range(0, len(encoded), 2)]


def send_unicode_text(text):
    inject(*(key_event(0, down, scan=unit, unicode=True)
             for unit in unicode_units(text) for down in (True, False)))


def foreground_pid():
    window = user32.GetForegroundWindow()
    pid = wintypes.DWORD()
    if window:
        user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
    return pid.value


def virtual_bounds():
    return tuple(user32.GetSystemMetrics(metric) for metric in (76, 77, 78, 79))


def cursor_position():
    point = wintypes.POINT()
    if not user32.GetPhysicalCursorPos(ctypes.byref(point)):
        raise OSError("Windows cursor is unavailable")
    return point.x, point.y


user32.WindowFromPoint.argtypes = (wintypes.POINT,)
user32.WindowFromPoint.restype = wintypes.HWND
user32.MonitorFromWindow.argtypes = (wintypes.HWND, wintypes.DWORD)
user32.MonitorFromWindow.restype = wintypes.HMONITOR
user32.MonitorFromPoint.argtypes = (wintypes.POINT, wintypes.DWORD)
user32.MonitorFromPoint.restype = wintypes.HMONITOR


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


user32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.POINTER(MONITORINFO))


def cursor_window_pid():
    window = user32.WindowFromPoint(wintypes.POINT(*cursor_position()))
    pid = wintypes.DWORD()
    if window:
        user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
    return pid.value


def cursor_monitor_bounds():
    monitor = user32.MonitorFromPoint(wintypes.POINT(*cursor_position()), 2)
    info = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        raise OSError("Windows monitor is unavailable")
    rect = info.rcMonitor
    return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = MONITORINFO._fields_ + [("device", wintypes.WCHAR * 32)]


class DISPLAY_DEVICEW(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("device", wintypes.WCHAR * 32),
                ("name", wintypes.WCHAR * 128), ("flags", wintypes.DWORD),
                ("device_id", wintypes.WCHAR * 128), ("registry_key", wintypes.WCHAR * 128)]


MONITOR_CALLBACK = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                       ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
user32.EnumDisplayMonitors.argtypes = (wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                                      MONITOR_CALLBACK, wintypes.LPARAM)
user32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.c_void_p)
user32.EnumDisplayDevicesW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD,
                                      ctypes.POINTER(DISPLAY_DEVICEW), wintypes.DWORD)


@dataclass(frozen=True)
class Display:
    # windows-capture 2.0.1 indexes the same unfiltered EnumDisplayMonitors list.
    index: int
    handle: int
    device: str
    name: str
    bounds: tuple[int, int, int, int]
    primary: bool

    def client_info(self):
        return {"device": self.device, "name": self.name, "width": self.bounds[2],
                "height": self.bounds[3], "primary": self.primary}


def displays():
    """Enumerate physical-pixel monitor rectangles in WGC binding order."""
    found = []

    @MONITOR_CALLBACK
    def append(handle, _dc, _rect, _param):
        info = MONITORINFOEXW(cbSize=ctypes.sizeof(MONITORINFOEXW))
        if not user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            return False
        output = DISPLAY_DEVICEW(cb=ctypes.sizeof(DISPLAY_DEVICEW))
        if user32.EnumDisplayDevicesW(info.device, 0, ctypes.byref(output), 0):
            name = output.name.strip()
        else:
            name = ""
        rect = info.rcMonitor
        bounds = (rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)
        found.append(Display(len(found) + 1, handle, info.device, name or info.device,
                             bounds, bool(info.dwFlags & 1)))
        return True

    if not user32.EnumDisplayMonitors(None, None, append, 0):
        raise OSError("Windows display enumeration failed")
    return found


def display_unchanged(display):
    return display in displays()


def absolute_mouse_event(x, y):
    left, top, width, height = virtual_bounds()
    if min(width, height) <= 0:
        raise OSError("Windows virtual desktop is unavailable")
    x = min(max(x - left, 0), width - 1)
    y = min(max(y - top, 0), height - 1)
    # Aim at the center of each physical pixel in the normalized Win32 range.
    return mouse_event(0xC001, ((2 * x + 1) * 32768) // width,
                       ((2 * y + 1) * 32768) // height)


def move_physical(x, y):
    inject(absolute_mouse_event(x, y))


def park_cursor():
    """Move cursor off-screen to (9999, 9999) to keep the TV display clean."""
    try:
        user32.SetCursorPos(9999, 9999)
    except Exception as e:
        print(f"[-] Failed to park cursor: {e}")


def handle_volume(action: str):
    """Handle volume commands (up, down, mute)."""
    act = action.lower()
    if act in ("up", "volume_up"):
        press_vk(VK_MAP["volume_up"])
    elif act in ("down", "volume_down"):
        press_vk(VK_MAP["volume_down"])
    elif act in ("mute", "toggle_mute", "volume_mute"):
        press_vk(VK_MAP["volume_mute"])


def handle_power(action: str):
    """Handle power and display standby states."""
    act = action.lower()

    if act in {"shutdown", "restart"}:
        if TEST_MODE:
            return
        import subprocess
        import os
        executable = os.path.join(os.environ["SystemRoot"], "System32", "shutdown.exe")
        # Zero timeout avoids implicit force-close. Windows can still block on unsaved work.
        result = subprocess.run([executable, "/r" if act == "restart" else "/s", "/t", "0"], creationflags=subprocess.CREATE_NO_WINDOW,
                                capture_output=True, timeout=8)
        if result.returncode:
            raise OSError("Windows rejected shutdown")
    elif act in ("sleep", "standby"):
        print("💤 Triggering Windows Sleep/Standby...")
        if TEST_MODE:
            print("  [TEST MODE] Sleep action simulated (bypassing hardware sleep for automated test)")
            return
        if powrprof and hasattr(powrprof, "SetSuspendState"):
            if not powrprof.SetSuspendState(False, False, False):
                raise OSError("Windows rejected the sleep request")
        else:
            raise OSError("Windows sleep is unavailable")
    elif act in ("screen_off", "display_off", "blank"):
        print("🖥️ Turning off display...")
        if TEST_MODE:
            print("  [TEST MODE] Display off simulated (bypassing display blanking for automated test)")
            return
        # HWND_BROADCAST=0xFFFF, WM_SYSCOMMAND=0x0112, SC_MONITORPOWER=0xF170, 2=Turn Off
        user32.SendMessageW(0xFFFF, 0x0112, 0xF170, 2)
    elif act in ("wake", "screen_on", "display_on"):
        print("☀️ Waking screen...")
        # -1 = Turn On
        user32.SendMessageW(0xFFFF, 0x0112, 0xF170, -1)
        # Nudge mouse slightly to notify Windows power manager
        inject(mouse_event(MOUSEEVENTF_MOVE, 0, 1), mouse_event(MOUSEEVENTF_MOVE, 0, -1))

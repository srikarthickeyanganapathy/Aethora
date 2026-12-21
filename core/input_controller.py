"""Select one input backend and own all remotely held Win32 state."""

import asyncio
import logging
from dataclasses import dataclass, field

from core import win32_input as native
from core.cdp_bridge import CDPError, cdp_bridge
from core.config import LIVE_MEASURE, VK_MAP
from core.input_protocol import InputError, apply_fraction, choice, map_display, number, string
from core.kiosk_supervisor import kiosk_supervisor

LOG = logging.getLogger(__name__)
KEYS = {
    **VK_MAP, "win": 0x5B, "browser_back": 0xA6, "media_previous": 0xB1, "media_next": 0xB0,
    "shift": 0x10, "ctrl": 0x11, "alt": 0x12,
    **{chr(vk).lower(): vk for vk in range(0x41, 0x5B)},
    **{chr(vk): vk for vk in range(0x30, 0x3A)},
    **{f"f{index}": 0x6F + index for index in range(1, 13)},
    "shiftleft": 0xA0, "shiftright": 0xA1, "controlleft": 0xA2, "controlright": 0xA3,
    "altleft": 0xA4, "altright": 0xA5, "insert": 0x2D, "capslock": 0x14,
    "minus": 0xBD, "equal": 0xBB, "bracketleft": 0xDB, "bracketright": 0xDD,
    "backslash": 0xDC, "semicolon": 0xBA, "quote": 0xDE, "backquote": 0xC0,
    "comma": 0xBC, "period": 0xBE, "slash": 0xBF,

}
BROWSER_ACTIONS = set(VK_MAP) | {
    "back", "fullscreen", "rewind", "forward", "rewind10", "forward10",
    "playpause", "reload", "refresh", "zoomin", "zoomout", "speed_up",
    "speed_down", "subtitles",
}
INPUT_COMMANDS = {
    "mode", "release_all", "mouse_move", "mouse_absolute", "mouse_center", "mouse_button",
    "mouse_click", "mouse_scroll", "key", "combo", "text", "volume", "power",
}


@dataclass(eq=False)
class RemoteInput:
    desktop_allowed: bool
    mode: str = "remote"
    held: dict = field(default_factory=dict)
    move_fraction: tuple = (0.0, 0.0)
    wheel_fraction: tuple = (0.0, 0.0)
    target_pid: int = 0


class InputController:
    def __init__(self):
        self.owner = None
        self.active = set()
        self.browser_lock = asyncio.Lock()

    def release(self, remote):
        if not remote.held:
            return
        try:
            native.inject(*reversed(remote.held.values()))
        except OSError:
            LOG.warning("Could not release remote input on the current Windows desktop")
            return
        remote.held.clear()
        remote.target_pid = 0
        if self.owner is remote:
            self.owner = None

    def _check_foreground(self, remote, pointer=False):
        pid = native.foreground_pid()
        process = kiosk_supervisor.process
        if not pid or (remote.mode != "desktop" and (process is None or pid != process.pid)):
            self.release(remote)
            raise InputError("focus_required", "Bring the Aethora browser to the foreground")
        if remote.held and remote.target_pid != pid:
            self.release(remote)
            raise InputError("focus_changed", "The foreground application changed")
        if pointer and remote.mode != "desktop" and native.cursor_window_pid() != pid:
            raise InputError("focus_required", "Move the cursor onto the Aethora browser")
        return pid

    def _hold(self, remote, control, action, down, up):
        if action == "up":
            if control in remote.held:
                native.inject(up)
                remote.held.pop(control)
                if not remote.held:
                    self.owner = None
                    remote.target_pid = 0
            return
        pid = self._check_foreground(remote, pointer=control[0] == "button")
        if control not in remote.held:
            self.owner = remote
            remote.target_pid = pid
            remote.held[control] = up
            try:
                native.inject(down)
            except OSError:
                self.release(remote)
                raise

    def _mouse(self, remote, cmd, data):
        if remote.mode == "remote":
            raise InputError("wrong_mode", "Select Trackpad or Desktop mode")
        if cmd == "mouse_button":
            button = choice(data, "button", native.BUTTONS)
            action = choice(data, "action", {"down", "up"})
            down, up = (native.mouse_event(flag) for flag in native.BUTTONS[button])
            self._hold(remote, ("button", button), action, down, up)
            return

        self._check_foreground(remote, pointer=cmd in {"mouse_scroll", "mouse_click"})
        if cmd == "mouse_click":
            button = choice(data, "button", native.BUTTONS, "left")
            count = number(data, "count", 1, 2, 1)
            if type(count) is not int or ("button", button) in remote.held:
                raise InputError("invalid_payload", "Invalid click count or button already held")
            down, up = (native.mouse_event(flag) for flag in native.BUTTONS[button])
            try:
                native.inject(*((down, up) * count))
            except OSError:
                native.inject(up)
                raise
        elif cmd == "mouse_scroll":
            dx = number(data, "dx", -4096, 4096, 0)
            dy = number(data, "dy", -4096, 4096, 0)
            x, rx = apply_fraction(dx, remote.wheel_fraction[0])
            y, ry = apply_fraction(dy, remote.wheel_fraction[1])
            events = []
            if x:
                events.append(native.mouse_event(0x1000, data=x))
            if y:
                events.append(native.mouse_event(0x0800, data=-y))
            native.inject(*events)
            remote.wheel_fraction = (rx, ry)
        elif cmd == "mouse_move":
            dx = number(data, "dx", -8192, 8192, 0)
            dy = number(data, "dy", -8192, 8192, 0)
            x, rx = apply_fraction(dx, remote.move_fraction[0])
            y, ry = apply_fraction(dy, remote.move_fraction[1])
            if x or y:
                left, top = native.cursor_position()
                native.move_physical(left + x, top + y)
            remote.move_fraction = (rx, ry)
        elif cmd == "mouse_absolute":
            if remote.mode != "desktop":
                raise InputError("wrong_mode", "Absolute desktop coordinates require Desktop mode")
            x = number(data, "x", 0, 1)
            y = number(data, "y", 0, 1)
            native.move_physical(*map_display(x, y, native.virtual_bounds()))
            remote.move_fraction = (0.0, 0.0)
        elif cmd == "mouse_center":
            native.move_physical(*map_display(0.5, 0.5, native.cursor_monitor_bounds()))
            remote.move_fraction = (0.0, 0.0)

    def _check_owner(self, remote):
        if self.owner and self.owner is not remote and self.owner not in self.active:
            self.release(self.owner)
        if self.owner and self.owner is not remote:
            raise InputError("input_busy", "Another remote is holding input")

    def _live_window(self, remote, display):
        if remote.mode != "live" or not remote.desktop_allowed:
            raise InputError("wrong_mode", "Start an approved Live Screen session")
        self._check_owner(remote)
        window = native.user32.GetForegroundWindow()
        if remote.held or not window or not native.display_unchanged(display) or (
                native.user32.MonitorFromWindow(window, 0) != display.handle):
            raise InputError("focus_required", "Tap the window on this display first")

    async def live_action(self, remote, display, data):
        shortcuts = {"desktop": ("win", "d"), "files": ("win", "e"), "switch": ("alt", "tab")}
        media = {"play", "pause", "fullscreen", "subtitles", "rewind", "forward"}
        action = choice(data, "action", set(shortcuts) | media | {"scroll_down", "scroll_up"})
        self._live_window(remote, display)
        if action in shortcuts:
            native.combo([KEYS[key] for key in shortcuts[action]])
        elif action in media:
            async with self.browser_lock:
                self._live_window(remote, display)
                self._check_foreground(remote)
                await cdp_bridge.dispatch_key(action)
            return {"method":"browser"}
        else:
            native.press_vk(0x21 if action == "scroll_up" else 0x22)
        return {"method":"native"}

    def live_back(self, remote, display):
        self._live_window(remote, display)
        native.press_vk(0xA6)  # VK_BROWSER_BACK
        return {"method": "native"}

    def live_pointer(self, remote, display, data):
        """Apply a video-relative pointer operation to the capture-bound monitor."""
        if remote.mode != "live" or not remote.desktop_allowed:
            raise InputError("wrong_mode", "Start an approved Live Screen session")
        self._check_owner(remote)
        action = choice(data, "action", {"tap", "down", "move", "up", "scroll", "cancel"})
        if action == "cancel":
            self.release(remote)
            return {"method": "native"}
        try:
            if not native.display_unchanged(display):
                self.release(remote)
                raise InputError("display_changed", "The captured display layout changed")

            control = ("button", "left")
            held = control in remote.held
            if action in {"move", "up"} and not held:
                raise InputError("invalid_state", "The Live Screen drag has ended")
            if held and action in {"down", "tap", "scroll"}:
                raise InputError("invalid_state", "Finish the Live Screen drag first")

            x, y = (number(data, axis, 0, 1) for axis in ("x", "y"))
            events = [native.absolute_mouse_event(*map_display(x, y, display.bounds))]
            down, up = (native.mouse_event(flag) for flag in native.BUTTONS["left"])
            if action in {"down", "tap"}:
                events.append(down)
                self.owner = remote
                remote.held[control] = up
                # The validated monitor is the boundary, even if the click focuses a different window.
                remote.target_pid = 0
            if action in {"up", "tap"}:
                events.append(up)
            if action == "scroll":
                dx, dy = (round(number(data, axis, -1200, 1200, 0)) for axis in ("dx", "dy"))
                if dx:
                    events.append(native.mouse_event(0x1000, data=dx))
                if dy:
                    events.append(native.mouse_event(0x0800, data=-dy))
            if LIVE_MEASURE:
                up.mi.dwExtraInfo = native.LIVE_POINTER_MARKER
                for event in events:
                    event.mi.dwExtraInfo = native.LIVE_POINTER_MARKER
            native.inject(*events)
            if action in {"up", "tap"}:
                remote.held.pop(control)
                self.owner = None
        except OSError as error:
            self.release(remote)
            raise InputError("windows_error", "Windows could not inject Live Screen input") from error
        return {"method": "native"}

    async def execute(self, remote, cmd, data):
        try:
            return await self._execute(remote, cmd, data)
        except CDPError as error:
            raise InputError("browser_error", str(error)) from error
        except OSError as error:
            raise InputError("windows_error", "Windows could not inject input") from error

    async def _execute(self, remote, cmd, data):
        if cmd in {"mode", "release_all"}:
            mode = choice(data, "mode", {"remote", "trackpad", "desktop", "live"}) if cmd == "mode" else remote.mode
            if mode in {"desktop", "live"} and not remote.desktop_allowed:
                raise InputError("permission_denied", "Desktop control requires host approval")
            self.release(remote)
            if remote.held:
                raise InputError("release_failed", "Windows has not released held input")
            remote.mode = mode
            remote.move_fraction = remote.wheel_fraction = (0.0, 0.0)
            return {"mode": mode}

        self._check_owner(remote)
        if remote.mode == "live" and cmd != "volume":
            raise InputError("wrong_mode", "Use the Live Screen touch controls or switch modes")

        if cmd.startswith("mouse_"):
            try:
                self._mouse(remote, cmd, data)
            except InputError as error:
                if cmd != "mouse_scroll" or remote.mode != "trackpad" or error.code != "focus_required":
                    raise
                dx, dy = (number(data, axis, -4096, 4096, 0) for axis in ("dx", "dy"))
                async with self.browser_lock:
                    await cdp_bridge.scroll_page(dx, dy)
                return {"method": "browser"}
            return {"method": "native"}
        if cmd == "power":
            if not remote.desktop_allowed:
                raise InputError("permission_denied", "Approve Windows access on the laptop first")
            action = choice(data, "action", {"sleep", "screen_off", "wake", "shutdown", "restart"})
            if action in {"shutdown","restart","sleep"} and data.get("confirmed") is not True:
                raise InputError("confirmation_required", "Confirm the power action first")
            await asyncio.to_thread(native.handle_power, action)
            return {"method": "native"}
        if cmd == "volume":
            native.handle_volume(choice(data, "action", {"up", "down", "mute"}))
            return {"method": "native"}
        if cmd == "text":
            text = string(data, "value", limit=2048)
            if remote.mode == "remote":
                async with self.browser_lock:
                    await cdp_bridge.request("Input.insertText", {"text": text})
                return {"method": "cdp"}
            self._check_foreground(remote)
            native.send_unicode_text(text)
            return {"method": "native"}
        if cmd == "combo":
            keys = data.get("keys")
            if not isinstance(keys, list) or not 1 <= len(keys) <= 5:
                raise InputError("invalid_payload", "Invalid key combination")
            if "win" in keys and remote.mode != "desktop":
                raise InputError("permission_denied", "Windows shortcuts require Desktop mode")
            codes = [KEYS[choice({"key": key}, "key", KEYS)] for key in keys]
            if remote.mode == "remote":
                raise InputError("wrong_mode", "Select Trackpad or Desktop mode")
            self._check_foreground(remote)
            if any(("key", code) in remote.held for code in codes):
                raise InputError("invalid_payload", "Shortcut includes a held key")
            native.combo(codes)
            return {"method": "native"}

        data = dict(data)
        raw_key = string(data, "key", limit=64)
        data["key"] = {
            "play_pause": "playpause", "forward10": "forward",
            "rewind10": "rewind", "f11": "fullscreen", "esc": "escape",
        }.get(raw_key, raw_key) if remote.mode == "remote" else {
            "back": "browser_back", "rewind": "media_previous", "forward10": "media_next",
        }.get(raw_key, raw_key)
        action = choice(data, "action", {"tap", "down", "up", "repeat"}, "tap")
        if remote.mode == "remote" or (remote.mode == "trackpad" and raw_key == "f11" and action == "tap"):
            if raw_key == "f11":
                data["key"] = "fullscreen"
            key = choice(data, "key", BROWSER_ACTIONS)
            if action != "tap":
                raise InputError("wrong_mode", "Key holds require Trackpad or Desktop mode")
            async with self.browser_lock:
                if key in {"reload", "refresh"}:
                    handled = await cdp_bridge.reload()
                else:
                    handled = await cdp_bridge.dispatch_key(key)
            if not handled:
                if key == "fullscreen":
                    raise InputError("unhandled_key", "Start a video first or use the website’s fullscreen button")
                raise InputError("unhandled_key", "Use Trackpad mode on this page")
            return {"method": "browser"}

        key = choice(data, "key", KEYS)
        if key == "win" and remote.mode != "desktop":
            raise InputError("permission_denied", "Windows shortcuts require Desktop mode")
        vk = KEYS[key]
        if action == "tap":
            self._check_foreground(remote)
            if ("key", vk) in remote.held:
                raise InputError("invalid_payload", "Key already held")
            native.press_vk(vk)
        elif action == "repeat":
            self._check_foreground(remote)
            if ("key", vk) not in remote.held:
                raise InputError("invalid_state", "Repeat requires a held key")
            native.inject(native.key_event(vk, True))
        else:
            self._hold(remote, ("key", vk), action, native.key_event(vk, True), native.key_event(vk, False))
        return {"method": "native"}


controller = InputController()

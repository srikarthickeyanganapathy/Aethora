import asyncio
import json
import time
from types import SimpleNamespace

import pytest

from core import tray, touch_controls, live_screen
from core.input_protocol import InputError


def test_setup_preserves_other_phones_and_repairing(tmp_path):
    assert tray.load_settings(tmp_path) is None
    settings = dict(desktop=False, startup=True)
    tray.save_json(tmp_path / "preferences.json", settings)
    assert tray.load_settings(tmp_path) == settings
    path = tmp_path / "phones.json"
    expires = time.time() + 100
    tray.save_json(path, {k: {"expires": expires, "desktop": False} for k in "abc"})
    tray.update_phones(tmp_path, {"a": (expires, True), "b": (expires, None), "c": (expires-1, True)})
    records = json.loads(path.read_text())
    assert records["a"]["desktop"] and "b" not in records and not records["c"]["desktop"]


def test_display_button_scope_and_stale_taps(monkeypatch):
    bounds = (-1200, 20, 1200, 601)
    visible = "99|1.2|-600|320|UGxheQ==|VGVzdA=="
    items = touch_controls.parse_controls(visible + "\n" + visible.replace("-600", "1"), bounds)
    assert len(items) == 1
    item = next(iter(items.values()))
    assert item["label"] == "Play" and item["y"] == .5
    called = []
    async def scan(display):
        return items
    monkeypatch.setattr(touch_controls, "buttons", scan)
    monkeypatch.setattr(live_screen.native, "display_unchanged", lambda _: True)
    monkeypatch.setattr(live_screen.native, "user32", SimpleNamespace(GetForegroundWindow=lambda: 99))
    service = live_screen.LiveScreen(SimpleNamespace(live_pointer=lambda *args: called.append(args[-1])))
    remote = object()
    session = service.session = live_screen.LiveSession(remote, SimpleNamespace(bounds=bounds), None,
        SimpleNamespace(profile=1, finished=False), None)
    async def request(action, token=None):
        session.next_scan = 0
        return await service.dispatch(remote, action, {"stream_id":session.id, "button":token}, "", None)
    async def run():
        reply = await request("live_buttons")
        assert set(reply["buttons"][0]) == {"id", "app", "label"}
        await request("live_press", item["id"])
        with pytest.raises(InputError):
            await request("live_press", item["id"])
        await request("live_buttons")
        items.clear()
        with pytest.raises(InputError):
            await request("live_press", item["id"])
        assert called == [dict(action="tap", x=600/1199, y=.5)]
    asyncio.run(run())


def test_tray_applies_access_before_server_import():
    import subprocess
    import sys
    for enabled in (True, False):
        subprocess.run([sys.executable, "-c", f"""
from core import tray
tray.apply_access(dict(desktop={enabled}))
from core import auth, config, http_server
assert auth.DESKTOP_CONTROL is config.LIVE_SCREEN is http_server.DESKTOP_CONTROL is {enabled}
"""], check=True)


def test_windows_back_is_bound_to_active_display(monkeypatch):
    from core.input_controller import InputController, RemoteInput
    sent = []
    native = live_screen.native
    monkeypatch.setattr(native, "user32", SimpleNamespace(GetForegroundWindow=lambda: 55,
                                                       MonitorFromWindow=lambda *_: 2))
    monkeypatch.setattr(native, "display_unchanged", lambda _: True)
    monkeypatch.setattr(native, "press_vk", sent.append)
    control = InputController()
    remote = RemoteInput(True, "live")
    with pytest.raises(InputError):
        control.live_back(remote, SimpleNamespace(handle=1))
    control.live_back(remote, SimpleNamespace(handle=2))
    assert sent == [0xA6]


def test_live_commands_require_approved_foreground_display(monkeypatch):
    from core.input_controller import InputController, RemoteInput
    sent = []
    native = live_screen.native
    monkeypatch.setattr(native, "user32", SimpleNamespace(GetForegroundWindow=lambda: 55,
                                                       MonitorFromWindow=lambda *_: 2))
    monkeypatch.setattr(native, "display_unchanged", lambda _: True)
    monkeypatch.setattr(native, "combo", sent.append)
    control = InputController()

    def run(allowed=True, mode="live", handle=2, action="files"):
        return asyncio.run(control.live_action(RemoteInput(allowed, mode),
                                              SimpleNamespace(handle=handle), dict(action=action)))

    for invalid in [dict(allowed=False), dict(mode="remote"), dict(handle=1), dict(action="shutdown")]:
        with pytest.raises(InputError):
            run(**invalid)
    assert sent == []
    assert run() == {"method": "native"}
    assert sent == [[0x5B, 0x45]]

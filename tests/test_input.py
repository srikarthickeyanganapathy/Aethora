import asyncio
import ctypes
import json
from types import SimpleNamespace

import pytest
import websockets

from core import win32_input as native
from core import ws_controller as transport
from core.auth import COOKIE, PAIR_SECONDS, Pairing, pairing
from core.input_controller import InputController, RemoteInput
from core.input_protocol import InputError, Sequence, apply_fraction, map_display, number


def packet(sid, seq, cmd, **payload):
    return {"session_id": sid, "seq": seq, "id": f"{sid}:{seq}", "cmd": cmd, **payload}


def test_pairing_expires_consumes_and_revokes():
    time = [1]
    store = Pairing(lambda: time[0])
    code = store.issue()
    time[0] += PAIR_SECONDS
    assert store.redeem(code) is None
    code = store.issue()
    token = store.redeem(code)
    other = store.redeem(store.issue())
    assert store.redeem(code) is None
    assert store.identity(token)[0] != store.identity(other)[0]
    assert store.revoke(token)
    assert store.identity(token) is None


def test_coordinates_numeric_validation_and_unicode():
    assert map_display(0, 1, (-1920, -120, 3840, 2280)) == (-1920, 2159)
    assert map_display(1, 0, (-1920, -120, 3840, 2280)) == (1919, -120)
    for value in (True, None, "1", float("nan"), float("inf"), 10**100):
        with pytest.raises(InputError):
            number({"x": value}, "x", -1, 1)
    fraction = 0
    pixels = 0
    for _ in range(12):
        delta, fraction = apply_fraction(0.25, fraction)
        pixels += delta
    assert (pixels, fraction) == (3, 0)
    assert native.unicode_units("தமிழ் हिन्दी 🙂")[-2:] == [0xD83D, 0xDE42]
    assert ctypes.sizeof(native.INPUT) == (40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)


def test_ordering_duplicate_and_invalid_session():
    async def run():
        sequence = Sequence("A")
        calls = []

        async def execute(data):
            calls.append(data["key"])
            return {"status": "ok"}

        assert (await sequence.execute(packet("A", 2, "key", key="up"), execute))["error"]["code"] == "out_of_order"
        for seq, key in enumerate(("left", "left", "right"), 1):
            data = packet("A", seq, "key", key=key)
            assert (await sequence.execute(data, execute))["status"] == "ok"
            assert (await sequence.execute(data, execute))["error"]["code"] == "duplicate"
        assert (await Sequence("B").execute(packet("A", 4, "key", key="ok"), execute))["error"]["code"] == "invalid_session"
        assert calls == ["left", "left", "right"]

    asyncio.run(run())


def test_drag_release_scroll_and_exclusive_ownership(monkeypatch):
    events = []
    ctl = InputController()
    remote, other = RemoteInput(True, "desktop"), RemoteInput(True, "desktop")
    ctl.active.update((remote, other))
    monkeypatch.setattr(native, "foreground_pid", lambda: 1)
    monkeypatch.setattr(native, "cursor_position", lambda: (-150, 20))
    monkeypatch.setattr(native, "move_physical", lambda x, y: events.append(("move", x, y)))
    monkeypatch.setattr(native, "inject", lambda *entries: events.extend(
        (e.mi.dwFlags, e.mi.mouseData) if not e.type else (e.ki.dwFlags, e.ki.wVk) for e in entries
    ))

    async def run():
        await ctl.execute(remote, "mouse_button", {"button": "left", "action": "down"})
        with pytest.raises(InputError, match="Another remote"):
            await ctl.execute(other, "mouse_click", {})
        for _ in range(4):
            await ctl.execute(remote, "mouse_move", {"dx": 0.25, "dy": 0.5})
        await ctl.execute(remote, "key", {"key": "ctrl", "action": "down"})
        ctl.release(remote)
        await ctl.execute(other, "mouse_scroll", {"dx": 120, "dy": -120})

    asyncio.run(run())
    assert events == [(2, 0), ("move", -150, 21), ("move", -149, 21),
                      (0, 0x11), (2, 0x11), (4, 0), (0x1000, 120), (0x0800, 120)]
    assert not remote.held and ctl.owner is None


def test_cdps_reader_starts_before_required_commands():
    from core.cdp_bridge import CDPControllerBridge

    async def run():
        bridge = CDPControllerBridge()

        async def browser(ws):
            async for raw in ws:
                request = json.loads(raw)
                assert not bridge.is_connected
                result = {
                    "Page.addScriptToEvaluateOnNewDocument": {"identifier": "1"},
                    "Runtime.evaluate": {"result": {"value": True}},
                }.get(request["method"], {})
                await ws.send(json.dumps({"id": request["id"], "result": result}))

        async with websockets.serve(browser, "127.0.0.1", 0) as server:
            url = f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}"
            async with websockets.connect(url) as ws:
                task = asyncio.create_task(bridge._serve_target(ws, {}))
                try:
                    assert await bridge.wait_connected(timeout=2)
                finally:
                    await ws.close()
                    await asyncio.wait_for(task, 2)
                assert not bridge.is_connected

    asyncio.run(run())


async def recv_type(ws, kind):
    while True:
        data = json.loads(await asyncio.wait_for(ws.recv(), 3))
        if data.get("type") == kind:
            return data


def test_authenticated_websocket_reconnect_and_multiple_devices(monkeypatch):
    import core.auth as auth
    monkeypatch.setattr(auth,"DESKTOP_CONTROL",True)
    actions = []
    monkeypatch.setattr(transport.native,"handle_power",actions.append)
    async def run():
        tokens = [pairing.redeem(pairing.issue(desktop=i==0)) for i in range(2)]
        async with websockets.serve(transport.websocket_handler, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            monkeypatch.setattr(transport, "WS_PORT", port)
            url = f"ws://127.0.0.1:{port}"
            origin = f"http://127.0.0.1:{transport.HTTP_PORT}"

            async with websockets.connect(url, origin=origin) as denied:
                with pytest.raises(websockets.exceptions.ConnectionClosedError) as error:
                    await denied.recv()
                assert error.value.rcvd.code == 4001

            def connect(token):
                return websockets.connect(url, origin=origin, additional_headers={
                    "Cookie": f"{COOKIE}={token}"
                })

            async with connect(tokens[0]) as first, connect(tokens[1]) as second:
                for channel, token in [(first, tokens[0]), (second, tokens[1])]:
                    await channel.send(json.dumps({"ticket": pairing.ticket(token, origin)}))
                one = (await recv_type(first, "welcome"))["session_id"]
                two = (await recv_type(second, "welcome"))["session_id"]
                assert one != two
                await first.send(json.dumps(packet(one, 1, "ping")))
                assert (await recv_type(first, "ack"))["pong"]
                for seq,action in enumerate(("sleep","shutdown","restart"),2):
                    await first.send(json.dumps(packet(one,seq,"voice_text",text="laptop "+action,confirmed=True)))
                    assert (await recv_type(first,"ack"))["confirm_power"]==action
                assert not actions
                await first.send(json.dumps(packet(one,5,"voice_text",text="some random conversation")))
                assert (await recv_type(first,"ack"))["clarify"]
                await second.send(json.dumps(packet(two, 1, "power", action="sleep")))
                assert (await recv_type(second, "ack"))["error"]["code"] == "permission_denied"
            async with connect(tokens[0]) as reconnected:
                await reconnected.send(json.dumps({"ticket": pairing.ticket(tokens[0], origin)}))
                three = (await recv_type(reconnected, "welcome"))["session_id"]
                assert three != one
                await reconnected.send(json.dumps(packet(one, 2, "key", key="ok")))
                assert (await recv_type(reconnected, "ack"))["error"]["code"] == "invalid_session"

    asyncio.run(run())


def test_websocket_disconnect_releases_held_button(monkeypatch):
    import core.auth as auth
    from core.kiosk_supervisor import kiosk_supervisor

    sent = []
    monkeypatch.setattr(auth, "DESKTOP_CONTROL", True)
    monkeypatch.setattr(kiosk_supervisor, "process", SimpleNamespace(pid=5, poll=lambda: 0))
    monkeypatch.setattr(native, "foreground_pid", lambda: 5)
    monkeypatch.setattr(native, "cursor_window_pid", lambda: 5)
    monkeypatch.setattr(native, "inject", lambda *entries: sent.extend(e.mi.dwFlags for e in entries))

    async def run():
        token = pairing.redeem(pairing.issue(desktop=True))
        async with websockets.serve(transport.websocket_handler, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            monkeypatch.setattr(transport, "WS_PORT", port)
            url = f"ws://127.0.0.1:{port}"
            origin = f"http://127.0.0.1:{transport.HTTP_PORT}"
            async with websockets.connect(url, origin=origin, additional_headers={
                "Cookie": f"{COOKIE}={token}"
            }) as ws:
                await ws.send(json.dumps({"ticket": pairing.ticket(token, origin)}))
                welcome = await recv_type(ws, "welcome")
                assert welcome["desktop_allowed"]
                sid = welcome["session_id"]
                await ws.send(json.dumps(packet(sid, 1, "mode", mode="desktop")))
                assert (await recv_type(ws, "ack"))["mode"] == "desktop"
                await ws.send(json.dumps(packet(sid, 2, "mouse_button", button="left", action="down")))
                assert (await recv_type(ws, "ack"))["status"] == "ok"
                assert sent == [2]
            for _ in range(20):
                if sent == [2, 4]:
                    break
                await asyncio.sleep(0.01)
            assert sent == [2, 4]
            assert transport.controller.owner is None

    asyncio.run(run())


def test_desktop_shortcuts_require_approval(monkeypatch):
    calls = []
    monkeypatch.setattr(native, "foreground_pid", lambda: 42)
    monkeypatch.setattr(native, "combo", calls.append)
    controller = InputController()

    async def run():
        remote = RemoteInput(False, "trackpad")
        with pytest.raises(InputError, match="Desktop mode"):
            await controller.execute(remote, "combo", {"keys": ["win", "d"]})
        approved = RemoteInput(True, "desktop")
        await controller.execute(approved, "combo", {"keys": ["win", "d"]})
        assert calls == [[0x5B, 0x44]]

    asyncio.run(run())


def test_netmirror_external_browser_requires_desktop(monkeypatch):
    import os
    launched = []
    monkeypatch.setattr(os, "startfile", launched.append)
    data = {"cmd": "netmirror_browser", "url": "https://unrelated.invalid/"}
    with pytest.raises(InputError):
        asyncio.run(transport.handle_websocket_message(data, RemoteInput(False)))
    asyncio.run(transport.handle_websocket_message(data, RemoteInput(True, "desktop")))
    assert launched == ["https://net11.cc/"]


def test_shutdown_requires_approval_and_confirmation(monkeypatch):
    from core.input_controller import InputController, RemoteInput, native
    from core.input_protocol import InputError

    calls = []
    monkeypatch.setattr(native, "handle_power", calls.append)

    async def run():
        controller = InputController()
        for allowed, confirmed in [(False, True), (True, False), (True, 1)]:
            with pytest.raises(InputError):
                await controller.execute(RemoteInput(allowed), "power",
                                         {"action": "shutdown", "confirmed": confirmed})
        assert not calls
        await controller.execute(RemoteInput(True), "power", {"action": "shutdown", "confirmed": True})
        assert calls == ["shutdown"]

    asyncio.run(run())

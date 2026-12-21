"""Live Screen protocol, display scope, and opt-in real desktop measurements."""

import asyncio
import ctypes
from ctypes import wintypes
import json
import os
import subprocess
import time
import threading

import pytest

from core import auth, config, http_server, ws_controller, win32_input as native
from core.cdp_bridge import CDPControllerBridge
from core.input_controller import InputController, RemoteInput
from core.input_protocol import InputError
from tests.benchmark_input import summary
from tests.test_browser import browser  # pytest fixture shared with the other browser integration tests


def test_live_monitor_scope_and_release(monkeypatch):
    display = native.Display(2, 2, "TV", "Test television", (-3840, -216, 3840, 2160), False)
    current = [display]
    events = []
    controller = InputController()
    remote = RemoteInput(True, "live")
    monkeypatch.setattr(native, "displays", lambda: current)
    monkeypatch.setattr(native, "absolute_mouse_event", lambda x, y: ("position", x, y))
    monkeypatch.setattr(native, "inject", lambda *items: events.extend(
        item if isinstance(item, tuple) else item.mi.dwFlags for item in items
    ))

    def pointer(action, x=0, y=1):
        return controller.live_pointer(remote, display, {"action": action, "x": x, "y": y})

    pointer("tap")
    assert events == [("position", -3840, 1943), 2, 4]
    pointer("down", .25, .25)
    other = RemoteInput(True, "live")
    controller.active.update((remote, other))
    with pytest.raises(InputError, match="Another remote"):
        controller.live_pointer(other, display, {"action": "tap", "x": 1, "y": 1})
    pointer("move", .75, .75)
    pointer("up", 1, 0)
    assert events[3:] == [("position", -2880, 324), 2, ("position", -961, 1403),
                          ("position", -1, -216), 4]
    pointer("down")
    current.clear()
    with pytest.raises(InputError, match="display layout changed"):
        pointer("move")
    assert events[-1] == 4 and controller.owner is None
    with pytest.raises(InputError, match="approved Live Screen"):
        controller.live_pointer(RemoteInput(False), display, {"action": "tap", "x": 0, "y": 0})


def test_live_video_coordinate_mapping():
    import shutil

    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for the pure browser mapping checks")
    subprocess.run([node, "-e", """
        require('./web/live-screen.js');
        const { mapVideoPoint: map } = globalThis.MomTVLive;
        const assert = require('node:assert/strict');
        const stage = { left: 10, top: 20, width: 400, height: 400 };
        assert.equal(map(stage, 1920, 1080, 44, 99), null);
        assert.deepEqual(map(stage, 1920, 1080, 10, 107.5), { x: 0, y: 0 });
        assert.deepEqual(map(stage, 1920, 1080, 410, 332.5), { x: 1, y: 1 });
        assert.deepEqual(map(stage, 1920, 1080, -50, 900, true), { x: 0, y: 1 });
        const zoom = { left: -190, top: -180, width: 800, height: 800 };
        assert.deepEqual(map(zoom, 1920, 1080, 210, 220), { x: .5, y: .5 });
        assert.deepEqual(map(zoom, 1920, 1080, 10, 220), { x: .25, y: .5 });
        assert.equal(map({left: 0, top: 0, width: 0, height: 20}, 10, 10, 0, 0), null);
    """], check=True)


def test_live_offer_rejects_other_media_and_third_party_numeric_candidates():
    pytest.importorskip("aiortc")
    from core.live_screen import validate_offer

    sdp = "v=0\r\nm=video 9 UDP/TLS/RTP/SAVPF 96\r\na=recvonly\r\n"
    sdp += "a=candidate:1 1 udp 1 192.0.2.10 5000 typ host\r\n"
    sdp += "a=candidate:2 1 udp 1 192.0.2.11 5000 typ host\r\n"
    assert "192.0.2.11" not in validate_offer(sdp, "192.0.2.10")
    with pytest.raises(InputError, match="one receive-only"):
        validate_offer(sdp + "m=audio 9 UDP/TLS/RTP/SAVPF 0\r\n", "192.0.2.10")
    with pytest.raises(InputError, match="usable local"):
        validate_offer(sdp, "192.0.2.12")


def test_phone_probe_report_uses_real_samples_and_discards_warmup(monkeypatch, caplog):
    from types import SimpleNamespace
    from core.live_screen import LiveScreen

    session = SimpleNamespace(measurements=[], display=SimpleNamespace(name="Fixture"))
    service = LiveScreen(InputController())
    with pytest.raises(InputError, match="disabled"):
        service.record_measurement(session, {"action": "sample", "ms": 24}, "192.0.2.10")
    monkeypatch.setattr(config, "LIVE_MEASURE", True)
    for value in (10, 20, 30, 40, 50, 60, 70, 80, 90):
        service.record_measurement(session, {"action": "sample", "ms": value}, "192.0.2.10")
    with caplog.at_level("INFO"):
        result = service.record_measurement(session, {"action": "finish"}, "192.0.2.10")
    assert result == {"samples": 5, "median_ms": 70, "p95_ms": 90}
    assert "Fixture from LAN" in caplog.text
    with pytest.raises(InputError, match="Invalid ms"):
        service.record_measurement(session, {"action": "sample", "ms": float("inf")}, "192.0.2.10")
    service.record_measurement(session, {"action": "reset"}, "192.0.2.10")
    assert session.measurements == []


@pytest.mark.skipif(os.environ.get("MOMTV_TEST_LIVE") != "1",
                    reason="Opt in to transient interactive-desktop capture and fixture-only pointer input")
def test_live_wgc_browser_tap_drag_and_latency(browser, monkeypatch):
    import tkinter as tk
    import websockets

    pytest.importorskip("windows_capture")
    pytest.importorskip("aiortc")
    requested = os.environ.get("MOMTV_TEST_DISPLAY")
    displays = native.displays()
    if requested:
        display = next(item for item in displays if item.device == requested or item.name == requested)
    else:
        display = next(item for item in displays if item.primary)

    # Paint only a temporary fixture. Verify WindowFromPoint before every
    # SendInput event so the real pointer cannot click an unrelated window.
    root = tk.Tk()
    root.title("Aethora Live Screen measurement")
    root.attributes("-topmost", True)
    canvas = tk.Canvas(root, highlightthickness=0, bg="#e92332")
    canvas.pack(fill="both", expand=True)
    root.geometry("640x400")
    root.update()
    user32 = native.user32
    user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
    user32.GetAncestor.restype = wintypes.HWND
    user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, wintypes.UINT)
    window = user32.GetAncestor(root.winfo_id(), 2)
    left, top, width, height = display.bounds
    assert user32.SetWindowPos(window, wintypes.HWND(-1), left + (width - 640) // 2,
                               top + (height - 400) // 2, 640, 400, 0x0040)
    root.update()
    root.focus_force()

    initial_cursor = native.cursor_position()
    absolute_mouse_event = native.absolute_mouse_event
    last_target = None

    def fixture_pointer(x, y):
        nonlocal last_target
        hit = user32.WindowFromPoint(wintypes.POINT(x, y))
        assert hit and user32.GetAncestor(hit, 2) == window, (x, y, "Measurement window is obscured")
        last_target = (x, y)
        return absolute_mouse_event(x, y)

    monkeypatch.setattr(native, "absolute_mouse_event", fixture_pointer)
    output = []
    colors = ("#e92332", "#22dc54")
    color = 0
    accepts_input = False

    def pressed(event):
        nonlocal color
        if not accepts_input or not last_target:
            return
        color = 1 - color
        canvas.configure(bg=colors[color])
        output.append(("down", event.x_root, event.y_root))

    canvas.bind("<ButtonPress-1>", pressed)
    canvas.bind("<B1-Motion>", lambda event: accepts_input and output.append(("move", event.x_root, event.y_root)))
    canvas.bind("<ButtonRelease-1>", lambda event: accepts_input and output.append(("up", event.x_root, event.y_root)))

    async def pump():
        while True:
            root.update()
            await asyncio.sleep(.004)

    async def run():
        nonlocal accepts_input
        with http_server.ReusableThreadingHTTPServer(("127.0.0.1", 0), http_server.SmartTVHTTPRequestHandler) as http:
            port = http.server_port
            monkeypatch.setattr(auth, "HTTP_PORT", port)
            monkeypatch.setattr(ws_controller, "HTTP_PORT", port)
            monkeypatch.setattr(auth, "DESKTOP_CONTROL", True)
            monkeypatch.setattr(config, "LIVE_SCREEN", True)
            worker = threading.Thread(target=http.serve_forever, daemon=True)
            worker.start()
            bridge = CDPControllerBridge(cdp_port=browser, http_port=port)
            tasks = [asyncio.create_task(bridge.run()), asyncio.create_task(pump())]
            try:
                async with websockets.serve(ws_controller.websocket_handler, "127.0.0.1", 0) as server:
                    ws_port = server.sockets[0].getsockname()[1]
                    monkeypatch.setattr(ws_controller, "WS_PORT", ws_port)
                    monkeypatch.setattr(http_server, "WS_PORT", ws_port)

                    async def until(expression, timeout=10):
                        deadline = time.perf_counter() + timeout
                        while time.perf_counter() < deadline:
                            value = await bridge.evaluate(expression)
                            if value:
                                return value
                            await asyncio.sleep(.008)
                        status = await bridge.evaluate("document.querySelector('[data-live-status]')?.textContent")
                        pytest.fail(f"Timed out waiting for {expression}. Live Screen status: {status}. "
                                    f"Fixture events: {len(output)}, last four: {output[-4:]}")

                    assert await bridge.wait_connected(12)
                    code = auth.pairing.issue(desktop=True)
                    assert await bridge.navigate(f"http://127.0.0.1:{port}/remote#pair={code}")
                    await until("document.querySelector('#btn-mode-live')?.getAttribute('aria-disabled') === 'false'")
                    await bridge.evaluate("RemoteApp.mode.switch('live')")
                    await until("document.querySelector('[data-live-start]')?.disabled === false")
                    await bridge.evaluate("document.querySelector('#view-live select').value = "
                                          + json.dumps(display.device))
                    await bridge.evaluate("document.querySelector('[data-live-start]').click()")
                    await until("document.querySelector('#view-live video')?.readyState >= 2", timeout=24)

                    x0, y0 = canvas.winfo_rootx(), canvas.winfo_rooty()
                    x1, y1 = x0 + 140, y0 + 140
                    x2, y2 = x0 + 260, y0 + 240
                    nx, ny = (x1 - left) / (width - 1), (y1 - top) / (height - 1)
                    mx, my = (x2 - left) / (width - 1), (y2 - top) / (height - 1)
                    await bridge.evaluate("""
                        (() => {
                          const video = document.querySelector('#view-live video');
                          video.scrollIntoView({block: 'center'});
                          const context = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
                          context.canvas.width = context.canvas.height = 1;
                          window.probe = { color: -1 };
                          function analyze(_, meta) {
                            context.drawImage(video, NX * video.videoWidth, NY * video.videoHeight, 1, 1, 0, 0, 1, 1);
                            const [red, green] = context.getImageData(0, 0, 1, 1).data;
                            if (Math.abs(red - green) > 50) {
                              const color = green > red ? 1 : 0;
                              if (window.probe.color !== color) window.probe = {color, at: meta.expectedDisplayTime || performance.now()};
                            }
                            video.requestVideoFrameCallback(analyze);
                          }
                          video.requestVideoFrameCallback(analyze);
                          window.previewPoint = (x, y) => {
                            const rect = video.getBoundingClientRect();
                            const scale = Math.min(rect.width / video.videoWidth, rect.height / video.videoHeight);
                            const width = video.videoWidth * scale, height = video.videoHeight * scale;
                            return { x: rect.left + (rect.width - width) / 2 + x * width,
                                     y: rect.top + (rect.height - height) / 2 + y * height };
                          };
                          return true;
                        })()
                    """.replace("NX", str(nx)).replace("NY", str(ny)))
                    point = await bridge.evaluate(f"previewPoint({nx}, {ny})")
                    await until("window.probe.color === 0")

                    # Calibrate Chrome's relative clock against the controller clock.
                    # The minimum round trip limits offset uncertainty.
                    calibration = []
                    for _ in range(20):
                        before = time.perf_counter() * 1000
                        browser_now = await bridge.evaluate("performance.now()")
                        after = time.perf_counter() * 1000
                        calibration.append((after - before, (before + after) / 2 - browser_now))
                    uncertainty, clock_offset = min(calibration)

                    async def touch(kind, point=None):
                        await bridge.request("Input.dispatchTouchEvent", {
                            "type": kind, "touchPoints": [point] if point else [],
                        })

                    latencies = []
                    accepts_input = True
                    for i in range(32):
                        point = await bridge.evaluate(f"previewPoint({nx}, {ny})")
                        started = time.perf_counter() * 1000
                        await touch("touchStart", point)
                        await touch("touchEnd")
                        expected = 1 - (i % 2)
                        result = await until(f"window.probe.color === {expected} && window.probe")
                        if i >= 4:
                            latencies.append(result["at"] + clock_offset - started)
                    assert len(output) == 64
                    assert all(abs(x - x1) <= 5 and abs(y - y1) <= 5 for _, x, y in output), (
                        (x1, y1), point, output, last_target, summary(latencies),
                        await bridge.evaluate("document.querySelector('#view-live video').getBoundingClientRect().toJSON()")
                    )
                    tap_error = max(max(abs(x - x1), abs(y - y1)) for _, x, y in output)

                    output.clear()
                    point, endpoint = await bridge.evaluate(f"[previewPoint({nx}, {ny}), previewPoint({mx}, {my})]")
                    await bridge.evaluate("document.querySelector('[data-live-drag]').click()")
                    await touch("touchStart", point)
                    await touch("touchMove", endpoint)
                    await asyncio.sleep(.12)
                    await touch("touchEnd")
                    for _ in range(50):
                        if output and output[-1][0] == "up":
                            break
                        await asyncio.sleep(.015)
                    assert output[0][0] == "down" and output[-1][0] == "up", output
                    assert any(kind == "move" for kind, _, _ in output), output
                    drag_error = max(abs(output[-1][1] - x2), abs(output[-1][2] - y2))
                    assert drag_error <= 5, (x2, y2, endpoint, output, last_target)
                    output.clear()
                    await bridge.evaluate("""(() => {
                      const zoom = document.querySelector('#view-live input[type=range]');
                      zoom.value = '1.6';
                      zoom.dispatchEvent(new Event('input'));
                    })()""")
                    zoomed = await bridge.evaluate(f"previewPoint({nx}, {ny})")
                    await touch("touchStart", zoomed)
                    await touch("touchEnd")
                    for _ in range(50):
                        if len(output) == 2:
                            break
                        await asyncio.sleep(.01)
                    assert [kind for kind, _, _ in output] == ["down", "up"], output
                    zoom_error = max(max(abs(x - x1), abs(y - y1)) for _, x, y in output)
                    assert zoom_error <= 5, output

                    output.clear()
                    zoomed_end = await bridge.evaluate(f"previewPoint({mx}, {my})")
                    await touch("touchStart", zoomed)
                    await touch("touchMove", zoomed_end)
                    for _ in range(50):
                        if output and output[0][0] == "down":
                            break
                        await asyncio.sleep(.01)
                    assert output and output[0][0] == "down", output
                    await bridge.evaluate("document.querySelector('[data-live-stop]').click()")
                    await until("document.querySelector('[data-live-status]').textContent === 'Preview stopped'")
                    for _ in range(50):
                        if ws_controller.live_screen.session is None:
                            break
                        await asyncio.sleep(.01)
                    assert ws_controller.live_screen.session is None
                    for _ in range(50):
                        if output and output[-1][0] == "up":
                            break
                        await asyncio.sleep(.01)
                    assert output[-1][0] == "up", output
                    await touch("touchCancel")
                    print(json.dumps({"display": display.client_info(), "tap_count": 32,
                                      "measured_taps": len(latencies), "tap_error_max_px": tap_error,
                                      "drag_endpoint_error_max_px": drag_error,
                                      "zoomed_tap_error_max_px": zoom_error,
                                      "clock_calibration_rtt_ms": round(uncertainty, 3),
                                      "touch_to_browser_frame": summary(latencies)}, indent=2))
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                await bridge.stop()
                http.shutdown()
                worker.join()

    try:
        asyncio.run(run())
    finally:
        if last_target and native.cursor_position() == last_target:
            native.inject(absolute_mouse_event(*initial_cursor))
        root.destroy()


def test_mobile_pairing_and_layout(browser, monkeypatch):
    import websockets
    pytest.importorskip("aiortc")
    pytest.importorskip("windows_capture")
    monkeypatch.setattr(http_server, "load_all_apps", lambda: config.DEFAULT_APPS)
    simulate = not os.getenv("MOMTV_TEST_PREVIEW")
    if simulate:
        from aiortc import VideoStreamTrack
        from core import screen_capture

        class TestTrack(VideoStreamTrack):
            def __init__(self, display, profile):
                super().__init__()
                self.profile = profile
                self.finished = False

            async def open(self):
                pass

            async def close(self):
                self.finished = True
                self.stop()

        monkeypatch.setattr(screen_capture, "MonitorTrack", TestTrack)

    async def run():
        with http_server.ReusableThreadingHTTPServer(("127.0.0.1", 0), http_server.SmartTVHTTPRequestHandler) as http:
            port = http.server_port
            monkeypatch.setattr(auth, "HTTP_PORT", port)
            monkeypatch.setattr(ws_controller, "HTTP_PORT", port)
            monkeypatch.setattr(auth, "DESKTOP_CONTROL", True)
            monkeypatch.setattr(config, "LIVE_SCREEN", True)
            worker = threading.Thread(target=http.serve_forever, daemon=True)
            worker.start()
            bridge = CDPControllerBridge(cdp_port=browser, http_port=port)
            tasks = [asyncio.create_task(bridge.run())]
            try:
                async with websockets.serve(ws_controller.websocket_handler, "127.0.0.1", 0) as server:
                    ws_port = server.sockets[0].getsockname()[1]
                    monkeypatch.setattr(ws_controller, "WS_PORT", ws_port)
                    monkeypatch.setattr(http_server, "WS_PORT", ws_port)

                    async def until(expression, timeout=10):
                        deadline = time.perf_counter() + timeout
                        while time.perf_counter() < deadline:
                            value = await bridge.evaluate(expression)
                            if value:
                                return value
                            await asyncio.sleep(.008)
                        status = await bridge.evaluate("document.querySelector('[data-live-status]')?.textContent")
                        pytest.fail(f"Timed out waiting for {expression}. Live Screen status: {status}.")

                    assert await bridge.wait_connected(12)
                    monkeypatch.setattr(http_server, "DESKTOP_CONTROL", True)
                    assert await bridge.navigate(f"http://127.0.0.1:{port}/tv?token={config.AUTH_TOKEN}")
                    await until("document.querySelector('#desktop-pairing')?.hidden === false")
                    await until("document.querySelectorAll('.app-slot').length >= 7")
                    await until("document.querySelectorAll('.app-card img.brand').length === 7 && [...document.querySelectorAll('.app-card img.brand')].every(i => i.naturalWidth)")
                    for width,height in [(1280,720),(1920,1080),(3840,2160)]:
                        await bridge.request("Emulation.setDeviceMetricsOverride",
                                             dict(width=width,height=height,deviceScaleFactor=1,mobile=False))
                        assert await bridge.evaluate("""[...document.querySelectorAll('.app-card img.brand')].every(i => {
                            const r = i.getBoundingClientRect(), p = i.parentElement.getBoundingClientRect();
                            return r.height > 0 && r.top >= p.top - 1 && r.bottom <= p.bottom + 1;
                        })""")
                        if width == 1280 and os.getenv("MOMTV_LAYOUT_IMAGE"):
                            import base64
                            from pathlib import Path
                            shot = await bridge.request("Page.captureScreenshot", {"format":"png"})
                            Path(os.environ["MOMTV_LAYOUT_IMAGE"]).write_bytes(base64.b64decode(shot["data"]))
                        assert await bridge.evaluate("""[...document.querySelectorAll('.app-label')].every(n =>
                            n.getBoundingClientRect().bottom < innerHeight && n.scrollWidth <= n.clientWidth+1)"""), await bridge.evaluate("""[...document.querySelectorAll('.app-label')].map(n => [n.innerText,n.clientWidth,n.scrollWidth,n.getBoundingClientRect().bottom,innerHeight])""")
                    await bridge.request("Emulation.clearDeviceMetricsOverride")
                    await bridge.dispatch_key("right")
                    assert await bridge.evaluate("document.querySelector('h1').textContent") == "Local videos"
                    await bridge.dispatch_key("left")
                    title = await bridge.evaluate("document.querySelector('h1').textContent")
                    for key in ("up","right","right","ok","down","down","ok"):
                        await bridge.dispatch_key(key)
                    assert await bridge.evaluate("document.activeElement.textContent") == "Cancel"
                    assert await bridge.evaluate("document.querySelector('h1').textContent") == title
                    for key in ("back","left","left","ok"):
                        await bridge.dispatch_key(key)
                    assert await bridge.evaluate("document.querySelector('#qr-modal').classList.contains('active')")
                    await bridge.evaluate("document.querySelector('#desktop-pairing-check').click()")
                    code = await until("""(() => {
                        const pin = document.querySelector('#app-pin').textContent.replaceAll(' ', '');
                        return pin.length === 10 && document.querySelector('#qr-image').hidden && pin;
                    })()""")
                    # Redeem before navigating away. Leaving the launcher revokes the PIN.
                    granted = auth.pairing.redeem(code)
                    assert auth.pairing.identity(granted)[1]
                    auth.pairing.revoke(granted)
                    code = auth.pairing.issue(desktop=True)
                    assert await bridge.navigate(f"http://127.0.0.1:{port}/remote#pair={code}")
                    await until("document.querySelector('#btn-mode-live')?.getAttribute('aria-disabled') === 'false'")
                    await until("document.querySelectorAll('.app-pill').length >= 6")
                    await bridge.evaluate("RemoteApp.page('apps')")
                    await until("document.querySelectorAll('.app-pill img[src^=\"/brand-\"]').length >= 6 && [...document.querySelectorAll('.app-pill img')].every(i => i.naturalWidth)")
                    if os.getenv("MOMTV_LAYOUT_SCREENSHOTS"):
                        await bridge.request("Emulation.setDeviceMetricsOverride",
                                             dict(width=390, height=844, deviceScaleFactor=1, mobile=True))
                        shot = await bridge.request("Page.captureScreenshot", {"format":"png"})
                        import base64
                        from pathlib import Path
                        Path("build/watch-preview.png").write_bytes(base64.b64decode(shot["data"]))
                        await bridge.request("Emulation.clearDeviceMetricsOverride")
                    for page in ("apps", "player", "remote", "type"):
                        await bridge.evaluate(f"RemoteApp.page('{page}')")
                        assert await bridge.evaluate("document.querySelector('main').dataset.page") == page
                    await bridge.evaluate("RemoteApp.power.openModal(); RemoteApp.power.askShutdown()")
                    assert await bridge.evaluate("!document.querySelector('#confirm-off').hidden")
                    await bridge.evaluate("RemoteApp.power.closeModal(); RemoteApp.searchHub.open()")
                    assert await bridge.evaluate("document.querySelector('#dock [aria-current=true]').dataset.page") == "type"
                    await bridge.evaluate("document.querySelector('#hub-search-input').value='test words'")
                    assert await bridge.evaluate("document.querySelector('#hub-search-input').value") == "test words"
                    await bridge.evaluate("RemoteApp.searchHub.close()")
                    await bridge.evaluate("""window.inputs = [];
                        const original = MomTVConnection.prototype.send;
                        MomTVConnection.prototype.send = function(data, done) {
                          if (data.cmd === 'live_pointer' || data.cmd.startsWith('mouse_')) {
                            inputs.push(data);
                            queueMicrotask(() => done?.({status:'ok'}));
                            return true;
                          }
                          return original.call(this, data, done);
                        }""")
                    await bridge.request("Emulation.setTouchEmulationEnabled", {"enabled": True})
                    async def swipe(selector):
                        x, y = await bridge.evaluate(f"""(() => {{
                            inputs.length = 0;
                            const r = document.querySelector('{selector}').getBoundingClientRect();
                            return [r.x+r.width*.42,r.y+r.height*.65];
                        }})()""")
                        for event, offset in (("touchStart",0), ("touchMove",40), ("touchMove",65), ("touchEnd",0)):
                            await bridge.request("Input.dispatchTouchEvent", {
                                "type": event, "touchPoints": [] if event == "touchEnd" else [{"x":x,"y":y-offset}]})
                        await asyncio.sleep(.12)
                    for width, height in [(320,568),(360,740),(390,844),(844,390)]:
                        await bridge.request("Emulation.setDeviceMetricsOverride", dict(
                            mobile=True, width=width, height=height, deviceScaleFactor=1))
                        for mode in ("desktop", "trackpad", "live", "remote"):
                            await bridge.evaluate(f"RemoteApp.mode.switch('{mode}')")
                            await asyncio.sleep(.1)
                            if os.getenv("MOMTV_LAYOUT_SCREENSHOTS") and mode != "remote":
                                import base64
                                from pathlib import Path
                                shot = await bridge.request("Page.captureScreenshot")
                                Path(f"build/{mode}-{width}.png").write_bytes(base64.b64decode(shot["data"]))
                            assert await bridge.evaluate("""Array.from(document.querySelectorAll(
                                '.top-bar,.mode-btn,.rocker-btn,.pill-control-btn,.media-btn,#trackpad-card'
                            )).every(el=>el.getBoundingClientRect().right<=innerWidth+1)""")
                            if mode == "trackpad" and width == 390:
                                await bridge.evaluate("document.querySelector('#pad-scroll').click()")
                                await swipe("#trackpad-card")
                                assert await bridge.evaluate("inputs.some(i=>i.cmd==='mouse_scroll' && i.dy>0)")
                                await bridge.evaluate("document.querySelector('#pad-scroll').click()")
                                await swipe("#trackpad-scroll-strip")
                                assert await bridge.evaluate("inputs.some(i=>i.cmd==='mouse_scroll' && i.dy>0)")
                        if os.getenv("MOMTV_LAYOUT_SCREENSHOTS"):
                            import base64
                            from pathlib import Path
                            shot = await bridge.request('Page.captureScreenshot')
                            Path(f"dist/layout-{width}.png").write_bytes(base64.b64decode(shot["data"]))
                    await bridge.evaluate("RemoteApp.mode.switch('live')")
                    await until("document.querySelector('[data-live-start]')?.disabled === false")
                    async def verify_expanded():
                        await until("!document.querySelector('[data-live-full]').disabled")
                        await bridge.evaluate("document.querySelector('[data-live-full]').click()")
                        await until("""(() => {
                            const el = document.querySelector('.live-stage.expanded');
                            if (!el) return false;
                            const box = el.getBoundingClientRect();
                            return Math.abs(box.width-innerWidth)<2 && Math.abs(box.height-innerHeight)<2 &&
                                   getComputedStyle(el.querySelector('[data-live-exit]')).display !== 'none';
                        })()""")
                        await bridge.evaluate("document.querySelector('[data-focus]').click()")
                        await bridge.evaluate("""(() => {
                            const node = document.querySelector('.live-stage');
                            const r = node.querySelector('video:not([hidden]),img:not([hidden])').getBoundingClientRect();
                            node.dispatchEvent(new PointerEvent('pointerdown',
                                {clientX:r.left+r.width*.57, clientY:r.top+r.height*.34,button:0}));
                        })()""")
                        assert await bridge.evaluate("document.querySelector('[data-focus]').textContent === 'Fit'")
                        assert await bridge.evaluate("RemoteApp.back() && !!document.querySelector('.live-stage.expanded')")
                        assert await bridge.evaluate("document.querySelector('[data-focus]').textContent === 'Zoom'")
                        await swipe(".live-stage")
                        assert await bridge.evaluate("inputs.length && inputs.every(i=>i.action==='scroll' && i.dy>0)")
                        await bridge.evaluate("document.querySelector('[data-live-drag]').click()")
                        await swipe(".live-stage")
                        assert await bridge.evaluate("inputs[0]?.action==='down' && inputs.at(-1)?.action==='up'")
                        await bridge.evaluate("document.querySelector('[data-live-drag]').click()")
                        await bridge.evaluate("document.querySelector('[data-live-exit]').click()")
                        await until("!document.fullscreenElement && !document.querySelector('.live-stage.expanded')")
                        assert await bridge.evaluate("!document.querySelector('[data-live-stop]').disabled")

                    await bridge.evaluate("document.querySelector('[data-live-start]').click()")
                    await until("document.querySelector('#view-live video')?.readyState >= 2", timeout=24)
                    await verify_expanded()
                    # Simulate a stuck renderer. The phone should recover without a second tap.
                    await bridge.evaluate("document.querySelector('.live-stage video').srcObject=null")
                    await until("document.querySelector('.live-stage img').naturalWidth > 0", timeout=15)
                    await bridge.evaluate("document.querySelector('[data-live-stop]').click()")
                    await bridge.evaluate("document.querySelector('[data-live-frames]').checked=true")
                    await bridge.evaluate("document.querySelector('[data-live-full]').click()")
                    await until("document.querySelector('.live-stage.expanded img')?.naturalWidth > 0", timeout=18)
                    await verify_expanded()
                    await bridge.evaluate("RemoteApp.mode.switch('desktop')")
                    await until("!document.querySelector('#desktop-tools').hidden")
                    await until("document.querySelector('.live-stage img').hidden")
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                await bridge.stop()
                http.shutdown()
                worker.join()

    asyncio.run(run())

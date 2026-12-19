"""Real Chromium integration through the production CDP worker."""

import asyncio
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import threading
import os
from pathlib import Path
from types import SimpleNamespace
import shutil
import socket
import subprocess

import pytest

from core.cdp_bridge import CDPControllerBridge, CDPError

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def browser(tmp_path, request):
    paths = [
        os.getenv("MOMTV_TEST_BROWSER"),
        r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    binary = next((p for p in paths if p and Path(p).is_file()), None)
    if not binary:
        pytest.skip("Set MOMTV_TEST_BROWSER to a Chromium executable")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    options = []
    if getattr(request, "param", False):
        extensions = []
        if request.param == "aethvyr":
            aethvyr = os.environ.get("MOMTV_TEST_AETHVYR")
            if not aethvyr or not (Path(aethvyr) / "manifest.json").is_file():
                pytest.skip("Set MOMTV_TEST_AETHVYR to the unpacked Aethvyr Chromium build")
            destination = tmp_path / "aethvyr"
            shutil.copytree(aethvyr, destination, ignore=shutil.ignore_patterns("_metadata"))
            extensions.append(destination)
        else:
            extension = tmp_path / "extension"
            shutil.copytree(ROOT / "mom-tv-extension", extension, ignore=shutil.ignore_patterns("_metadata"))
            extensions.append(extension)
        paths = ",".join(str(entry) for entry in extensions)
        options = [f"--load-extension={paths}", f"--disable-extensions-except={paths}"]

    log_path = tmp_path / "browser.log"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen([
            binary, "--headless=new", "--mute-audio", "--window-size=1440,900", "--no-first-run", "--disable-background-networking",
            f"--remote-debugging-port={port}", f"--user-data-dir={tmp_path / 'profile'}",
            *options, "about:blank",
        ], stdout=log, stderr=log)
        try:
            yield port
        finally:
            process.terminate()
            process.wait(timeout=10)


@pytest.fixture
def fixture_url():
    handler = partial(SimpleHTTPRequestHandler, directory=ROOT / "tests" / "fixtures")
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/interaction.html"
        finally:
            server.shutdown()
            worker.join()


@pytest.mark.parametrize("browser", [False, True], indirect=True, ids=["cdp", "extension"])
def test_browser_native_keys_modal_unicode_and_reload(browser, fixture_url, request):
    async def run():
        bridge = CDPControllerBridge(cdp_port=browser)
        worker = asyncio.create_task(bridge.run())

        async def start_page():
            for _ in range(50):
                if await bridge.evaluate("Boolean(document.querySelector('#one'))"):
                    return
                await asyncio.sleep(0.1)
            pytest.fail("Fixture did not load")

        try:
            assert await bridge.wait_connected(12)
            assert await bridge.navigate(fixture_url)
            await start_page()
            assert await bridge.evaluate("typeof window.MomTV") == "undefined"
            await bridge.evaluate("""window.keys = [];
                document.addEventListener('keydown', e => keys.push([e.key,e.isTrusted]));
                document.querySelector('#one').focus()""")
            for key in ("right", "fullscreen", "playpause", "subtitles", "tab", "ok"):
                assert await bridge.dispatch_key(key)
            assert await bridge.evaluate("keys") == [[key, True] for key in ("ArrowRight", "f", " ", "c", "Tab", "Enter")]
            await bridge.evaluate("document.querySelector('#text').focus()")
            text = "தமிழ் हिन्दी English 🙂"
            await bridge.request("Input.insertText", {"text": text})
            assert await bridge.evaluate("document.querySelector('#text').value") == text

            await bridge.evaluate("""document.body.style.minHeight='400vh'; window.scrollTo(0,0);
                document.querySelector('#scroller').style.cssText =
                    'position:fixed;top:40vh;left:40vw;width:20vw;height:20vh;z-index:10'""")
            for target in ("document.querySelector('#scroller').scrollTop", "window.scrollY"):
                await bridge.scroll_page(0, 220)
                for _ in range(30):
                    if await bridge.evaluate(target + " > 0"):
                        break
                    await asyncio.sleep(.03)
                assert await bridge.evaluate(target + " > 0"), target
                await bridge.evaluate("document.querySelector('section').hidden=true")
            assert await bridge.reload()
            await start_page()
            assert await bridge.evaluate("typeof window.MomTV") == "undefined"
            with pytest.raises(CDPError, match="failed in browser"):
                await bridge.request("Input.notACommand")
            await bridge.evaluate("setTimeout(() => { window.dialogAnswer = confirm('Continue?'); }, 10)")
            for _ in range(50):
                if bridge._dialog:
                    break
                await asyncio.sleep(0.02)
            assert bridge._dialog
            assert await bridge.dispatch_key("back")
            assert await bridge.evaluate("window.dialogAnswer") is False

        finally:
            worker.cancel()
            await asyncio.gather(worker, return_exceptions=True)
            await bridge.stop()

    asyncio.run(run())

def test_phone_page_pairs_and_uses_cookie_authenticated_socket(browser, monkeypatch):
    import websockets

    from core import auth, http_server, ws_controller, win32_input
    from core.kiosk_supervisor import kiosk_supervisor

    events = []
    monkeypatch.setattr(win32_input, "handle_volume", lambda action: events.append(("volume", action)))
    monkeypatch.setattr(kiosk_supervisor, "process", SimpleNamespace(pid=12, poll=lambda: 0))
    monkeypatch.setattr(win32_input, "foreground_pid", lambda: 12)
    monkeypatch.setattr(win32_input, "cursor_window_pid", lambda: 12)
    monkeypatch.setattr(win32_input, "cursor_position", lambda: (200, 200))
    monkeypatch.setattr(win32_input, "move_physical", lambda x, y: events.append(("move", x, y)))
    monkeypatch.setattr(win32_input, "inject", lambda *entries: events.extend(e.mi.dwFlags for e in entries))

    async def run():
        handler = http_server.SmartTVHTTPRequestHandler
        with http_server.ReusableThreadingHTTPServer(("127.0.0.1", 0), handler) as http:
            port = http.server_port
            monkeypatch.setattr(auth, "HTTP_PORT", port)
            monkeypatch.setattr(ws_controller, "HTTP_PORT", port)

            worker = threading.Thread(target=http.serve_forever, daemon=True)
            worker.start()
            bridge = CDPControllerBridge(cdp_port=browser, http_port=port)
            reader = asyncio.create_task(bridge.run())
            try:
                async with websockets.serve(ws_controller.websocket_handler, "127.0.0.1", 0) as server:
                    ws_port = server.sockets[0].getsockname()[1]
                    monkeypatch.setattr(ws_controller, "WS_PORT", ws_port)
                    monkeypatch.setattr(http_server, "WS_PORT", ws_port)
                    assert await bridge.wait_connected(12)
                    # An earlier HTTPS run left the legacy Secure cookie.
                    stale = await bridge.request("Network.setCookie", {
                        "url": f"https://127.0.0.1:{port}/", "name": "momtv_session",
                        "value": "expired-https-token", "secure": True, "httpOnly": True,
                    })
                    assert stale["success"]
                    code = auth.pairing.issue()
                    assert await bridge.navigate(f"http://127.0.0.1:{port}/remote#pair={code}")
                    for _ in range(50):
                        if await bridge.evaluate("document.querySelector('#status-text')?.textContent === 'Connected'"):
                            break
                        await asyncio.sleep(0.1)
                    else:
                        pytest.fail("The phone page did not complete pairing and authentication")

                    assert await bridge.evaluate("location.hash") == ""
                    assert await bridge.evaluate(f"document.cookie.includes({auth.COOKIE!r})") is False
                    assert await bridge.evaluate("typeof RemoteApp.trackpad.cancel") == "function"
                    assert await bridge.evaluate("""(() => {
                        const doc = document.implementation.createHTMLDocument();
                        Object.defineProperty(doc, 'hidden', {value:false});
                        doc.body.append(document.getElementById('voice-panel').cloneNode(true));
                        const make = Function('document','location','return ' + createVoiceControl.toString())
                            (doc, {origin:'https://momtv.invalid'});
                        const mic = [], packets = [], toasts = [];
                        const port = {postMessage: msg => mic.push(msg)};
                        const socket = {ws:{ws:{port}},isConnected:true,
                            send: (packet, done) => { packets.push(packet); done?.({status:'ok',voice_action:'Volume down'}); return true; }};
                        const ui = make({socket, Toast:{show:msg=>toasts.push(msg)}});
                        ui.configure(true);
                        ui.open();
                        if (mic[0] !== 'mic:start:1:ta-IN') return false;
                        ui.audio('1','சத்தத்தை குறை');
                        ui.audio('1','stale');
                        if (ui.visible() || packets.length !== 1 || packets[0].cmd !== 'voice_text' ||
                            packets[0].text !== 'சத்தத்தை குறை' || !toasts[0].includes('Volume down')) return false;
                        ui.open(true);
                        doc.querySelector('[data-lang="en-IN"]').click();
                        if (mic.at(-1) !== 'mic:start:3:en-IN') return false;
                        ui.audio('3','open netflix');
                        if (!ui.visible() || packets[1].text !== 'open netflix') return false;
                        ui.close();
                        ui.localVideo();
                        return packets.at(-1).cmd === 'aethvyr_local';
                    })()""")
                    # The browser fallback must send exactly one real authenticated command.
                    await bridge.evaluate("""(() => {
                        window.SpeechRecognition = class {
                            start() {
                                if (this.lang !== 'ta-IN') throw Error('wrong locale');
                                const final = Object.assign([{transcript:'சத்தத்தை குறை'}], {isFinal:true});
                                this.onresult({results:[final]});
                                this.onend();
                            }
                            abort() {}
                        };
                        document.querySelector('#home-speak').click();
                    })()""")
                    for _ in range(40):
                        if ("volume", "down") in events:
                            break
                        await asyncio.sleep(.05)
                    assert events.count(("volume", "down")) == 1
                    events.clear()
                    assert len(ws_controller.CONNECTED_CLIENTS) == 1
                    assert await bridge.evaluate("document.querySelector('main').dataset.page") == "apps"
                    await bridge.evaluate("document.querySelector('#large-type').click()")
                    for width, height in [(320, 640), (390, 844), (844, 390)]:
                        await bridge.request("Emulation.setDeviceMetricsOverride",
                            dict(width=width, height=height, deviceScaleFactor=1, mobile=True))
                        await asyncio.sleep(.12)
                        assert await bridge.evaluate("document.documentElement.scrollWidth <= innerWidth")
                        if os.environ.get("MOMTV_LAYOUT_SCREENSHOTS"):
                            import base64
                            shot = await bridge.request("Page.captureScreenshot", {"format": "png"})
                            (ROOT / "build" / f"home-{width}.png").write_bytes(base64.b64decode(shot["data"]))
                    await bridge.request("Emulation.clearDeviceMetricsOverride")
                    assert await bridge.evaluate("RemoteApp.page('remote'); RemoteApp.back()")
                    assert await bridge.evaluate("!RemoteApp.back()")
                    await bridge.evaluate("document.querySelector('#large-type').click()")
                    assert await bridge.evaluate("(RemoteApp.mode.switch('trackpad'), true)")
                    location = await bridge.evaluate("""(() => {
                      const node = document.querySelector('#trackpad-card');
                      node.scrollIntoView();
                      const r = node.getBoundingClientRect();
                      return { x: Math.round(r.left + r.width / 3), y: Math.round(r.top + r.height / 2) };
                    })()""")

                    async def touch(kind, point=None):
                        await bridge.request("Input.dispatchTouchEvent", {
                            "type": kind, "touchPoints": [point] if point else [],
                        })

                    await touch("touchStart", location)
                    await touch("touchEnd")
                    await touch("touchStart", location)
                    await asyncio.sleep(0.21)
                    await touch("touchMove", {"x": location["x"] + 24, "y": location["y"]})
                    await touch("touchCancel")
                    for _ in range(20):
                        if len(events) >= 4 and events[-1] == 4:
                            break
                        await asyncio.sleep(0.05)
                    assert events[:3] == [2, 4, 2]
                    assert events[-1] == 4
                    await bridge.evaluate("RemoteApp.mode.switch('remote')")
                    assert await bridge.evaluate("RemoteApp.mode.current()") == "remote"
            finally:
                reader.cancel()
                await asyncio.gather(reader, return_exceptions=True)
                await bridge.stop()
                http.shutdown()
                worker.join()

    asyncio.run(run())


@pytest.mark.skipif(os.getenv("MOMTV_TEST_YOUTUBE") != "1", reason="Opt in to live YouTube TV searches")
def test_live_youtube_tv_play_next_and_replace(browser, monkeypatch):
    from core import ws_controller as ws
    from core.youtube_tv import TVPlayer

    async def run():
        bridge = CDPControllerBridge(cdp_port=browser)
        task = asyncio.create_task(bridge.run())
        try:
            assert await bridge.wait_connected(12)
            await bridge.request("Emulation.setDeviceMetricsOverride", dict(
                width=1280, height=720, deviceScaleFactor=1, mobile=False))
            monkeypatch.setattr(ws, "cdp_bridge", bridge)
            monkeypatch.setattr(ws, "kiosk_supervisor", SimpleNamespace(is_running=True))
            await ws.open_app("youtube")
            player = TVPlayer(bridge)
            previous = None
            for query in ["இளையராஜா பாட்டு", None, "tamil music"]:
                packet = ws.voice_packet({"text": query + " podu"})[0] if query else {"cmd": "youtube_next"}
                result = await ws.handle_websocket_message(packet, ws.RemoteInput(False))
                assert result["method"] == "tv_play"
                state = await player.state()
                assert state["video"] and state["video"] != previous
                previous = state["video"]
                for _ in range(40):
                    if await bridge.evaluate("""!!document.fullscreenElement &&
                        Array.from(document.querySelectorAll('video')).some(v => !v.paused && v.currentTime > 0)"""):
                        break
                    await asyncio.sleep(.25)
                else:
                    pytest.fail("No playing video in fullscreen")
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await bridge.stop()

    asyncio.run(run())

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
    monkeypatch.setattr(ws_controller.voice_windows, "volume", lambda action, amount: events.append(("volume", action)) or "Volume down")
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
                        ui.audio('1','சத்தத்தை','partial');
                        if (doc.getElementById('voice-partial').textContent !== 'சத்தத்தை') return false;
                        ui.audio('1','சத்தத்தை குறை');
                        if (packets.length || !ui.visible()) return false;
                        doc.getElementById('voice-done').click();
                        ui.audio('1','stale');
                        if (ui.visible() || packets.length !== 1 || packets[0].cmd !== 'voice_text' ||
                            packets[0].text !== 'சத்தத்தை குறை' || !toasts[0].includes('Volume down')) return false;
                        ui.open(true);
                        doc.querySelector('[data-lang="en-IN"]').click();
                        if (mic.at(-1) !== 'mic:start:3:en-IN') return false;
                        ui.audio('3','open netflix');
                        doc.getElementById('voice-done').click();
                        if (!ui.visible() || packets[1].text !== 'open netflix') return false;
                        ui.close();
                        ui.setApps([{id:'customer',name:'Lemon TV',url:'https://example.org'}]);
                        ui.open();
                        doc.getElementById('voice-teach').click();
                        doc.getElementById('voice-record').click();
                        ui.audio('5','என் சீரியல் போடு');
                        if (packets.length !== 2) return false;
                        doc.getElementById('voice-save').click();
                        doc.getElementById('voice-record').click();
                        ui.audio('6','என் சீரியல் போடு!');
                        doc.getElementById('voice-done').click();
                        if (packets.at(-1).learned_app !== 'customer') return false;
                        ui.open();
                        doc.getElementById('voice-teach').click();
                        doc.getElementById('voice-forget').click();
                        doc.getElementById('voice-record').click();
                        ui.audio('8','என் சீரியல் போடு');
                        doc.getElementById('voice-done').click();
                        if (packets.at(-1).learned_app) return false;
                        ui.type();
                        ui.audio('9','தமிழ்');
                        if (packets.at(-1).cmd==='voice_type') return false;
                        doc.getElementById('voice-draft').value+=' 123';
                        doc.getElementById('voice-done').click();
                        if (packets.at(-1).cmd!=='voice_type' || packets.at(-1).value!=='தமிழ் 123') return false;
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
                    for _ in range(25):
                        if await bridge.evaluate("document.querySelector('#voice-draft').value") == "சத்தத்தை குறை சத்தத்தை குறை":
                            break
                        await asyncio.sleep(.04)
                    else:
                        pytest.fail("Paused recognition did not append a second phrase")
                    assert not events
                    await bridge.evaluate("document.querySelector('#voice-done').click()")
                    for _ in range(40):
                        if ("volume", "down") in events:
                            break
                        await asyncio.sleep(.05)
                    assert events.count(("volume", "down")) == 1
                    events.clear()
                    await bridge.evaluate("""(() => {
                        let first=true;
                        window.SpeechRecognition = class {
                            start() {
                                if (!first) return;
                                first=false;
                                this.onresult({results:[Object.assign([{transcript:'volume down'}], {isFinal:true})]});
                            }
                            stop() {this.onend();}
                            abort() {}
                        };
                        document.querySelector('#voice-delay').value='2';
                        RemoteApp.speech.open(true);
                    })()""")
                    await asyncio.sleep(.5)
                    assert not events
                    for _ in range(60):
                        if ("volume","down") in events:
                            break
                        await asyncio.sleep(.05)
                    assert events.count(("volume","down")) == 1
                    await bridge.evaluate("RemoteApp.speech.close()")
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
                packet = ws.voice_packet({"text": "YouTube "+query + " podu"})[0] if query else ws.voice_packet({"text": "அடுத்தது போடு"})[0]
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


@pytest.mark.skipif(os.getenv("MOMTV_TEST_APP_LAUNCH") != "1", reason="Opt in to public streaming site smoke tests")
def test_streaming_app_launch(browser, monkeypatch):
    """Check navigation, not sign-in, protected playback or a website's challenge."""
    from core import ws_controller as ws
    from urllib.parse import urlsplit

    async def run():
        bridge = CDPControllerBridge(cdp_port=browser)
        task = asyncio.create_task(bridge.run())
        monkeypatch.setattr(ws, "cdp_bridge", bridge)
        monkeypatch.setattr(ws, "kiosk_supervisor", SimpleNamespace(is_running=True))
        try:
            assert await bridge.wait_connected(12)
            failures = []
            for phrase, host in [
                ("open the netflix app", "netflix.com"),
                ("ஓபன் ஜி 5", "zee5.com"),
                ("ஏர்டெல் எக்ஸ்ட்ரீம் ஓபன் பண்ணு", "airtelxstream.in"),
                ("நெட் மிரர் ஓபன் பண்ணுங்க", "net11.cc"),
                ("Jio Saavn app open pannu", "jiosaavn.com"),
            ]:
                packet, _ = ws.voice_packet({"text": phrase})
                assert packet["cmd"] == "launch"
                try:
                    await ws.handle_websocket_message(packet, ws.RemoteInput(False))
                    for _ in range(25):
                        origin = await bridge.evaluate("location.origin")
                        current = urlsplit(origin or "").hostname or ""
                        if current == host or current.endswith("." + host):
                            break
                        await asyncio.sleep(.2)
                    else:
                        failures.append((host, current))
                except ws.InputError as error:
                    failures.append((host, str(error)))
            assert not failures
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await bridge.stop()
    asyncio.run(run())


def test_customer_series_playback(browser, fixture_url, monkeypatch):
    from core import ws_controller as ws
    from core.site_player import SitePlayer
    url = fixture_url.replace("interaction.html", "series.html")
    apps = [dict(id="customer", name="Lemon", url=url)]
    monkeypatch.setattr(ws, "load_all_apps", lambda: apps)
    async def run():
        bridge = CDPControllerBridge(cdp_port=browser)
        task = asyncio.create_task(bridge.run())
        monkeypatch.setattr(ws, "cdp_bridge", bridge)
        monkeypatch.setattr(ws, "kiosk_supervisor", SimpleNamespace(is_running=True))
        try:
            assert await bridge.wait_connected(12)
            for spoken, expected in [("மலர் season 2", "malar season 2"), ("தென்றல்", "thendral")]:
                packet, _ = ws.voice_packet({"text": f"Lemon la {spoken} podu"})
                assert packet["query"] == expected
                assert (await ws.handle_websocket_message(packet, ws.RemoteInput(False)))["method"] == "site_play"
                assert await bridge.evaluate("location.search") == "?episode=8"
            search, _ = ws.voice_packet({"text": "Lemon la Evening Sun thedu"})
            assert (await ws.handle_websocket_message(search, ws.RemoteInput(False)))["method"] == "site_search"
            packet, _ = ws.voice_packet({"text": "Lemon la Evening Sun podu"})
            result = await ws.handle_websocket_message(packet, ws.RemoteInput(False))
            assert result["method"] == "site_play"
            assert await bridge.evaluate("location.search") == "?episode=12"
            # Player-only page with no episode controls must use the last series list.
            await bridge.evaluate("document.querySelectorAll('a').forEach(e=>e.remove())")
            for phrase, number in [("முந்தைய எபிசோட் போடு", 11), ("அடுத்தது போடு", 12)]:
                command = ws.voice_packet({"text": phrase})[0]
                result = await ws.handle_websocket_message(command, ws.RemoteInput(False))
                assert result["method"] == "episode"
                assert await bridge.evaluate("location.search") == f"?episode={number}"
            with pytest.raises(ws.InputError, match="No next episode"):
                await ws.handle_websocket_message(command, ws.RemoteInput(False))
            assert await bridge.evaluate("location.search") == "?episode=12"
            await bridge.evaluate("""document.querySelector('section').insertAdjacentHTML('afterbegin',
                '<a href="?episode=13" aria-label="Next episode">▶</a>')""")
            assert (await ws.handle_websocket_message(command, ws.RemoteInput(False)))["method"] == "episode"
            assert await bridge.evaluate("location.search") == "?episode=13"
            # A real CDP pointer overrides the keyboard highlight. No blind Enter on a paywall.
            await bridge.evaluate("""document.body.innerHTML = '<button class="focused" data-video-id="1">Play first</button><button data-video-id="2">Play second</button><button>Buy now</button><input type="search">';
                document.body.onclick=e=>window.chosen=e.target.innerText;""")
            target = dict(cmd="target",slot="selected",page=url)
            for index, expected in [(1,"Play second"),(0,"Play first")]:
                x,y = await bridge.evaluate(f"""(()=>{{const r=document.querySelectorAll('button')[{index}].getBoundingClientRect();return [r.x+3,r.y+3]}})()""")
                await bridge.request("Input.dispatchMouseEvent",{"type":"mouseMoved","x":x,"y":y})
                await ws.run_voice_action(target,False)
                assert await bridge.evaluate("window.chosen")==expected
            await bridge.evaluate("document.querySelector('input').focus()")
            await ws.handle_websocket_message(dict(cmd="voice_type",value="தமிழ் 123"),ws.RemoteInput(False))
            assert await bridge.evaluate("document.querySelector('input').value")=="தமிழ் 123"
            await bridge.evaluate("document.body.innerHTML='<button class=focused>Buy now</button>'")
            assert (await ws.run_voice_action(target,False))["clarify"]
            player = SitePlayer(bridge, url, "Evening Sun", True)
            await bridge.evaluate("""document.body.innerHTML = '<a href="/clips/example">Evening Sun</a><a href="https://example.org">Evening Sun</a><a href="/wrong">Evening Sun Promo</a>'""")
            assert (await player.step("results", True))["kind"] == "wait"
            await bridge.evaluate("""document.body.innerHTML = '<input type="password"><button>Latest Episode</button>'""")
            assert (await player.step("detail", True))["kind"] == "blocked"
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await bridge.stop()
    asyncio.run(run())


@pytest.mark.skipif(os.getenv("MOMTV_TEST_HOTSTAR") != "1", reason="Opt in to public Hotstar episode navigation")
def test_hotstar_latest_episode(browser, monkeypatch):
    from core import ws_controller as ws

    async def run():
        bridge = CDPControllerBridge(cdp_port=browser)
        task = asyncio.create_task(bridge.run())
        monkeypatch.setattr(ws, "cdp_bridge", bridge)
        monkeypatch.setattr(ws, "kiosk_supervisor", SimpleNamespace(is_running=True))
        try:
            assert await bridge.wait_connected(12)
            packet, _ = ws.voice_packet({"text": "ஹாட்ஸ்டார் ல பாண்டியன் ஸ்டோர்ஸ் போடு"})
            try:
                result = await ws.handle_websocket_message(packet, ws.RemoteInput(False))
                assert result["method"] == "site_play"
            except ws.InputError as exc:
                assert exc.code == "site_blocked"
            path = await bridge.evaluate("location.pathname")
            assert "/shows/pandian-stores" in path and path.endswith("/watch")
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await bridge.stop()
    asyncio.run(run())


def test_voice_media_and_previous_button(browser, fixture_url, monkeypatch):
    from core import ws_controller as ws
    from core.voice_player import perform

    async def run():
        bridge = CDPControllerBridge(cdp_port=browser)
        task = asyncio.create_task(bridge.run())
        monkeypatch.setattr(ws,"cdp_bridge",bridge)
        url = fixture_url.replace("interaction.html","series.html?episode=7")
        try:
            assert await bridge.wait_connected(12)
            assert await bridge.navigate(url)
            for _ in range(50):
                if await bridge.evaluate("document.querySelector('video')?.currentTime > 0"):
                    break
                await asyncio.sleep(.1)
            # Native players may deliberately hide their video surface from accessibility APIs.
            await bridge.evaluate("document.querySelector('video').setAttribute('aria-hidden','true')")
            for phrase, paused in [("pause",True),("pause",True),("play",False),("play",False)]:
                await ws.run_voice_action(ws.voice_intents.route(phrase),False)
                assert await bridge.evaluate("document.querySelector('video').paused") is paused
            # The canvas fixture supplies a live MediaStream. Chromium silently
            # ignores rate changes on it. A detached media element accepts the rate.
            with pytest.raises(ws.InputError,match="does not support changing speed"):
                await ws.run_voice_action(ws.voice_intents.route("speed 1.5"),False)
            await bridge.evaluate("document.querySelector('video').srcObject=null")
            await ws.run_voice_action(ws.voice_intents.route("speed 1.5"),False)
            assert await bridge.evaluate("document.querySelector('video').playbackRate")==1.5
            await bridge.evaluate("""document.body.insertAdjacentHTML('beforeend',
                '<button aria-label="Previous video" onclick="window.moved=true">Back one</button>')""")
            assert await perform(bridge,{"action":"previous"})
            assert await bridge.evaluate("window.moved")
            assert not await perform(bridge,{"slot":"selected","page":"https://other.example/"})
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await bridge.stop()
    asyncio.run(run())


@pytest.mark.skipif(os.getenv("MOMTV_TEST_YOUTUBE") != "1", reason="Opt in to live YouTube TV selection")
def test_tamil_pointer_and_dpad_on_youtube_tv(browser, monkeypatch):
    from core import ws_controller as ws, voice_context
    from core.youtube_tv import TVPlayer

    async def run():
        bridge = CDPControllerBridge(cdp_port=browser)
        task = asyncio.create_task(bridge.run())
        monkeypatch.setattr(ws, "cdp_bridge", bridge)
        try:
            assert await bridge.wait_connected(12)
            player = TVPlayer(bridge)
            for dpad in (False, True):
                assert await bridge.navigate("https://www.youtube.com/tv")
                await player.search("tamil music")
                await asyncio.sleep(.6)
                target = await bridge.evaluate("""(() => {
                  const cards=[...document.querySelectorAll('ytlr-search-results yt-lockup-view-model,ytlr-search-results ytlr-tile-renderer')];
                  const e=cards.find(el=>{
                    const r=el.getBoundingClientRect();
                    return r.width>60 && r.x>=0 && r.x+50<innerWidth && r.y+40<innerHeight &&
                      !el.matches('.zylon-focus') && !el.querySelector('.zylon-focus') &&
                      !el.closest('ytlr-ad-slot-renderer,ytlr-promoted-video-renderer') &&
                      /[0-9]+:[0-9]+/.test(el.innerText);
                  });
                  if (!e) return null;
                  const r=e.getBoundingClientRect();
                  return {x:r.x+50,y:r.y+40,title:e.innerText.trim().slice(0,90)};
                })()""")
                assert target
                await bridge.request("Input.dispatchMouseEvent",dict(type="mouseMoved",x=target["x"],y=target["y"]))
                if dpad:
                    await bridge.dispatch_key("right")
                    await asyncio.sleep(.4)
                    await bridge.dispatch_key("left")
                    await asyncio.sleep(.4)
                state = await player.state()
                expected = state["title"] if dpad else target["title"]
                packet = await voice_context.Conversation().resolve(ws.voice_packet({"text":"இதை போடு"})[0],bridge,ws.load_all_apps())
                assert packet["cmd"]=="target"
                result = await ws.run_voice_action(packet,False)
                assert result["feedback"]=="Opened "+expected
                for _ in range(48):
                    if await bridge.evaluate("Array.from(document.querySelectorAll('video')).some(v=>!v.paused && v.currentTime>0)"):
                        break
                    await asyncio.sleep(.25)
                else:
                    pytest.fail("YouTube selection did not start playing")
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)
            await bridge.stop()
    asyncio.run(run())


@pytest.mark.skipif(os.getenv("MOMTV_TEST_SELECTION") != "1", reason="Opt in to signed-out public player selection")
@pytest.mark.parametrize("service", ["netflix", "hotstar"])
def test_public_tamil_selection(browser, monkeypatch, service):
    """Use only public trailer cards or Hotstar's public episode link. Never sign in."""
    from core import ws_controller as ws, voice_context
    netflix = service == "netflix"
    url = ("https://www.netflix.com/in/title/80057281" if netflix else
           "https://www.hotstar.com/in/explore?search_query=Pandian%20Stores")
    selector = ('[data-uia="video-card-container"]' if netflix else
                'a[href*="/shows/pandian-stores"][href*="/watch"]')

    async def run():
        bridge = CDPControllerBridge(cdp_port=browser)
        task = asyncio.create_task(bridge.run())
        monkeypatch.setattr(ws,"cdp_bridge",bridge)
        try:
            assert await bridge.wait_connected(12)
            for dpad in (False,True):
                assert await bridge.navigate(url)
                for _ in range(50):
                    if await bridge.evaluate(f"""document.querySelector('{selector}')?.clientWidth>0"""):
                        break
                    await asyncio.sleep(.25)
                await asyncio.sleep(.6)
                if dpad:
                    await bridge.dispatch_key("down")
                    if netflix:
                        await bridge.dispatch_key("right")
                    assert await bridge.evaluate(f"""document.activeElement.matches('{selector}')""")
                else:
                    point=await bridge.evaluate(f"""(()=>{{
                      const el=document.querySelector('{selector}');
                      el.scrollIntoView({{block:'center',behavior:'instant'}});
                      const r=el.getBoundingClientRect();return [r.x+20,r.y+20]
                    }})()""")
                    assert point
                    await bridge.request("Input.dispatchMouseEvent",dict(type="mouseMoved",x=point[0],y=point[1]))
                await asyncio.sleep(.3)
                packet=await voice_context.Conversation().resolve(ws.voice_packet({"text":"இதை போடு"})[0],bridge,ws.load_all_apps())
                assert packet["cmd"]=="target"
                try:
                    reply=await ws.run_voice_action(packet,False)
                    assert not reply.get("clarify")
                except ws.InputError as exc:
                    assert not netflix and exc.code=="site_blocked"
                if netflix:
                    for _ in range(32):
                        if await bridge.evaluate("document.querySelector('[role=dialog] video')?.currentTime>0"):
                            break
                        await asyncio.sleep(.25)
                    else:
                        pytest.fail("Netflix trailer did not start")
                    for verb in ["pause","play"]:
                        await ws.run_voice_action(ws.voice_intents.route(verb),False)
                        assert await bridge.evaluate("document.querySelector('[role=dialog] video').paused") == (verb=="pause")
                else:
                    path=await bridge.evaluate("location.pathname")
                    assert "/shows/pandian-stores" in path and path.endswith("/watch")
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)
            await bridge.stop()
    asyncio.run(run())

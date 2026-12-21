import asyncio
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading

import pytest

from core import aethvyr
from core.cdp_bridge import CDPControllerBridge
from core.input_protocol import InputError
from tests.test_browser import browser


def test_popup_only_accepts_supported_actions():
    for request in ({"action": "setup"}, {"action": "set", "key": "unknown", "value": "1"},
                    {"action": "launch", "token": "x" * 65}):
        with pytest.raises(InputError):
            aethvyr.popup_request(request)


@pytest.mark.parametrize("version", ["2.10.6", "3.0.1", "3.1.0"])
def test_rejects_other_player_versions(monkeypatch, tmp_path, version):
    monkeypatch.setenv("MOMTV_AETHVYR_PATH", str(tmp_path))
    (tmp_path / "popup").mkdir()
    (tmp_path / "popup/popup.html").touch()
    (tmp_path / "manifest.json").write_text(json.dumps({
        "short_name": "Aethvyr", "manifest_version": 3, "version": version,
    }))
    assert aethvyr.configured_extension() is None


@pytest.mark.parametrize("browser", ["aethvyr"], indirect=True)
def test_kiosk_with_real_aethvyr(browser, tmp_path, monkeypatch):
    media = os.environ.get("MOMTV_TEST_AETHVYR_MEDIA")
    if not media or not Path(media).is_file():
        pytest.skip("Set MOMTV_TEST_AETHVYR_MEDIA to a local WebM fixture")
    monkeypatch.setenv("MOMTV_AETHVYR_PATH", str(tmp_path / "aethvyr"))
    extension = aethvyr.configured_extension()
    (tmp_path / "video.webm").write_bytes(Path(media).read_bytes())
    (tmp_path / "watch.html").write_text(
        '<video controls autoplay muted loop width="640" height="360" src="/video.webm"></video>',
        encoding="utf-8",
    )

    async def run(url):
        bridge = CDPControllerBridge(cdp_port=browser)
        client = aethvyr.AethvyrClient(bridge)
        worker = asyncio.create_task(bridge.run())
        try:
            assert await bridge.wait_connected(12)
            assert await bridge.navigate(url)
            assert extension is not None
            listing = (await client.dispatch("aethvyr_popup", {"action": "scan"}))["result"]
            assert listing["classic"] and listing["streams"] and listing["fields"]
            assert listing["native"]
            for action, value in [("mode", "light"), ("cinema", None), ("shade", "dark"),
                                  ("cinema", None), ("mode", "original")]:
                result = (await client.dispatch("aethvyr_popup", {"action": action, "value": value}))["result"]
                if value:
                    assert result["native"][action] == value
            with pytest.raises(InputError, match="Video changed"):
                await client.dispatch("aethvyr_popup", {"action": "launch", "token": "expired"})
            result = await client.dispatch("aethvyr_popup", {
                "action": "launch", "token": listing["streams"][0]["token"],
            })
            assert not result["result"]["fallback"]
            for _ in range(50):
                if await bridge.evaluate("!!document.querySelector('iframe[src^=\"chrome-extension://\"]')"):
                    break
                await asyncio.sleep(.1)
            else:
                pytest.fail("Aethvyr player did not mount")
            await bridge.request("Page.addScriptToEvaluateOnNewDocument", {"source": """
                window.showOpenFilePicker = async () => {
                    window.chooserOpened = true;
                    throw new DOMException('cancel', 'AbortError');
                };
            """})
            await client.dispatch("aethvyr_local", {})
            assert await bridge.evaluate("window.chooserOpened")
            node = await bridge.request("Runtime.evaluate", {"expression": """
                document.getElementById('velostream-host').shadowRoot.querySelector('input[accept^="video/"]')
            """})
            await bridge.request("DOM.setFileInputFiles", {"objectId": node["result"]["objectId"],
                                                          "files": [str(tmp_path / "video.webm")]})
            for _ in range(50):
                if await bridge.evaluate("""Array.from(document.getElementById('velostream-host').shadowRoot
                        .querySelectorAll('video')).some(v => v.readyState >= 2 && v.currentSrc.startsWith('blob:'))"""):
                    break
                await asyncio.sleep(.1)
            else:
                pytest.fail("Local video did not load")
        finally:
            worker.cancel()
            await asyncio.gather(worker, return_exceptions=True)
            await bridge.stop()

    handler = partial(SimpleHTTPRequestHandler, directory=tmp_path)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            asyncio.run(run(f"http://127.0.0.1:{server.server_port}/watch.html"))
        finally:
            server.shutdown()
            thread.join()


def test_missing_aethvyr_keeps_website_playback(monkeypatch, tmp_path):
    monkeypatch.setenv("MOMTV_AETHVYR_PATH", str(tmp_path / "missing"))
    assert aethvyr.configured_extension() is None


def test_browser_defaults_for_regular_sites():
    settings = CDPControllerBridge._user_agent_settings
    assert settings("https://www.youtube.com/tv")["platform"] == "Tizen"
    for url in ("https://net11.cc/", "https://example.com/?next=youtube.com/tv", "http://localhost:8765/tv"):
        assert settings(url) == {"userAgent": ""}

"""Text-only TV controls, independent of the phone's speech service."""
import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from core import ws_controller as ws
from core.input_protocol import InputError
from core.voice_intents import normalize, route
from core.youtube_tv import URL


@pytest.mark.parametrize("phrase, action", [
    ("sathatha kura", "down"), ("volume a kammi pannu", "down"),
    ("sound a yethu", "up"), ("சத்தத்தை குறை", "down"),
    ("சத்தத்தை கொஞ்சம் குறை", "down"), ("volume kootu", "up"),
    ("Please VOLume DOWN, pannungga!", "down"), ("சவுண்ட் கொறைங்க", "down"),
    ("வால்யூம் கொஞ்சம் ஏத்துங்க", "up"), ("sound off", "mute"),
    ("சத்தம் நிறுத்து", "mute"), ("மியூட்", "mute"), ("silent", "mute"),
])
def test_volume(phrase, action):
    assert route(phrase) == {"cmd": "volume", "action": action}


@pytest.mark.parametrize("phrase, app", [
    ("Netflix podu", "netflix"), ("YouTube போடு", "youtube"),
    ("நெட்பிளிக்ஸ் ஓபன் பண்ணு", "netflix"), ("hot star", "hotstar"),
    ("யூடியூப்", "youtube"), ("open netflx", "netflix"), ("ஜியோசாவ்ன்", "jiosaavn"),
])
def test_launch(phrase, app):
    assert route(phrase) == {"cmd": "launch", "app": app}


@pytest.mark.parametrize("phrase,key", [
    ("please pause", "pause"), ("நிறுத்துங்க", "pause"), ("stop", "pause"),
    ("ப்ளே பண்ணு", "play"), ("play", "play"), ("ஓட்டு", "play"),
    ("resume", "play"), ("பின்னாடி", "back"), ("go back", "back"),
])
def test_key(phrase, key):
    assert route(phrase) == {"cmd":"key", "key": key}


def test_titles_and_fallback():
    assert route("Ilaiyaraaja songs podu") == {"cmd":"youtube_play", "query":"ilaiyaraaja songs"}
    assert route("யூடியூப்ல இளையராஜா பாட்டு போடு") == {"cmd":"youtube_play", "query":"இளையராஜா பாட்டு"}
    assert route("Hotstar la Pandian Stores podu") == {
        "cmd":"search", "destination":"hotstar", "query":"pandian stores"}
    assert route("தமிழ் செய்திகள்") == {"cmd":"search", "destination":"youtube", "query":"தமிழ் செய்திகள்"}
    assert route("TV முகப்பு") == {"cmd":"home"}
    assert route("அடுத்தது போடு") == {"cmd":"youtube_next"}
    assert route("please")["query"] == "please"
    assert normalize("TV, கொஞ்சம் Sound LA பண்ணுங்க!") == "sound"
    with pytest.raises(InputError):
        ws.voice_packet({"text":"  "})


def test_custom_alias_and_url(monkeypatch):
    apps = [dict(id="myfilms", name="My films", aliases=["படங்கள்"], url="https://example.org",
                 search_path="/find?title={query}")]
    monkeypatch.setattr(ws, "load_all_apps", lambda: apps)
    command = route("படங்கள் ல old films காட்டு", apps)
    assert command["destination"] == "myfilms"
    assert ws.search_url("myfilms", command["query"]) == "https://example.org/find?title=old%20films"


def test_cold_launch_and_button_share_tv_url(monkeypatch, caplog):
    kiosk = SimpleNamespace(is_running=False, start=Mock())
    bridge = SimpleNamespace(wait_connected=AsyncMock(return_value=True), navigate=AsyncMock(return_value=True))
    monkeypatch.setattr(ws, "kiosk_supervisor", kiosk)
    monkeypatch.setattr(ws, "cdp_bridge", bridge)
    with caplog.at_level(logging.INFO):
        packet, label = ws.voice_packet({"text":"YouTube போடு"})
    assert "[VOICE]" in caplog.text and label == "Open youtube"
    asyncio.run(ws.handle_websocket_message(packet, ws.RemoteInput(False)))
    kiosk.start.assert_called_once_with(initial_url="about:blank")
    bridge.wait_connected.assert_awaited_once()
    bridge.navigate.assert_awaited_once_with(URL)
    kiosk.is_running = True
    asyncio.run(ws.open_app("https://youtube.com/"))
    assert bridge.navigate.await_args.args == (URL,)

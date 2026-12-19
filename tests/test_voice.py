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
    assert route("Ilaiyaraaja songs podu") == {"cmd":"context_query","play":True, "query":"ilaiyaraaja songs"}
    assert route("யூடியூப்ல இளையராஜா பாட்டு போடு") == {"cmd":"youtube_play", "query":"இளையராஜா பாட்டு"}
    assert route("Hotstar la Pandian Stores podu") == {
        "cmd":"site_play", "destination":"hotstar", "query":"pandian stores", "latest":False}
    assert route("தமிழ் செய்திகள்")["cmd"] == "clarify"
    assert route("TV முகப்பு") == {"cmd":"home"}
    assert route("அடுத்தது போடு") == {"cmd":"episode", "direction":"next"}
    assert route("please")["cmd"] == "clarify"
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
    assert "[VOICE]" in caplog.text and label == "Open YouTube TV"
    asyncio.run(ws.handle_websocket_message(packet, ws.RemoteInput(False)))
    kiosk.start.assert_called_once_with(initial_url="about:blank")
    bridge.wait_connected.assert_awaited_once()
    bridge.navigate.assert_awaited_once_with(URL)
    kiosk.is_running = True
    asyncio.run(ws.open_app("https://youtube.com/"))
    assert bridge.navigate.await_args.args == (URL,)


@pytest.mark.parametrize("phrase, app", [
    ("Jarvis, open the Netflix app", "netflix"),
    ("Netflix app open pannu", "netflix"),
    ("நெட்ஃப்ளிக்ஸ் திறந்து விடு", "netflix"),
    ("can you open netflix for me", "netflix"),
    ("ஓபன் ஜி 5", "zee5"), ("ஜீ ஃபைவ் போடு", "zee5"),
    ("ஏர்டெல் எக்ஸ்ட்ரீம் ஓபன் பண்ணு", "airtelxstream"),
    ("open airtel extreme", "airtelxstream"),
    ("நெட் மிரர் ஓபன் பண்ணுங்க", "netmirror"),
    ("ஜியோ சாவன் திற", "jiosaavn"), ("open amazon prime", "primevideo"),
    ("சன் நெக்ஸ்ட் போடு", "sunnxt"), ("sony live app open", "sonyliv"),
])
def test_conversational_launch(phrase, app):
    assert route(phrase) == {"cmd":"launch","app":app}


def test_customer_catalog(tmp_path, monkeypatch):
    from core import apps_manager as store
    monkeypatch.setattr(store, "CUSTOM_APPS_FILE", str(tmp_path / "apps.json"))
    monkeypatch.setattr(store, "APP_SHORTCUTS", store.APP_SHORTCUTS.copy())
    created = store.save_custom_app(dict(name="Lemon Shows – Watch Series", url="https://citrus.example/watch",
                                         aliases=["என் நிகழ்ச்சி", "kutty serial"]))
    assert created["status"] == "ok"
    app_id = created["app"]["id"]
    apps = store.load_all_apps()
    for phrase in ("open lemon shows", "Citrus app open", "என் நிகழ்ச்சி போடு", "kutty serial open pannu"):
        assert route(phrase, apps) == {"cmd":"launch","app":app_id}
    packet, _ = ws.voice_packet({"text":"lemonade","learned_app":app_id}, apps)
    assert packet == {"cmd":"launch","app":app_id}
    assert ws.voice_packet({"text":"lemonade","learned_app":"https://invalid.example"}, apps)[0]["cmd"] == "clarify"


def test_followups(monkeypatch):
    from core import voice_context as ctx
    apps = ws.load_all_apps()
    state = {"page": ctx.HOME, "tiles": ["youtube","local","netflix"], "selected":"local"}
    bridge = SimpleNamespace(evaluate=AsyncMock(return_value=state))
    session = ctx.Conversation()
    def request(phrase):
        return asyncio.run(session.resolve(route(phrase, apps), bridge, apps))
    assert request("open the app on the right")["app"] == "netflix"
    assert request("இரண்டாவது ஆப் திற") == {"cmd":"aethvyr_local"}
    assert request("open this") == {"cmd":"aethvyr_local"}
    state.update(page="https://www.netflix.com/watch", title="The Office", playback="playing")
    assert "The Office" in request("இது என்ன படம்")["answer"]
    assert request("open this")["cmd"] == "target"
    assert request("same thing on Netflix")["cmd"] == "answer"
    session.remember(route("play the office on youtube"))
    assert request("same thing on Netflix") == dict(cmd="search",destination="netflix",query="the office")
    session.remember(route("sound a yethu"))
    assert request("இன்னும் கொஞ்சம்") == dict(cmd="volume",action="up")
    monkeypatch.setattr(ctx, "monotonic", lambda: session.control[0]+91)
    assert request("again")["cmd"] == "answer"
    assert request("same on hotstar")["cmd"] == "answer"


def test_latest_and_search_only():
    for text in ("Hotstar la Pandian Stores latest episode podu",
                 "play the latest episode of Pandian Stores on Hotstar"):
        assert route(text) == dict(cmd="site_play", destination="hotstar", query="pandian stores", latest=True)
    assert route("ஹாட்ஸ்டார் ல பாண்டியன் ஸ்டோர்ஸ் போடு")["cmd"] == "site_play"
    assert route("Hotstar la Pandian Stores thedu")["cmd"] == "search"
    assert route("play The Office on Netflix")["query"] == "the office"


@pytest.mark.parametrize("phrase, direction", [
    ("முந்தைய எபிசோட் போடு", "previous"), ("அடுத்தது போடு", "next"),
    ("play the previous episode", "previous"), ("adutha episode podu", "next"),
    ("Hotstar la mundhaya episode podu", "previous"), ("play the next one", "next"),
])
def test_current_episode(phrase, direction):
    action = route(phrase)
    assert action["cmd"] == "episode" and action["direction"] == direction
    assert action.get("destination") == ("hotstar" if "Hotstar" in phrase else None)


def test_episode_titles_and_url_encoding():
    assert route("next app")["cmd"] == "tile"
    assert route("play The Next Karate Kid")["cmd"] == "context_query"
    assert ws.search_url("hotstar", "A + B").endswith("A%20%2B%20B")
    assert ws.search_url("netflix", "Black Mirror").endswith("Black%20Mirror")


def test_site_specific_spellings():
    assert ws.site_title("hotstar", "பாண்டியன் ஸ்டோர்ஸ்", None) == "Pandian Stores"
    assert ws.site_title("customer", "மலர்", {}) == "மலர்"
    assert ws.site_title("customer", "மலர்", {"title_aliases": {"மலர்": "Malar"}}) == "Malar"


@pytest.mark.parametrize("url", ["https://example.com/watch", "https://www.hotstar.com.other.org/watch",
                                  "https://www.youtube.com/tv"])
def test_named_episode_never_changes_apps(monkeypatch, url):
    bridge = SimpleNamespace(focus=AsyncMock(return_value=True), evaluate=AsyncMock(return_value=url))
    monkeypatch.setattr(ws, "cdp_bridge", bridge)
    packet = route("Hotstar la previous episode podu")
    with pytest.raises(InputError, match="requested TV app"):
        asyncio.run(ws.handle_websocket_message(packet, ws.RemoteInput(False)))
    bridge.evaluate.assert_awaited_once_with("location.href")


@pytest.mark.parametrize("phrase, expected", [
    ("Netflix la சிறகடிக்க ஆசை podu", "siragadikka aasai"),
    ("யூடியூப்ல தமிழ் செய்திகள் தேடு", "thamizh seythigal"),
    ("Lemon la மலர் season 2 podu", "malar season 2"),
    ("YouTube இளையராஜா பாட்டு போடு", "ilaiyaraajaa paattu"),
    ("ஹாட்ஸ்டார் ல பாண்டியன் ஸ்டோர்ஸ் போடு", "Pandian Stores"),
])
def test_automatic_voice_title(phrase, expected):
    apps = [dict(id="lemon", name="Lemon", url="https://example.org")]
    packet, _ = ws.voice_packet({"text": phrase}, apps)
    assert packet["query"] == expected
    assert packet["original_query"] == route(phrase, apps)["query"]


def test_unicode_and_mixed_title():
    import unicodedata
    from core.tanglish import tanglish
    assert tanglish(unicodedata.normalize("NFD", "கோவில் S௨")) == "kovil S2"
    assert tanglish("The Office 2026") == "The Office 2026"
    assert tanglish("விஜய் Live ௨") == "vijay Live 2"


def test_voice_alias_is_optional_and_local():
    apps = [dict(id="lemon", name="Lemon", url="https://example.org", title_aliases={"மலர்": "Flower"})]
    packet, _ = ws.voice_packet({"text": "Lemon la மலர் podu"}, apps)
    assert packet["query"] == "Flower"
    assert ws.voice_search(dict(cmd="search", destination="netflix", query=packet["original_query"]), apps)["query"] == "malar"


@pytest.mark.parametrize("text, expected", [
    ("volume 50 வை", dict(cmd="volume",action="set",amount=50)),
    ("volume kammi pannu 20 points",dict(cmd="volume",action="down",amount=20)),
    ("sound 30 increase pannu",dict(cmd="volume",action="up",amount=30)),
    ("வால்யூம் ஐம்பது வை",dict(cmd="volume",action="set",amount=50)),
    ("volume 101",dict(cmd="clarify",answer="Choose one volume between 0 and 100.")),
    ("unmute",dict(cmd="volume",action="unmute")),
    ("close all apps",dict(cmd="home")),
    ("come outside",dict(cmd="key",key="back")),
    ("play that",dict(cmd="tile",slot="selected")),
    ("play second video",dict(cmd="tile",slot="second")),
    ("rewind 30 seconds",dict(cmd="media",action="seek",value=-30)),
    ("speed 1.5",dict(cmd="media",action="speed",value=1.5)),
    ("open aethvyr settings",dict(cmd="phone",page="settings")),
    ("aethvyr default speed 1.5",dict(cmd="aethvyr_popup",action="set",key="defaultSpeed",value="1.5")),
    ("aethvyr auto resume off",dict(cmd="aethvyr_popup",action="set",key="autoResume",value="false")),
    ("play with aethvyr",dict(cmd="stream")),
])
def test_assistant_controls(text,expected):
    assert route(text)==expected


def test_active_site_context():
    from core.voice_context import resolve_screen, HOME
    apps = ws.load_all_apps()+[dict(id="lemon",name="Lemon",url="https://lemon.example/")]
    assert route("just talking to someone")["cmd"]=="clarify"
    request = route("மலர் போடு",apps)
    assert resolve_screen(request,{"page":HOME},apps)["cmd"]=="clarify"
    for name,host in [("lemon","lemon.example"),("hotstar","www.hotstar.com"),("youtube","www.youtube.com")]:
        state = {"page":"https://"+host+"/tv"}
        packet = ws.voice_search(resolve_screen(request,state,apps),apps)
        assert packet["destination"]==name and packet["query"]=="malar"
        assert packet["cmd"]==("youtube_play" if name=="youtube" else "site_play")
        assert resolve_screen(route("play this"),state,apps)["cmd"]=="target"
        assert resolve_screen(route("what application is this"),state,apps)["answer"]

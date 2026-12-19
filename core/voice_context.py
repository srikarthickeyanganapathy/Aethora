"""Short, per-phone references for the model-free TV remote."""
import asyncio
from time import monotonic
from urllib.parse import urlsplit

from core.config import TV_URL

# These shortcuts are available by voice even when the user hasn't added a tile.
SERVICES = {
    "jiosaavn": ("JioSaavn", "https://www.jiosaavn.com/"),
    "primevideo": ("Prime Video", "https://www.primevideo.com/"),
    "sonyliv": ("Sony LIV", "https://www.sonyliv.com/"),
    "sunnxt": ("Sun NXT", "https://www.sunnxt.com/"),
}
HOME = TV_URL.partition("?")[0]
SNAPSHOT = """(() => {
  const blocked = document.querySelector('.modal-overlay.active,#screensaver.active');
  const overlay = document.querySelector('#velostream-host')?.shadowRoot?.querySelector('video');
  const videos = [...document.querySelectorAll('video')].filter(v => v.currentSrc && v.clientWidth > 100 &&
    (location.hostname!=='www.netflix.com' || !location.pathname.includes('/title/') ||
     v.closest('[role=dialog],.nf-player-container')));
  const video = overlay || videos.find(v=>!v.paused) || videos[0];
  return {page: location.origin + location.pathname, overlay: !!overlay,
    tiles: blocked ? [] : [...document.querySelectorAll('#app-track .app-slot')].slice(0,100).map(e=>e.dataset.appId),
    selected: blocked ? null : document.querySelector('#app-track .app-slot.focused')?.dataset.appId,
    playback: video ? (video.paused ? 'paused' : 'playing') : '',
    title: video ? navigator.mediaSession?.metadata?.title?.slice(0,90) : ''};
})()"""


def catalog(apps):
    result = {a.get("id") or a.get("app"): (a.get("name", ""), a["url"]) for a in apps if a.get("url")}
    return {**SERVICES, **result, "local": ("Local videos", "")}


def label(packet, apps):
    key = packet.get("app") or packet.get("destination")
    title = catalog(apps).get(key, (key or "", ""))[0]
    return {
        "volume": "Volume " + packet.get("action", ""),
        "power": packet.get("action", "").replace("_", " ").capitalize(),
        "media": packet.get("action", "").replace("_", " ").capitalize(),
        "aethvyr_popup": "Aethvyr " + packet.get("action", ""),
        "stream": "Play with Aethvyr", "phone": "Open " + packet.get("page","").capitalize(),
        "target": "Open selection",
        "key": packet.get("key", "").replace("_", " ").capitalize(),
        "episode": "Next episode" if packet.get("direction") == "next" else "Previous episode",
        "site_play": "Finding " + packet.get("query", "") + " on " + title,
        "launch": "Open " + title, "search": "Search " + title,
        "home": "TV Home", "youtube_next": "Next video", "youtube_play": "Play on YouTube TV",
        "aethvyr_local": "Choose a local video", "stop_listening": "Listening stopped",
    }.get(packet["cmd"], packet.get("answer", "Checking TV…"))


def answer(message):
    return {"cmd": "answer", "answer": message}


def resolve_screen(request, state, apps):
    names = catalog(apps)
    page = state.get("page", "")
    if request["cmd"] == "screen" and (state.get("overlay") or
            (page.startswith("chrome-extension://") and page.endswith("/player/player.html"))):
        return answer(" · ".join(v for v in ("Aethvyr",state.get("playback"),state.get("title")) if v))
    if request["cmd"] == "context_query" and page == HOME:
        return dict(cmd="clarify", answer="Which app? Add YouTube, Hotstar or another app name.")
    if page == HOME and request.get("destination"):
        return dict(cmd="clarify",answer="Open that app and highlight a video first.")
    if page == HOME:
        tiles = state.get("tiles") or []
        current = state.get("selected")
        if request["cmd"] == "screen":
            return answer("TV Home" + (" · " + names[current][0] if current in names else ""))
        i = tiles.index(current) if current in tiles else None
        positions = {"first": 0, "second": 1, "third": 2, "last": len(tiles)-1}
        if i is not None:
            positions.update(selected=i, left=i-1, right=i+1)
        index = positions.get(request["slot"], -1)
        if 0 <= index < len(tiles) and tiles[index] in names:
            key = tiles[index]
            return {"cmd": "aethvyr_local"} if key == "local" else {"cmd": "launch", "app": key}
        return answer("Choose a visible app on TV Home.")

    host = urlsplit(page).hostname
    for key, (name, url) in names.items():
        domain = (urlsplit(url).hostname or "").removeprefix("www.")
        if domain and host and host.removeprefix("www.") == domain and urlsplit(page).port == urlsplit(url).port:
            if request["cmd"] == "context_query":
                cmd = ("youtube_play" if key == "youtube" else "site_play") if request["play"] else "search"
                return dict(cmd=cmd,destination=key,query=request["query"])
            if request["cmd"] == "tile":
                if request.get("destination") not in (None,key):
                    return dict(cmd="clarify",answer="Open that app and highlight a video first.")
                return dict(cmd="target", slot=request["slot"], page=page)
            return answer(" · ".join(v for v in (name, state.get("playback"), state.get("title")) if v))
    return answer("No supported TV app is visible.")


class Conversation:
    """Remember only the last requested title and repeatable control, for 90 seconds."""
    def __init__(self):
        self.query = self.control = None

    def remember(self, packet):
        now = monotonic()
        if packet["cmd"] in {"search", "youtube_play", "site_play"}:
            self.query = now, packet.get("original_query", packet["query"])
        if (packet.get("action") in {"up", "down"} or packet.get("key") in {"forward", "rewind"}
                or packet["cmd"] in {"episode", "youtube_next"}):
            self.control = now, packet.copy()
        else:
            self.control = None

    async def resolve(self, packet, bridge, apps):
        cmd = packet["cmd"]
        if cmd == "same_query":
            if self.query and monotonic() - self.query[0] < 90:
                return {"cmd": "search", "destination": packet["destination"], "query": self.query[1]}
            return answer("Say the title to search for first.")
        if cmd == "repeat":
            if self.control and monotonic() - self.control[0] < 90:
                return self.control[1].copy()
            return answer("Say volume up, down, rewind, forward or next first.")
        if cmd in {"tile", "screen", "context_query"}:
            try:
                state = await asyncio.wait_for(bridge.evaluate(SNAPSHOT), 1)
                result = resolve_screen(packet, state or {}, apps)
                if cmd != "screen" and result["cmd"] == "answer":
                    return dict(cmd="clarify", answer="Choose an app or highlight a video first.")
                return result
            except (TimeoutError, TypeError, KeyError, ValueError, AttributeError):
                return answer("TV screen unavailable. Try saying the app name.")
        return packet

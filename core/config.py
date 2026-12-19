"""
core/config.py — Central Configuration & System Constants
Responsibilities: Ports, environment paths, default schemas, MIME types, and keycode mappings.
"""

import os
import secrets
import socket
import sys

__all__ = [
    "HTTP_PORT",
    "WS_PORT",
    "CDP_PORT",
    "TEST_MODE",
    "AUTH_TOKEN",
    "BASE_DIR",
    "BRAVE_PROFILE_DIR",
    "TV_URL",
    "SMART_TV_UA",
    "BROWSER_CANDIDATES",
    "DEFAULT_APPS",
    "CUSTOM_APPS_FILE",
    "MIME_TYPES",
    "ALLOWED_STATIC_FILES",
    "ALLOWED_STATIC_DIRS",
    "KEY_TABLE",
    "VK_MAP",
    "CDP_KEY_MAP",
]

# Network & Debugging Ports
HTTP_PORT = int(os.environ.get("MOMTV_HTTP_PORT", 8765))
WS_PORT = int(os.environ.get("MOMTV_WS_PORT", 8766))
# Do not automatically attach the kiosk controller to another application's
# conventional debugging port. An explicit diagnostic override is still supported.
def _debug_port():
    if os.getenv("MOMTV_CDP_PORT"):
        return int(os.environ["MOMTV_CDP_PORT"])
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


CDP_PORT = _debug_port()

TEST_MODE = os.environ.get('MOM_TV_TEST_MODE') == '1'

# System Directories & URLs
# BASE_DIR points to the root of the project (parent of core/)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WEB_DIR = os.path.join(BASE_DIR, "web")

# Process-local launcher credential. Pairing never exposes it.
AUTH_TOKEN = secrets.token_urlsafe(32)
DESKTOP_CONTROL = os.environ.get("MOMTV_ALLOW_DESKTOP") == "1"
LIVE_SCREEN = os.environ.get("MOMTV_LIVE_SCREEN") == "1"
LIVE_MEASURE = os.environ.get("MOMTV_LIVE_MEASURE") == "1"
MAX_INPUT_BYTES = 16 * 1024

DATA_DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else BASE_DIR
BRAVE_PROFILE_DIR = os.path.join(DATA_DIR, ".brave_tv_profile")
TLS_CERT = os.environ.get("MOMTV_TLS_CERT")
TLS_KEY = os.environ.get("MOMTV_TLS_KEY")
HTTP_SCHEME = "https" if TLS_CERT else "http"
TV_URL = f"{HTTP_SCHEME}://localhost:{HTTP_PORT}/tv?token={AUTH_TOKEN}"

# Allowed static files and directories for secure HTTP serving
ALLOWED_STATIC_FILES = {
    "index.html",
    "tv.html",
    "remote-input.js",
    "aethvyr-remote.js",
    "live-screen.js",
    "voice.js",
    "manifest.json",
    "sw.js",
    "icon.svg",
    "brand-airtelxstream.jpg",
    "brand-hotstar.jpg",
    "brand-local.png",
    "brand-netflix.jpg",
    "brand-netmirror.ico",
    "brand-youtube.jpg",
    "brand-zee5.jpg",
    "icon-192.png",
    "icon-512.png",
    "favicon.ico",
}
ALLOWED_STATIC_DIRS = ("assets", "icons", "static")

# Smart TV User-Agent for Tizen 6.0 (Forces YouTube & streaming apps to Leanback TV UI)
SMART_TV_UA = (
    "Mozilla/5.0 (SMART-TV; Linux; Tizen 6.0) AppleWebKit/537.36 "
    "(KHTML, like Gecko) SamsungBrowser/4.0 Chrome/108.0.0.0 TV Safari/537.36"
)

BROWSER_CANDIDATES = [
    ("Brave", r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"),
    ("Brave", r"C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe"),
    ("Brave", r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"),
    ("Brave", r"%PROGRAMFILES%\BraveSoftware\Brave-Browser\Application\brave.exe"),
    ("Chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    ("Chrome", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    ("Chrome", r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ("Edge", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    ("Edge", r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe"),
]

# Standard Built-in TV Applications:
DEFAULT_APPS = [
    {
        "id": "youtube",
        "name": "YouTube TV",
        "app": "youtube",
        "url": "https://www.youtube.com/tv",
        "poster": "/brand-youtube.jpg",
        "icon": "/brand-youtube.jpg",
        "category": "Streaming Entertainment",
        "description": "Watch favorite music, shows, recipe channels, bhajans, and live events in 4K Leanback mode.",
        "accent": "#FF0000",
        "glow": "rgba(255, 0, 0, 0.45)",
    }
]

for key, title, url, color in (
    ("hotstar", "JioHotstar", "https://www.hotstar.com/in", "#588BFF"),
    ("airtelxstream", "Airtel Xstream", "https://www.airtelxstream.in/", "#FF5454"),
    ("zee5", "ZEE5", "https://www.zee5.com/", "#BC90FF"),
    ("netflix", "Netflix", "https://www.netflix.com/", "#E50914"),
    ("netmirror", "NetMirror", "https://net11.cc/", "#37DCCA"),
):
    artwork = "/brand-netmirror.ico" if key == "netmirror" else f"/brand-{key}.jpg"
    DEFAULT_APPS.append(dict(id=key, app=key, name=title, url=url, icon=artwork,
                             poster=artwork, category="Streaming", accent=color,
                             glow=color + "55", description=f"Open {title} on TV"))

CUSTOM_APPS_FILE = os.path.join(DATA_DIR, "apps.json")

# MIME Types for Static File Serving
MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".mp3": "audio/mpeg",
    ".mp4": "video/mp4",
}

KEY_TABLE = {
    "up": {"vk": 0x26, "dom_key": "ArrowUp", "code": "ArrowUp", "windowsVirtualKeyCode": 38},
    "down": {"vk": 0x28, "dom_key": "ArrowDown", "code": "ArrowDown", "windowsVirtualKeyCode": 40},
    "left": {"vk": 0x25, "dom_key": "ArrowLeft", "code": "ArrowLeft", "windowsVirtualKeyCode": 37},
    "right": {"vk": 0x27, "dom_key": "ArrowRight", "code": "ArrowRight", "windowsVirtualKeyCode": 39},
    "enter": {"vk": 0x0D, "dom_key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13},
    "ok": {"vk": 0x0D, "dom_key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13},
    "select": {"vk": 0x0D, "dom_key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13},
    "escape": {"vk": 0x1B, "dom_key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27},
    "esc": {"vk": 0x1B, "dom_key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27},
    "space": {"vk": 0x20, "dom_key": " ", "code": "Space", "windowsVirtualKeyCode": 32},
    "tab": {"vk": 0x09},
    "backspace": {"vk": 0x08},
    "delete": {"vk": 0x2E},
    "pageup": {"vk": 0x21},
    "pagedown": {"vk": 0x22},
    "home_key": {"vk": 0x24},
    "end": {"vk": 0x23},
    "f5": {"vk": 0x74},
    "f6": {"vk": 0x75},
    "f11": {"vk": 0x7A, "dom_key": "F11", "code": "F11", "windowsVirtualKeyCode": 122},
    "menu": {"vk": 0x5D},
    "info": {"vk": 0x49},
    "play": {"vk": 0xB3, "dom_key": "MediaPlayPause", "code": "MediaPlayPause", "windowsVirtualKeyCode": 179},
    "pause": {"vk": 0xB3, "dom_key": "MediaPlayPause", "code": "MediaPlayPause", "windowsVirtualKeyCode": 179},
    "play_pause": {"vk": 0xB3, "dom_key": "MediaPlayPause", "code": "MediaPlayPause", "windowsVirtualKeyCode": 179},
    "playpause": {"vk": 0xB3, "dom_key": "MediaPlayPause", "code": "MediaPlayPause", "windowsVirtualKeyCode": 179},
    "stop": {"vk": 0xB2},
    "next": {"vk": 0xB0},
    "prev": {"vk": 0xB1},
    "volume_up": {"vk": 0xAF},
    "volume_down": {"vk": 0xAE},
    "volume_mute": {"vk": 0xAD},
    "back": {"dom_key": "BrowserBack", "code": "BrowserBack", "windowsVirtualKeyCode": 166},
    "rewind": {"dom_key": "ArrowLeft", "code": "ArrowLeft", "windowsVirtualKeyCode": 37},
    "rewind10": {"dom_key": "ArrowLeft", "code": "ArrowLeft", "windowsVirtualKeyCode": 37},
    "replay": {"dom_key": "ArrowLeft", "code": "ArrowLeft", "windowsVirtualKeyCode": 37},
    "forward": {"dom_key": "ArrowRight", "code": "ArrowRight", "windowsVirtualKeyCode": 39},
    "forward10": {"dom_key": "ArrowRight", "code": "ArrowRight", "windowsVirtualKeyCode": 39},
    "fastforward": {"dom_key": "ArrowRight", "code": "ArrowRight", "windowsVirtualKeyCode": 39},
    "fullscreen": {"dom_key": "F11", "code": "F11", "windowsVirtualKeyCode": 122},
}

# Trusted browser key definitions for ordinary editing and page navigation.
for name, dom in {
    "tab": "Tab", "backspace": "Backspace", "delete": "Delete", "pageup": "PageUp",
    "pagedown": "PageDown", "home_key": "Home", "end": "End", "f5": "F5", "f6": "F6",
}.items():
    KEY_TABLE[name].update(dom_key=dom, code=dom)

# Windows Virtual Key Codes
VK_MAP = {k: v['vk'] for k, v in KEY_TABLE.items() if 'vk' in v}

# CDP Key dispatch mapping for DOM key event synthesis
CDP_KEY_MAP = {k: {'key': v['dom_key'], 'code': v['code'], 'windowsVirtualKeyCode': v.get('windowsVirtualKeyCode', v.get('vk', 0))} for k, v in KEY_TABLE.items() if 'dom_key' in v}

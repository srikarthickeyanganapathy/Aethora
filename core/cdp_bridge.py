"""
core/cdp_bridge.py — Chrome DevTools Protocol (CDP) Bridge
Responsibilities: WebSocket connection to Brave remote debugging (port 9222), single-tab enforcement, and DOM key synthesis.
"""

import json
import logging
import urllib.request
from urllib.parse import urlsplit
import asyncio
import websockets
from core.config import CDP_PORT, HTTP_PORT, CDP_KEY_MAP, SMART_TV_UA, TV_URL

LOG = logging.getLogger(__name__)


# CDP-specific extensions of the base UA strings
SMART_TV_UA_METADATA = {
    "brands": [{"brand": "SamsungBrowser", "version": "4.0"}],
    "platform": "Tizen",
    "platformVersion": "6.0",
    "architecture": "arm",
    "model": "SMART-TV",
    "mobile": False,
}

__all__ = [
    "CDPControllerBridge",
    "cdp_bridge",
]


def _loopback_opener():
    # Local debugging must never traverse an environment proxy or redirect.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


class CDPError(RuntimeError):
    pass


class CDPControllerBridge:
    """
    Asynchronous Chrome DevTools Protocol (CDP) Controller Bridge.
    - Connects via WebSocket to Brave's active page target (port 9222).
    - Enables single-window in-place navigation (zero new windows or tabs).
    - Sends trusted key events without injecting a page controller.
    """

    def __init__(self, cdp_port: int = CDP_PORT, http_port: int = HTTP_PORT):
        self.cdp_port = cdp_port
        self.http_port = http_port
        self.ws = None
        self._msg_id = 0
        self._pending_futures: dict[int, asyncio.Future] = {}
        self._connected = asyncio.Event()
        self._running = False
        self._active_target = None
        self._dialog = False
        self._was_ready = False

    @property
    def is_connected(self) -> bool:
        return self._connected.is_set() and self.ws is not None

    async def wait_connected(self, timeout: float = 6.0) -> bool:
        """Wait for required CDP domains."""
        if self.is_connected:
            return True
        try:
            await asyncio.wait_for(self._connected.wait(), timeout=timeout)
            return self.is_connected
        except asyncio.TimeoutError:
            return False

    def _fetch_targets(self) -> list[dict]:
        """Fetch open targets from http://127.0.0.1:CDP_PORT/json."""
        url = f"http://127.0.0.1:{self.cdp_port}/json"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Aethora-Bridge/3.0"})
            with _loopback_opener().open(req, timeout=1.0) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            return []

    async def _discover_page_target(self) -> dict | None:
        """Find the active page target in Brave."""
        targets = await asyncio.to_thread(self._fetch_targets)
        if not targets:
            return None

        # Filter for actual page targets
        pages = [t for t in targets if t.get("type") == "page"
                 and not t.get("url", "").startswith("chrome-extension://")]
        if not pages:
            from core.aethvyr import configured_extension
            extension = configured_extension()
            if extension:
                base = f"chrome-extension://{extension.id}/"
                return next((t for t in targets if t.get("type") == "page" and t.get("url", "").split("#")[0] in {base+"player/player.html?mode=local", base+"popup/library.html"}), None)
            return None

        # Prefer page whose URL matches Aethora or non-blank page
        for p in pages:
            url = p.get("url", "")
            if f":{self.http_port}" in url:
                return p
        for p in pages:
            url = p.get("url", "")
            if url and url != "about:blank":
                return p

        return pages[0]

    @staticmethod
    def _user_agent_settings(url):
        """Only the YouTube TV app needs the TV user agent."""
        target = urlsplit(url or "")
        if (target.hostname in {"youtube.com", "www.youtube.com"}
                and (target.path == "/tv" or target.path.startswith("/tv/"))):
            return {"userAgent": SMART_TV_UA, "platform": "Tizen",
                    "userAgentMetadata": SMART_TV_UA_METADATA}
        # Empty userAgent resets an earlier TV override to the browser defaults.
        return {"userAgent": ""}

    async def run(self):
        """Maintain persistent CDP connection to Brave with automatic reconnection."""
        self._running = True
        LOG.info("Starting CDP worker on loopback port %s", self.cdp_port)
        
        attempt = 0

        while self._running:
            try:
                target = await self._discover_page_target()
                if not target:
                    await asyncio.sleep(1.0)
                    continue

                ws_url = target.get("webSocketDebuggerUrl")
                url = urlsplit(ws_url or "")
                if url.scheme != "ws" or url.hostname != "127.0.0.1" or url.port != self.cdp_port:
                    await asyncio.sleep(1.0)
                    continue

                self._active_target = target
                async with websockets.connect(ws_url, proxy=None, max_size=10 * 1024 * 1024) as ws:
                    await self._serve_target(ws, target)

            except (websockets.exceptions.ConnectionClosed, ConnectionRefusedError, OSError):
                pass
            except asyncio.CancelledError:
                break
            except Exception as error:
                LOG.warning("CDP initialization or connection failed (%s): %s", type(error).__name__, error)
            finally:
                self._cleanup_connection()
                if self._was_ready:
                    attempt = 0
                    self._was_ready = False
                if self._running:
                    backoff = min(30.0, 1.5 * (1.5 ** attempt))
                    attempt += 1
                    await asyncio.sleep(backoff)

    async def _serve_target(self, ws, target):
        self.ws = ws
        reader = asyncio.create_task(self._read_messages(ws))
        try:
            await self.request("Page.enable", initializing=True)
            await self.request("Runtime.enable", initializing=True)
            await self.request("Emulation.setUserAgentOverride",
                               self._user_agent_settings(target.get("url")), initializing=True)
            self._was_ready = True
            self._connected.set()
            await reader
        finally:
            self._connected.clear()
            reader.cancel()
            await asyncio.gather(reader, return_exceptions=True)

    async def _read_messages(self, ws):
        try:
            async for raw in ws:
                message = json.loads(raw)
                future = self._pending_futures.get(message.get("id"))
                if future is not None and not future.done():
                    future.set_result(message)
                if message.get("method") == "Page.javascriptDialogOpening":
                    self._dialog = True
                if message.get("method") == "Page.javascriptDialogClosed":
                    self._dialog = False
        finally:
            self._connected.clear()
            self._fail_pending()

    def _fail_pending(self):
        for future in self._pending_futures.values():
            if not future.done():
                future.set_exception(CDPError("Browser disconnected"))

    def _cleanup_connection(self):
        self._connected.clear()
        self._dialog = False
        self.ws = None
        self._fail_pending()

    async def request(self, method, params=None, *, initializing=False, timeout=3.5, session_id=None):
        ws = self.ws
        if ws is None or not (initializing or self.is_connected):
            raise CDPError("Browser input is unavailable")
        self._msg_id += 1
        message_id = self._msg_id
        future = asyncio.get_running_loop().create_future()
        self._pending_futures[message_id] = future
        try:
            async with asyncio.timeout(timeout):
                message = {"id": message_id, "method": method, "params": params or {}}
                if session_id:
                    message["sessionId"] = session_id
                await ws.send(json.dumps(message))
                response = await future
            if "error" in response or "exceptionDetails" in response.get("result", {}):
                raise CDPError(f"{method} failed in browser")
            if "result" not in response:
                raise CDPError(f"{method} returned an invalid response")
            return response["result"]
        except (TimeoutError, OSError, websockets.exceptions.ConnectionClosed) as error:
            raise CDPError(f"{method} did not complete") from error
        finally:
            self._pending_futures.pop(message_id, None)
            if future.done() and not future.cancelled():
                future.exception()

    async def send(self, method: str, params: dict = None, wait_response: bool = True, timeout: float = 3.5):
        """Compatibility wrapper for callers that use optional CDP results."""
        try:
            return {"result": await self.request(method, params, timeout=timeout)}
        except CDPError:
            return None

    def _close_secondary_tabs(self, preserve_target_id: str = None) -> int:
        """Strict Single-Tab Kiosk Enforcement: Close all background tabs while preserving the active foreground tab."""
        targets = self._fetch_targets()
        pages = [t for t in targets if t.get("type") == "page"
                 and not t.get("url", "").startswith("chrome-extension://")]
        if len(pages) <= 1:
            return 0

        primary = None
        # 1. Caller specified an explicit target to preserve (e.g. from navigate)
        if preserve_target_id:
            for p in pages:
                if p.get("id") == preserve_target_id:
                    primary = p
                    break

        # 2. Otherwise preserve the active foreground tab (tabActive == True, or MRU first page)
        if not primary:
            for p in pages:
                if p.get("tabActive") is True:
                    primary = p
                    break
            if not primary:
                primary = pages[0]

        primary_id = primary.get("id")

        # 3. Explicitly bring the primary tab to the front
        if primary_id:
            try:
                activate_url = f"http://127.0.0.1:{self.cdp_port}/json/activate/{primary_id}"
                req = urllib.request.Request(activate_url, headers={"User-Agent": "Aethora-Bridge/3.0"})
                with _loopback_opener().open(req, timeout=1.0) as resp:
                    resp.read()
            except Exception:
                pass

        # 4. Close all non-primary tabs
        closed = 0
        for p in pages:
            pid = p.get("id")
            if pid and pid != primary_id:
                try:
                    url = f"http://127.0.0.1:{self.cdp_port}/json/close/{pid}"
                    req = urllib.request.Request(url, headers={"User-Agent": "Aethora-Bridge/3.0"})
                    with _loopback_opener().open(req, timeout=1.0) as resp:
                        resp.read()
                    closed += 1
                except Exception:
                    pass

        if closed:
            LOG.info("Closed %d secondary kiosk tabs", closed)
        return closed

    # Deprecated alias
    def close_secondary_tabs(self, preserve_target_id: str = None) -> int:
        return self._close_secondary_tabs(preserve_target_id)

    # --------------------------------------------------------------------------
    # HIGH-LEVEL SINGLE-WINDOW NAVIGATION & CONTROL API
    # --------------------------------------------------------------------------
    async def focus(self):
        """Activate the kiosk target, including when its window was minimized."""
        window = await self.send("Browser.getWindowForTarget")
        info = window["result"] if window else {}
        if info.get("bounds", {}).get("windowState") == "minimized":
            await self.send("Browser.setWindowBounds", {
                "windowId": info["windowId"], "bounds": {"windowState": "normal"}})
        return bool(await self.send("Page.bringToFront"))

    async def navigate(self, url: str) -> bool:
        """Single-Window In-Place Navigation: Navigate existing kiosk tab without spawning new windows."""
        if not self.is_connected:
            await self.wait_connected(timeout=4.0)
        if not self.is_connected:
            return False
        
        if not await self.send("Emulation.setUserAgentOverride", self._user_agent_settings(url)):
            return False
        if not await self.focus():
            return False
        res = await self.send("Page.navigate", {"url": url})
        if not res or res["result"].get("errorText") or res["result"].get("isDownload"):
            return False
        target_id = self._active_target.get("id") if self._active_target else None
        # Clean up any secondary tabs that may have opened while preserving this target
        await asyncio.to_thread(self._close_secondary_tabs, target_id)
        return True

    async def home(self) -> bool:
        """Navigate in-place back to Aethora Leanback Launcher and clean up extra tabs."""
        return await self.navigate(TV_URL)

    async def reload(self, ignore_cache: bool = True) -> bool:
        """Reload the active page in-place."""
        LOG.debug("Reloading kiosk page")
        res = await self.send("Page.reload", {"ignoreCache": ignore_cache})
        return bool(res)

    async def evaluate(self, expression: str) -> any:
        """Execute arbitrary JavaScript expression in the active page."""
        res = await self.send("Runtime.evaluate", {"expression": expression, "returnByValue": True})
        if res and "result" in res:
            return res["result"].get("result", {}).get("value")
        return None

    async def scroll_page(self, dx, dy):
        """Scroll the kiosk even when its Windows cursor is parked off the page."""
        layout = (await self.request("Page.getLayoutMetrics"))["cssVisualViewport"]
        await self.request("Input.dispatchMouseEvent", {
            "type": "mouseWheel", "x": layout["clientWidth"] / 2, "y": layout["clientHeight"] / 2,
            "deltaX": dx, "deltaY": dy,
        })

    async def dispatch_key(self, key_name: str) -> bool:
        if self._dialog:
            if key_name not in {"ok", "enter", "back", "escape"}:
                raise CDPError("Browser dialog requires OK or Back")
            await self.request("Page.handleJavaScriptDialog", {"accept": key_name in {"ok", "enter"}})
            return True

        if key_name in {"up","down","left","right"}:
            # Some streaming web pages only scroll on arrow keys.
            # Only redirect arrows to recognised media cards outside playback.
            # A parked mouse must not override the next D-pad highlight.
            await self.evaluate("""(() => {
                if (!window.__momDpad) {
                    window.__momDpad = true;
                    window.addEventListener('pointermove', () => {window.__momDpad=false}, {once:true,capture:true});
                }
            })()""")
            if await self.evaluate("['www.hotstar.com','www.netflix.com'].includes(location.hostname)"):
                from core.voice_player import perform
                if await perform(self, {"action":"move","value":key_name}):
                    return True
        # Let the focused site or Aethvyr handle trusted keyboard shortcuts.
        if key_name in {"play", "pause"}:
            # Avoid toggling a clearly identifiable native video into the opposite state.
            # Embedded extension and multi-player pages keep the focused media shortcut.
            state = await self.evaluate("""(() => {
                if (document.querySelector('iframe[src^="chrome-extension://"]')) return null;
                const visible = [...document.querySelectorAll("video")]
                    .filter(v => v.currentSrc && v.getBoundingClientRect().width > 100);
                return visible.length === 1 ? visible[0].paused : null;
            })()""")
            if isinstance(state, bool) and state == (key_name == "pause"):
                return True
        if key_name == "back" and await self.evaluate("!!document.fullscreenElement"):
            key_name = "escape"
        if key_name == "back" and await self.evaluate(
                "location.pathname === '/tv' && (typeof TVLauncher !== 'undefined' || location.origin === 'https://www.youtube.com')"):
            key_name = "escape"
        if key_name == "back":
            history = await self.request("Page.getNavigationHistory")
            index = history["currentIndex"]
            if index <= 0:
                return await self.home()
            await self.request("Page.navigateToHistoryEntry", {"entryId": history["entries"][index - 1]["id"]})
            return True
        shortcuts = {"fullscreen": "f", "rewind": "j", "forward": "l",
                     "subtitles": "c", "speed_up": ">", "speed_down": "<"}
        if key_name in shortcuts:
            key = shortcuts[key_name]
            code, vk = {"<": ("Comma", 188), ">": ("Period", 190)}.get(
                key, ("Key" + key.upper(), ord(key.upper())))
            info = {"key": key, "code": code, "windowsVirtualKeyCode": vk,
                    "modifiers": 8 if key in "<>" else 0}
        else:
            info = CDP_KEY_MAP.get("space" if key_name == "playpause" else key_name)
        if not info:
            return False
        await self.request("Input.dispatchKeyEvent", {"type": "rawKeyDown", **info})
        await self.request("Input.dispatchKeyEvent", {"type": "keyUp", **info})
        return True

    async def stop(self):
        """Stop worker and close connection."""
        self._running = False
        if self.ws:
            try:
                await self.ws.close()
            except Exception:
                pass
        self._cleanup_connection()


# Global Singleton Instance
cdp_bridge = CDPControllerBridge(cdp_port=CDP_PORT, http_port=HTTP_PORT)

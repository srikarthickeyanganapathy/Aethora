"""Bounded, same-origin playback for kiosk sites with visible search and media controls."""
import asyncio
import json
from pathlib import Path
from urllib.parse import urlsplit

from core.input_protocol import InputError

SCRIPT = Path(__file__).with_suffix(".js").read_text(encoding="utf8")
BLOCKED = "Check the TV for a sign-in, subscription or permission prompt."


class SitePlayer:
    def __init__(self, bridge, url, query, latest=False):
        self.bridge = bridge
        page = urlsplit(url)
        self.origin = f"{page.scheme}://{page.netloc}"
        self.query = query
        self.latest = latest
        self.alternate = None
        self.hotstar = page.hostname in {"www.hotstar.com", "hotstar.com"}

    async def step(self, phase, ready=False, expected=None):
        args = dict(phase=phase, alternate=self.alternate, query=self.query, origin=self.origin, latest=self.latest,
                    hotstar=self.hotstar, ready=ready, expected=expected)
        if phase == "adjacent" and ready and not self.hotstar:
            saved = getattr(self.bridge, "episode_links", None)
            if saved and saved[0] == self.origin:
                args["queue"] = saved[1]
        return await self.bridge.evaluate(f"({SCRIPT})({json.dumps(args)})") or {"kind": "wait"}

    async def change_episode(self, current, direction):
        self.query = direction
        baseline = await self.step("marker", expected=current)
        if baseline["kind"] == "blocked":
            raise InputError("site_blocked", BLOCKED)
        if baseline["kind"] != "marker":
            raise InputError("site_changed", "Check the current TV player.")
        try:
            for attempt in range(32 if self.hotstar else 6):
                result = await self.step("adjacent", ready=attempt >= 2, expected=current)
                if result["kind"] == "started":
                    break
                if result["kind"] == "blocked":
                    raise InputError("site_blocked", BLOCKED)
                if result["kind"] != "wait":
                    raise InputError("site_changed", "The TV page changed.")
                await asyncio.sleep(.25)
            else:
                raise InputError("site_episode", f"No {direction} episode found on this page.")
        finally:
            if self.hotstar:
                await self.bridge.evaluate("document.querySelector('iframe[data-mom-episodes]')?.remove()")

        previous = None
        for attempt in range(32):
            await asyncio.sleep(.25)
            now = await self.step("marker")
            if now["kind"] == "blocked":
                raise InputError("site_blocked", BLOCKED)
            if now["kind"] == "outside":
                raise InputError("site_changed", "Check the current TV app.")
            if now["kind"] != "marker" or now["value"] == baseline["value"]:
                continue
            result = await self.step("verify", ready=attempt == 8)
            if result["kind"] == "playing":
                if previous is not None and result["time"] > previous:
                    return {"method": "episode", "message": f"Playing {direction} episode"}
                previous = result["time"]
        raise InputError("site_player", "Check the TV. Episode playback could not be confirmed.")

    async def play(self, use_box=False, search_only=False):
        self.bridge.episode_links = None
        phase = "search" if use_box else "results"
        previous = None
        tried_play = False
        opened = False
        for _ in range(5):
            for attempt in range(24):
                result = await self.step(phase, attempt >= 5 and not tried_play)
                kind = result["kind"]
                if kind == "outside" and attempt < 5 and not opened:
                    await asyncio.sleep(.25)
                    continue
                if kind == "wait":
                    await asyncio.sleep(.25)
                    continue
                if kind in {"outside", "changed", "ambiguous"}:
                    raise InputError("site_changed", "Check the TV and choose a result with the remote.")
                if kind == "blocked":
                    raise InputError("site_blocked", BLOCKED)
                if kind == "playing":
                    if previous is not None and result["time"] > previous:
                        return {"method": "site_play", "message": "Playback started · " + self.query}
                    previous = result["time"]
                    await asyncio.sleep(.35)
                    continue
                if kind == "enter":
                    check = await self.step("enter", expected=result["page"])
                    if check["kind"] != "focused":
                        raise InputError("site_changed", "Check the search box on the TV.")
                    await self.bridge.dispatch_key("ok")
                if kind == "revealed":
                    phase = "reveal"
                elif kind in {"submitted", "enter"}:
                    if search_only:
                        return {"method": "site_search"}
                    phase = "results"
                elif kind == "detail":
                    phase = "detail"
                    opened = True
                elif kind in {"latest", "started"}:
                    if result.get("links"):
                        self.bridge.episode_links = self.origin, result["links"]
                    tried_play = phase == "verify"
                    phase = "verify"
                    opened = True
                else:
                    raise InputError("site_changed", "Check the TV screen.")
                await asyncio.sleep(.45)
                break
            else:
                if phase == "verify":
                    raise InputError("site_player", "Opened the selection. Check the TV for Play or sign-in.")
                if phase == "detail":
                    raise InputError("site_episode", "Show opened. Choose an episode on the TV.")
                if phase in {"search", "reveal"}:
                    raise InputError("site_search", "Search box unavailable. Add a search path in TV settings.")
                raise InputError("site_match", "No clear title match. Choose a result on the TV.")
        raise InputError("site_player", "Check the player on the TV.")

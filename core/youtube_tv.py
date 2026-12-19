"""Operate the visible YouTube Leanback app using its remote and on-screen search."""
import asyncio
import json
from core.input_protocol import InputError

URL = "https://www.youtube.com/tv"
ERROR = "YouTube TV isn't ready. Choose your profile or finish setup on the TV and try again."

# Inspect only rendered elements. A new layout must fail closed instead of activating a prompt.
STATE = r"""
(() => {
  if (location.origin !== 'https://www.youtube.com' || !['/tv','/tv/'].includes(location.pathname)) return null;
  const focus = [...document.querySelectorAll('.zylon-focus')].at(-1);
  const card = focus?.closest('yt-lockup-view-model,ytlr-tile-renderer');
  const label = (card?.innerText || '').trim();
  const text = document.body?.innerText || '';
  const first = label.split('\n')[0];
  const badge = card?.querySelector('yt-badge')?.innerText || first;
  const playable = /\b\d{1,3}:\d\d\b|\bLIVE\b|நேரலை/i.test(badge)
      && !/sponsored|^ad\b|^shorts\b|^premiere|^upcoming/i.test(label)
      && !!card && !card.closest('ytlr-ad-slot-renderer,ytlr-promoted-video-renderer');
  const search = document.querySelector('ytlr-search-text-box');
  return {route:location.hash, focus:focus?.textContent?.trim().slice(0,90) || '',
    first:text.slice(0,190), guest:!!document.querySelector('ytlr-account-selector .zylon-focus'),
    search:!!search?.getClientRects().length, query:search?.innerText.trim() || '',
    results:!!document.querySelector('ytlr-search-results yt-lockup-view-model,ytlr-search-results ytlr-tile-renderer'),
    suggestion:!!card?.closest('ytlr-watch-page ytlr-shelf-renderer'),
    selected:!!focus?.closest('ytlr-search-results'), playable, card:card?.id || label.slice(0,80),
    title:label.slice(0,90), video:new URLSearchParams(location.hash.split('?')[1]).get('v')};
})()
"""


class TVPlayer:
    def __init__(self, browser):
        self.browser = browser

    async def state(self):
        return await self.browser.evaluate(STATE)

    async def press(self, key, delay=.2, expected=None):
        current = await self.state()
        if not current or getattr(self.browser, "_dialog", False):
            raise InputError("tv_changed", ERROR)
        if expected and any(expected[name] != current[name] for name in ("route", "focus", "card", "playable")):
            raise InputError("tv_changed", ERROR)
        await self.browser.dispatch_key(key)
        await asyncio.sleep(delay)

    async def wait(self, predicate, attempts=35):
        for _ in range(attempts):
            state = await self.state()
            if state and predicate(state):
                return state
            await asyncio.sleep(.15)
        raise InputError("tv_not_ready", ERROR)

    async def open_search(self):
        state = await self.state()
        if not state:
            if not await self.browser.navigate(URL):
                raise InputError("tv_open", ERROR)
        # New guest sessions can display a welcome or a profile selector.
        # Never choose an account, accept terms, or send Enter blindly.
        last = None
        retry_at = 0
        clock = asyncio.get_running_loop().time
        for _ in range(42):
            state = await self.state()
            if not state or (not state["focus"] and not state["route"].startswith("#/watch")):
                await asyncio.sleep(.2)
                continue
            focus, first = state["focus"], state["first"]
            if state["search"] and state["route"].startswith("#/search"):
                if focus in {"Search", "தேடு"}:
                    await self.press("ok", .4, expected=state)
                return
            if state["route"].startswith("#/watch"):
                key = "escape"
            elif focus in {"More options", "Watch as guest", "Guest"} or (
                    focus == "Get started" and "Watch the latest videos" in first):
                key = "ok"
            elif "Watch as guest" in first and focus in {"Sign in with your phone", "Add a kid account"}:
                key = "down"
            elif "Watch as guest" in first and focus == "Add account":
                key = "right"
            elif state["guest"] or "Sign in with Google" in first:
                raise InputError("tv_profile", ERROR)
            elif focus in {"Home", "முகப்பு"}:
                key = "up"
            elif focus in {"Search", "தேடு"}:
                key = "ok"
            else:
                key = "left"
            marker = (focus, state["route"], key)
            if marker == last and key == "ok" and clock() < retry_at:
                await asyncio.sleep(.22)
                continue
            # Leanback can paint the guest button before installing its key handler.
            retry_at = clock() + 1.6
            last = marker
            await self.press(key, .4 if key != "left" else .22, expected=state if key == "ok" else None)
        raise InputError("tv_search", ERROR)

    async def reset_search(self):
        # Backspace navigates away in Leanback. A new document clears the old
        # query, preserving the TV profile. Alternate URLs to avoid a hash change.
        suffix = "?momtv=search" if await self.browser.evaluate("!location.search") else ""
        if not await self.browser.navigate(URL + suffix):
            raise InputError("tv_open", ERROR)
        await asyncio.sleep(.6)
        await self.open_search()
        await self.wait(lambda s: s["search"] and s["query"] in {"", "Search", "தேடு"})

    async def enter_query(self, query):
        await asyncio.sleep(.3)
        for c in query:
            if not await self.browser.evaluate(
                    "location.origin==='https://www.youtube.com' && ['/tv','/tv/'].includes(location.pathname) && "
                    "location.hash.startsWith('#/search') && !!document.querySelector('ytlr-search-keyboard')"):
                raise InputError("tv_changed", ERROR)
            info = dict(key=c, text=c, code="KeyA", windowsVirtualKeyCode=65)
            for kind in ("keyDown", "keyUp"):
                await self.browser.request("Input.dispatchKeyEvent", dict(type=kind, **info))
            await asyncio.sleep(.035)

    async def search(self, query, play=False):
        await self.open_search()
        state = await self.wait(lambda s: s["search"])
        if state["selected"] or state["query"] not in {"", "Search", "தேடு"}:
            await self.reset_search()
        await self.enter_query(query)
        await asyncio.sleep(.55)
        state = await self.state()
        if not state or not state["search"]:
            raise InputError("tv_changed", ERROR)
        # On slow startups the keyboard sometimes drops the first key.
        # Retry only on the TV search page and never play a partial match.
        if state["query"] != query:
            await self.reset_search()
            await self.enter_query(query)
            await asyncio.sleep(.55)
        await asyncio.sleep(.7)
        await self.wait(lambda s: s["search"] and s["query"] == query and s["results"])
        for _ in range(14):
            state = await self.state()
            if not state or not state["search"]:
                raise InputError("tv_changed", ERROR)
            if state["selected"]:
                return await self.choose() if play else {"method":"tv_search"}
            await self.press("down", .24)
        raise InputError("no_results", "No playable YouTube TV results found")

    async def select_visible(self, slot):
        """Move Leanback focus to the requested card. Its unfocused cards ignore click()."""
        target = await self.browser.evaluate(r"""(() => {
          if (location.origin!=='https://www.youtube.com' || !['/tv','/tv/'].includes(location.pathname)) return;
          const selector='yt-lockup-view-model,ytlr-tile-renderer';
          const focus=[...document.querySelectorAll('.zylon-focus')].at(-1)?.closest(selector);
          const hover=[...document.querySelectorAll(':hover')].at(-1)?.closest(selector);
          const visible=e=>{
            const r=e.getBoundingClientRect();
            return r.width>20 && r.height>20 && r.right>0 && r.bottom>0 && r.left<innerWidth &&
              r.top<innerHeight && getComputedStyle(e).visibility==='visible';
          };
          const cards=[...document.querySelectorAll(selector)].filter(visible);
          const slot=""" + json.dumps(slot) + r""";
          const el=slot==='selected' ? ((!window.__momDpad && hover) || focus) :
            cards[['first','second','third'].indexOf(slot)];
          if (!el || !visible(el) || el.closest('ytlr-ad-slot-renderer,ytlr-promoted-video-renderer')) return;
          return {id:el.id||el.innerText.trim().slice(0,80), title:el.innerText.trim().slice(0,90),route:location.hash};
        })()""")
        if not target or not target["title"]:
            raise InputError("no_video", "Highlight a YouTube video first.")
        for _ in range(10):
            state = await self.state()
            if not state or state["route"] != target["route"]:
                break
            if state["card"] == target["id"] and state["title"] == target["title"]:
                if not state["playable"]:
                    break
                await self.press("ok", expected=state)
                playing = await self.wait(lambda s: s["route"].startswith("#/watch") and s["video"]
                                          and s["video"] != state.get("video"))
                self.browser.search_video = playing["video"] if state["selected"] else None
                return state["title"]
            direction = await self.browser.evaluate(r"""(() => {
              const selector='yt-lockup-view-model,ytlr-tile-renderer';
              const focus=[...document.querySelectorAll('.zylon-focus')].at(-1)?.closest(selector);
              const target=document.getElementById(""" + json.dumps(target["id"]) + r""");
              if (!target || !focus || !target.matches(selector)) return;
              const a=focus.getBoundingClientRect(), b=target.getBoundingClientRect();
              if (Math.abs(a.y-b.y)>Math.min(a.height,b.height)*.6) return b.y>a.y?'down':'up';
              return b.x>a.x?'right':'left';
            })()""")
            if direction not in {"up","down","left","right"}:
                break
            await self.press(direction,.29)
        raise InputError("no_video","The highlighted video changed. Point to the video again.")

    async def choose(self, previous=None, *, related=False, direction="right"):
        for _ in range(12):
            state = await self.wait(lambda s: s.get("suggestion") if related else s["selected"], 6)
            if state["playable"] and state["card"] != previous:
                await self.press("ok", expected=state)
                playing = await self.wait(lambda s: s["route"].startswith("#/watch") and s["video"]
                                          and s["video"] != state.get("video"))
                self.browser.search_video = None if related else playing["video"]
                # The host is already in kiosk mode. Also expand the page in windowed hosts.
                await self.browser.send("Runtime.evaluate", {"userGesture":True, "expression":
                    """if (location.origin==='https://www.youtube.com' && ['/tv','/tv/'].includes(location.pathname)
                    && !document.fullscreenElement) document.documentElement.requestFullscreen().catch(()=>{})"""})
                return {"method":"tv_play", "title":state["title"]}
            await self.press(direction, .26)
        raise InputError("no_video", "No regular video found in this row")

    async def next(self, previous=False):
        state = await self.state()
        if not state or not (state["route"].startswith("#/watch") or state["selected"]):
            raise InputError("no_queue", "Ask for a YouTube video first")
        # A video opened manually has no search row to return to. Use the
        # visible recommendations and confirm that YouTube changed video IDs.
        if state.get("video") and getattr(self.browser, "search_video", None) != state["video"]:
            if previous:
                raise InputError("no_queue", "No previous YouTube search result available.")
            video = state["video"]
            for _ in range(5):
                if state.get("suggestion"):
                    return await self.choose(related=True)
                await self.press("down", .45)
                state = await self.state()
                if not state or state["video"] != video:
                    raise InputError("tv_changed", ERROR)
            raise InputError("no_queue", "No video recommendations available yet")
        for _ in range(3):
            if state["selected"]:
                break
            if not state["route"].startswith("#/watch"):
                raise InputError("no_queue", "No more YouTube results")
            await self.press("escape", .5)
            state = await self.wait(lambda s: s["selected"] or s["route"].startswith("#/watch"))
        if not state["selected"]:
            raise InputError("no_queue", "Return to the YouTube results first")
        direction = "left" if previous else "right"
        await self.press(direction, .3)
        return await self.choose(state["card"], direction=direction)

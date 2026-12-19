"""Operate only visible media controls in the current kiosk document."""
import asyncio
import json
from core.input_protocol import InputError

SCRIPT = r"""
async ({action, value, slot, page}) => {
  if (page && page !== location.origin + location.pathname) return false;
  const visible = e => {
    const r = e.getBoundingClientRect();
    return r.width && r.height && r.bottom>0 && r.right>0 && r.x<innerWidth && r.y<innerHeight &&
      getComputedStyle(e).visibility==='visible' && !e.closest('[hidden],[inert],[aria-hidden=true]');
  };
  const all = selector => [...document.querySelectorAll(selector)].filter(visible);
  const hover = document.querySelectorAll(':hover');
  const pointer = window.__momDpad ? null : hover[hover.length-1];
  const selected = [...all('.zylon-focus,.focused,[data-focused=true],[aria-selected=true],:focus-visible')].pop();
  // Both Netflix and Leanback hide the video surface from screen readers.
  // Its rendered geometry and player container identify it, not aria-hidden.
  const netflix=location.hostname==='www.netflix.com', hotstar=location.hostname==='www.hotstar.com';
  const media = [...document.querySelectorAll('video,audio')].filter(e=>{
    if (netflix && location.pathname.includes('/title/') && !e.closest('[role=dialog],.nf-player-container')) return false;
    const r=e.getBoundingClientRect();
    return r.width && r.height && r.bottom>0 && r.right>0 && r.x<innerWidth && r.y<innerHeight &&
      getComputedStyle(e).visibility==='visible' && !e.closest('[hidden],[inert]');
  }).sort((a,b)=>b.clientWidth-a.clientWidth);
  const player = document.querySelector('#velostream-host')?.shadowRoot?.querySelector('video');
  const v = player || media.find(m=>m.closest('[role=dialog],.nf-player-container')) || media.find(m=>m===pointer) || media.find(m=>!m.paused) || media[0];
  if (slot || action==="move") {
    if (all('dialog[open],[aria-modal=true],input[type=password]').length) return false;
    const specific = netflix ? '[data-uia="video-card-container"],[data-uia^="top-10-element-"],a[href*="/watch/"],a[href*="/title/"]' :
      hotstar ? 'a[href$="/watch"],a[href*="/watch?"],a[href*="/shows/"],a[href*="/movies/"]' : '';
    if (action==='move') {
      if (!specific || v && !v.paused || document.fullscreenElement ||
          document.activeElement.matches('textarea,[contenteditable=true],input:not([type=search])') &&
            !(hotstar && location.pathname.endsWith('/explore') && value==='down')) return false;
      const cards=[...document.querySelectorAll(specific)].filter(e=>{
        const r=e.getBoundingClientRect();
        return r.width>15 && r.height>15 && !e.closest('nav,form,[hidden],[aria-hidden=true],[disabled]') &&
          !e.querySelector('a[href*="/watch"]') && !/subscribe|purchase|promo|trailer/i.test(e.pathname||'');
      });
      if (!cards.length) return false;
      const active=cards.find(e=>e===document.activeElement);
      let el=cards.find(visible) || cards[0];
      if (active) {
        const a=active.getBoundingClientRect(), horiz=['left','right'].includes(value);
        const sign=['up','left'].includes(value) ? -1:1;
        let best=Infinity;
        for(const other of cards) {
          const r=other.getBoundingClientRect();
          const dx=r.x+r.width/2-a.x-a.width/2, dy=r.y+r.height/2-a.y-a.height/2;
          const along=sign*(horiz?dx:dy), across=Math.abs(horiz?dy:dx);
          if (along>8 && across*3+along<best) {best=across*3+along;el=other;}
        }
        if (!Number.isFinite(best)) return false;
      }
      el.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'});
      el.focus({preventScroll:true});
      if (document.activeElement!==el) return false;
      const old=el.style.outline;
      el.style.outline='3px solid white';
      el.addEventListener('blur',()=>{el.style.outline=old;},{once:true});
      return true;
    }
    const tiles = 'a[href],button,[role=button],[role=link],ytlr-tile-renderer,yt-lockup-view-model,[data-video-id],[data-episode]';
    const safe = el => {
      if (!el || !visible(el) || el.closest('form,nav,[disabled],[aria-disabled=true],[download]')) return false;
      const a = el.closest('a[href]');
      if (a && (a.origin!==location.origin || (a.target && a.target!=='_self'))) return false;
      const name = [el.ariaLabel,el.title,el.innerText,a?.pathname,el.dataset.testid].join(' ');
      if (/buy|purchase|subscribe|rent|checkout|delete|remove|download|sign.in|payment|trial|upgrade|promo|சந்தா/i.test(name)) return false;
      return (specific && el.matches(specific)) || el.matches('ytlr-tile-renderer,yt-lockup-view-model,[data-video-id],[data-episode]') ||
        /(?:\bplay\b|\bwatch\b|\/(?:shows|movies|videos|watch|play)\/|episode|பிளே|எபிசோட்)/i.test(name) ||
        (a && el.querySelector('img,video') && el.closest('main,[role=main],[data-results]'));
    };
    if (slot==='selected' && media.includes(pointer)) {await pointer.play();return true;}
    const candidates = slot==='selected' ? [pointer,window.__momDpad ? document.activeElement : selected,document.activeElement,selected]
      .map(e=>(specific && e?.closest(specific)) || e?.closest(tiles)) :
      all(tiles).filter(safe).filter(e=>!e.parentElement.closest(tiles));
    if (slot==='selected' && candidates[0] && !safe(candidates[0])) return false;
    const el = slot==='selected' ? candidates.find(safe) : candidates[['first','second','third'].indexOf(slot)];
    if (!el) return false;
    if (location.origin==='https://www.youtube.com' && (el.matches('.zylon-focus,.zylon-focus *') || el.querySelector('.zylon-focus')) && slot==='selected') return 'enter';
    if (hotstar && el.pathname?.endsWith('/watch')) location.assign(el.href);
    else el.click();
    return true;
  }
  if (action==='previous') {
    const el=all('button,[role=button],.ytp-prev-button').find(e=>
      !e.closest('form,[disabled],[aria-disabled=true]') &&
      (/^(previous|previous video|முந்தைய வீடியோ)( \(.+\))?$/i.test(e.ariaLabel||e.title||e.innerText) ||
       e.matches('.ytp-prev-button')));
    if(!el) return false;
    el.click();return true;
  }
  if (action==='exit_full') {
    if (document.fullscreenElement) await document.exitFullscreen();
    return true;
  }
  if (!v) return false;
  switch(action) {
    case 'play': await v.play(); break;
    case 'pause': v.pause(); break;
    case 'start': v.currentTime=0;await v.play();break;
    case 'seek': v.currentTime=Math.max(0,v.currentTime+value);break;
    case 'speed':
      // Live MediaStreams can silently ignore a requested playback rate.
      if (v.srcObject instanceof MediaStream) return 'rate_unavailable';
      v.playbackRate=value;
      if (v.playbackRate!==value) return 'rate_unavailable';
      break;
    case 'full':
      if (!document.fullscreenElement) {
        const container=v.closest('.nf-player-container') ||
          (location.origin==='https://www.youtube.com' ? document.documentElement : v);
        await container.requestFullscreen();
      }
      break;
    case 'captions_on': case 'captions_off': {
      const tracks = [...v.textTracks].filter(t=>['captions','subtitles'].includes(t.kind));
      if (!tracks.length) return false;
      const current = tracks.find(t=>t.mode==='showing') || tracks[0];
      for (const track of tracks) track.mode = action==='captions_on' && track===current ? 'showing':'disabled';
      break;
    }
    default:return false;
  }
  return true;
}
"""


async def perform(bridge, packet):
    if not await bridge.focus():
        raise InputError("tv_focus", "Open the TV first.")
    if packet.get("action") in {"scroll_up","scroll_down"}:
        await bridge.scroll_page(0, -480 if packet["action"]=="scroll_up" else 480)
        return True
    response = await bridge.request("Runtime.evaluate", {
        "expression": f"({SCRIPT})({json.dumps(packet)})", "returnByValue": True,
        "userGesture": True, "awaitPromise": True})
    result = response.get("result", {}).get("value")
    if result == "rate_unavailable":
        raise InputError("site_speed","This player does not support changing speed.")
    if result == "enter":
        return await bridge.dispatch_key("ok")
    if result is True and packet.get("slot") and packet.get("page","").startswith(
            ("https://www.hotstar.com/", "https://www.netflix.com/")):
        for _ in range(14):
            await asyncio.sleep(.25)
            state = await bridge.evaluate("""(() => {
              if (location.hash.includes('mp-login') || location.pathname.startsWith('/login') ||
                  document.querySelector('input[type=password],input[autocomplete=one-time-code]')) return 'login';
              if ([...document.querySelectorAll('video')].some(v=>!v.paused && v.currentTime>0 && v.clientWidth>300 &&
                  (location.hostname!=='www.netflix.com' || v.closest('[role=dialog],.nf-player-container'))))
                return 'playing';
            })()""")
            if state == "login":
                raise InputError("site_blocked","Sign in on the TV to watch this title.")
            if state == "playing":
                break
    return result is True

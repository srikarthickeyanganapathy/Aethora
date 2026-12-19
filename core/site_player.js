// One synchronous inspection and, at most, one action in the current kiosk document.
// The host passes data only. Websites cannot supply JavaScript or selectors.
({phase, origin, alternate, query, latest, hotstar, ready, expected, queue}) => {
  if (location.origin !== origin) return {kind:'outside'};
  const page = location.href;
  if (expected && expected !== page) return {kind:'changed'};
  const visible = e => e.getClientRects().length && !e.closest('[inert],[aria-hidden=true],[hidden]') &&
    getComputedStyle(e).visibility !== 'hidden';
  const all = (selector, root=document) => Array.from(root.querySelectorAll(selector)).filter(visible);
  const norm = s => (s || '').toLowerCase().normalize('NFC').replace(/[^\p{L}\p{N}\p{M}]+/gu,' ').trim();
  const label = e => (e.getAttribute('aria-label') || e.title || e.innerText || '').trim().slice(0,240);
  const blocked = /(?:\b(?:sign in|log in|login|subscribe|upgrade|pay|rent|buy|purchase|checkout|trial|trailers?|clips?|promos?|teaser|preview|sponsored|delete|remove|download)\b|சந்தா|முன்னோட்டம்|உள்நுழை)/i;
  const link = e => e.closest('a[href]');
  const safe = e => {
    const a = link(e);
    return visible(e) && !e.closest('[disabled],[aria-disabled=true],[download],form') &&
      (!a || (a.origin === origin && !a.username && !a.password && (!a.target || a.target === '_self'))) &&
      !blocked.test(label(e) + ' ' + (a?.pathname || ''));
  };
  const controls = 'a[href],button,[role=button],[role=link]';
  const click = (e, kind) => {
    if (!safe(e)) return {kind:'blocked'};
    e.scrollIntoView({block:'center',behavior:'instant'});
    // A nested series card can intercept a click on its child episode button.
    const a = link(e);
    if (kind === 'latest' && hotstar && a?.pathname.endsWith('/watch')) location.assign(a.href);
    else e.click();
    return {kind, page};
  };
  if (all('input[type=password],input[autocomplete=one-time-code]').length ||
      all('[role=dialog],dialog[open]').some(e => blocked.test(e.innerText)))
    return {kind:'blocked'};
  if (phase === 'search' || phase === 'reveal') {
    const input = all('input:not([disabled]):not([readonly])').find(e =>
      ['search','text'].includes(e.type) && (e.type === 'search' || e.getAttribute('role') === 'searchbox' ||
      /search|தேடு|தேடல்/i.test([e.placeholder,e.name,e.getAttribute('aria-label')].join(' '))));
    if (!input) {
      const icon = all(controls).find(e => /^(search|open search|தேடு|தேடல்)$/.test(norm(label(e))));
      return icon && phase === 'search' ? click(icon,'revealed') : {kind:'wait'};
    }
    const form = input.form;
    if (form && (new URL(form.action, page).origin !== origin || form.method.toLowerCase() !== 'get' ||
        (form.target && form.target !== '_self') ||
        form.querySelector('input[type=password],input[type=email],input[type=payment]'))) return {kind:'blocked'};
    input.focus();
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,query);
    input.dispatchEvent(new Event('input',{bubbles:true}));
    input.dispatchEvent(new Event('change',{bubbles:true}));
    if (form && input.name) {
      // Preserve site submit handlers. Native GET forms otherwise serialize spaces as '+'.
      const submit = event => {
        if (event.target !== form || event.defaultPrevented) return;
        event.preventDefault();
        const target = new URL(form.action, page);
        if (target.origin !== origin || form.method !== 'get') return;
        target.search = new URLSearchParams(new FormData(form)).toString().replaceAll('+','%20');
        location.assign(target.href);
      };
      window.addEventListener('submit', submit);
      try { form.requestSubmit(); } finally { window.removeEventListener('submit', submit); }
      return {kind:'submitted'};
    }
    return {kind:'enter', page};
  }
  if (phase === 'enter') {
    const e = document.activeElement;
    return {kind:e instanceof HTMLInputElement && e.value === query ? 'focused' : 'changed'};
  }
  const latestButton = /^(?:watch |play )?(?:the )?(?:latest|newest|most recent) episode\b|^(?:சமீபத்திய|இன்றைய|புதிய|லேட்டஸ்ட்) எபிசோ/;
  const playButton = /^(?:play|watch|play now|watch now|play movie|watch movie|பார்|இப்போது பார்|பிளே)$/;
  const actionable = all(controls).filter(safe);
  const seek = (nodes, pattern) => nodes.find(e => pattern.test(norm(label(e))));
  const episode = e => {
    const m = label(e).match(/(?:\bS(?:eason)?\s*(\d+)\s*[-,·:]?\s*)?(?:\bE(?:p(?:isode)?)?|எபிசோ(?:டு|ட்))\s*[.#:-]?\s*(\d+)\b/i);
    const combined = label(e).match(/\bS(\d+)E(\d+)\b/i);
    return {e, season:Number(e.dataset.season || combined?.[1] || m?.[1] || 0), no:Number(e.dataset.episode || combined?.[2] || m?.[2])};
  };
  const media = () => all('video,audio').find(e => e.tagName === 'AUDIO' || e.clientWidth >= Math.min(innerWidth*.45,450));
  const marker = () => [page, media()?.currentSrc, navigator.mediaSession?.metadata?.title,
    document.querySelector('[aria-current=true],[aria-current=page],[data-current=true],h1')?.textContent?.slice(0,160)];
  if (phase === 'marker') return {kind:'marker', value:marker()};
  if (phase === 'adjacent') {
    const next = query === 'next';
    const exact = next ? /^(?:play |watch )?(?:next (?:episode|video|track|song)|அடுத்த எபிசோடு?|அடுத்த எபிசோட்)(?: |$)/ :
      /^(?:play |watch )?(?:(?:previous|prev) (?:episode|video|track|song)|முந்தைய எபிசோடு?|முந்தைய எபிசோட்)(?: |$)/;
    const short = next ? /^next$/ : /^(?:prev|previous)$/;
    const valid = e => !e.closest('aside,[data-recommendations],[aria-label*="recommend" i],[class*=carousel i]');
    const candidates = actionable.filter(valid);
    const button = candidates.find(e => {
      const names = [label(e),e.title,e.dataset.testid,e.dataset.uia,e.id].map(x => norm((x || '').replace(/([a-z])([A-Z])/g,'$1 $2')));
      return names.some(x => exact.test(x)) ||
        (e.closest('[class*=player i],[data-player],[id*=player i]') &&
          (names.some(x => short.test(x.replace(/^control /,''))) || short.test(e.rel)));
    });
    if (button) return click(button,'started');
    const show = hotstar && location.pathname.match(/^(\/[a-z]+\/shows\/[^/]+\/\d+)\/[^/]+\/(\d+)\/watch\/?$/);
    let rows = candidates;
    if (show) {
      // Hotstar uses different slugs for the same episode on search and series pages.
      // Read only the current series, and discard the temporary frame after this request.
      let frame = document.querySelector('iframe[data-mom-episodes]');
      if (!frame && ready) {
        frame = document.createElement('iframe');
        frame.dataset.momEpisodes = '1';
        frame.tabIndex = -1;
        frame.inert = true;
        frame.allow = "autoplay 'none'";
        frame.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;opacity:0;pointer-events:none';
        frame.src = origin + show[1];
        document.body.append(frame);
        setTimeout(() => frame.remove(), 8500);
      }
      const doc = frame?.contentDocument;
      if (!doc || doc.location.pathname !== show[1]) return {kind:'wait'};
      rows = all('a[href]',doc).filter(e => safe(e) && e.pathname.startsWith(show[1] + '/') && e.pathname.endsWith('/watch'));
    }
    const numbered = rows.map(episode).filter(x => x.no > 0);
    // Responsive layouts can render the same card in multiple rows.
    const list = [...new Map(numbered.map(x => [show ? x.e.pathname : link(x.e)?.href || x.e, x])).values()];
    const active = list.filter(({e}) => show ? e.pathname.endsWith('/'+show[2]+'/watch') :
      (link(e)?.href === page || e.matches('[aria-current=true],[aria-current=page],[data-current=true],.active,.playing')));
    // Some customer sites remove the list entirely once the player opens.
    if (!active.length && !show && ready && queue) {
      const entry = queue.find(x => x.href === page);
      if (entry) {
        const targets = queue.filter(x => x.season === entry.season && x.no === entry.no + (next ? 1 : -1));
        if (targets.length === 1) {
          const target = new URL(targets[0].href);
          if (target.origin === origin && !target.username && !target.password && target.href !== page) {
            location.assign(target.href);
            return {kind:'started'};
          }
        }
      }
    }
    if (active.length !== 1) return {kind:'wait'};
    const current = active[0];
    const scope = e => e.closest('[data-episodes],ul,ol,[role=list],section,article');
    const targets = list.filter(x => x.season === current.season && x.no === current.no + (next ? 1 : -1) &&
      (show || scope(x.e) === scope(current.e)));
    if (targets.length !== 1) return {kind:'wait'};
    if (show) {
      location.assign(targets[0].e.href);
      return {kind:'started'};
    }
    return click(targets[0].e,'started');
  }
  if (phase === 'verify') {
    const video = all('video,audio').find(e => !e.paused && !e.ended && e.readyState >= 2 &&
      (e.tagName === 'AUDIO' || e.clientWidth >= Math.min(innerWidth*.45,450)));
    if (video) return {kind:'playing', time:video.currentTime};
    const play = seek(actionable, playButton);
    if (ready && play && all('video,audio').length && play.closest('[class*=player], [data-player]')) return click(play, 'started');
    return {kind:'wait'};
  }

  const wanted = norm(query);
  const titles = [wanted, norm(alternate)].filter(Boolean);
  function matches(text) {
    const name = norm(text);
    // JioHotstar labels the active series with its season even for a base-title query.
    return titles.some(t => name === t || (hotstar && name.startsWith(t+' ') &&
      /^\d+$/.test(name.slice(t.length+1))));
  }
  const headings = 'h1,h2,h3,[role=heading],[data-title],img[alt]';
  const named = e => matches(e.getAttribute('data-title')) || matches(e.alt) || matches(label(e).split('\n')[0]);
  if (phase === 'results') {
    const cards = actionable.filter(e => named(e) || all(headings,e).some(named));
    for (const candidate of cards) {
      const nested = all(controls,candidate).filter(safe);
      const direct = nested.find(e => e.tagName === 'A' && latestButton.test(norm(label(e)))) ||
        seek(nested, latestButton);
      if (direct) return click(direct,'latest');
    }
    const card = cards.find(e => norm(label(e).split('\n')[0]) === wanted) || cards[0];
    if (!card) return {kind:'wait'};

    if (!ready) return {kind:'wait'};
    if (!latest && link(card)?.pathname.match(/\/(watch|play)\//)) return click(card,'started');
    return click(card,'detail');
  }
  // Scope episode selection to this programme. Do not pick from recommendation rows.
  const title = all('h1,[data-show-title]').find(e => matches(e.dataset.showTitle) || named(e));
  if (!title) return {kind:'wait'};
  const programme = title?.closest('article,[data-show],main') || document.querySelector('main') || document;
  const items = actionable.filter(e => programme.contains(e) &&
    !e.closest('aside,nav,[data-recommendations],[aria-label*="recommend" i]'));
  const direct = seek(items,latestButton);
  if (direct) return click(direct,'latest');
  if (!ready) return {kind:'wait'};
  const episodes = [];
  for (const e of items) {
    const text = label(e);
    const {season,no} = episode(e);
    const date = Date.parse(e.querySelector('time[datetime]')?.dateTime || e.dataset.airDate || '');
    if (no > 0 || (date && /episode|எபிசோ/i.test(text)))
      episodes.push({e,season,no,date});
  }
  if (episodes.length) {
    const byDate = episodes.every(x => Number.isFinite(x.date));
    if (!byDate && !episodes.every(x => x.no > 0)) return {kind:'ambiguous'};
    episodes.sort((a,b) => byDate ? b.date-a.date : b.season-a.season || b.no-a.no);
    const links = episodes.filter(x => x.no > 0 && link(x.e)).slice(0,100)
      .map(x => ({season:x.season, no:x.no, href:link(x.e).href})).filter(x => x.href.length <= 2048);
    return {...click(episodes[0].e,'latest'), links};
  }
  const video = all('video').find(e => !e.paused && e.readyState >= 2);
  if (video && !latest) return {kind:'started'};
  const play = seek(items,playButton);
  if (play && !latest && !/episodes|season \d|எபிசோ/i.test(programme.innerText || ''))
    return click(play,'started');
  return {kind:'wait'};
}
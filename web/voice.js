/* The phone owns recognition. Only a final transcript crosses the paired socket. */
function createVoiceControl({socket, Toast, page, confirmPower}) {
  const get = id => document.getElementById('voice-' + id);
  const panel = get('panel'), status = get('status'), record = get('record'), wake = get('wake');
  const languages = panel.querySelectorAll('[data-lang]');
  const visible = () => panel.classList.contains('active');
  const port = () => location.origin === 'https://momtv.invalid' && socket.ws?.ws?.port;
  let enabled = false, hands = false, locale = 'ta-IN', serial = 0, ticket = '', web;
  let idle, restart, watchdog;
  const training = get('training'), picker = get('app'), phrase = get('phrase');
  let apps = [];
  const clean = text => text.normalize('NFC').toLowerCase().replace(/[^a-z0-9\u0b80-\u0bff]+/g, ' ').trim();
  const keyFor = id => 'momtv_phrase_v1:' + (socket.phoneId || 'web') + ':' + id;
  function saved(id) {
    try { return localStorage.getItem(keyFor(id)) || ''; } catch { return ''; }
  }
  function setApps(items) {
    apps = items.filter(a => a.id && a.name && a.url);
    get('teach').hidden = !apps.length;
    picker.replaceChildren(...apps.map(a => new Option(a.name, a.id)));
    if (!training.hidden) picker.onchange();
  }
  function teach(value) {
    stop();
    training.hidden = !value;
    wake.hidden = value;
    get('teach').textContent = value ? 'Back to voice control' : 'Teach an app name';
    if (value) picker.onchange();
    render();
  }
  picker.onchange = () => {
    stop();
    phrase.value = saved(picker.value);
    get('forget').hidden = !phrase.value;
  };
  get('teach').onclick = () => teach(training.hidden);
  function storePhrase(forget) {
    stop();
    const value = forget ? '' : phrase.value.trim();
    if (!forget && !clean(value)) return stop('Say or type a phrase first.');
    if (value && apps.some(a => a.id !== picker.value && clean(saved(a.id)) === clean(value)))
      return stop('That phrase is already saved for another app.');
    try {
      if (value) localStorage.setItem(keyFor(picker.value), value);
      else localStorage.removeItem(keyFor(picker.value));
    } catch { return stop('This device cannot save phrases.'); }
    teach(false);
    status.textContent = value ? 'Saved. Tap to try it.' : 'Phrase removed.';
  }
  get('save').onclick = () => storePhrase(false);
  get('forget').onclick = () => storePhrase(true);
  try { if (localStorage.getItem('momtv_voice_language') === 'en-IN') locale = 'en-IN'; } catch {}

  const draft = get('draft'), partial = get('partial'), done = get('done');
  let typing = false, running = false, finishing = false, sending = false, session = 0, pauseTimer;
  function render() {
    const teaching = !training.hidden;
    get('confirm').hidden = true;
    get('title').textContent = typing ? 'Voice typing' : 'Speak to Aethora';
    wake.textContent = hands ? 'Stop hands-free' : 'Start hands-free';
    wake.setAttribute('aria-pressed', String(hands));
    get('options').hidden = typing || teaching;
    get('teach').hidden = typing || !apps.length;
    get('enter-option').hidden = !typing;
    draft.hidden = teaching;
    done.hidden = teaching;
    done.textContent = typing ? 'Send text to TV' : 'Done';
    record.textContent = running ? 'Pause mic' : teaching ? 'Record phrase' : 'Continue speaking';
    record.setAttribute('aria-pressed', String(running));
    draft.readOnly = sending || finishing;
    for (const el of [done,record,wake,get('clear'),get('teach'),...languages]) el.disabled = sending || finishing;
    for (const button of languages) button.setAttribute('aria-pressed', String(button.dataset.lang === locale));
  }
  function cancel() {
    clearTimeout(restart); clearTimeout(watchdog);
    const active = ticket;
    ticket = '';
    if (web) { const old = web; web = null; old.abort(); }
    else if (active && port()) port().postMessage('mic:cancel');
  }
  function stop(message = '') {
    running = hands = finishing = false;
    cancel(); clearTimeout(idle); clearTimeout(pauseTimer);
    status.textContent = message;
    render();
  }
  function close() {
    session++;
    get('confirm').hidden = true;
    sending = false;
    stop();
    if (!training.hidden) teach(false);
    draft.value = partial.textContent = get('last').textContent = '';
    panel.classList.remove('active');
  }
  function renew() {
    clearTimeout(idle);
    if (hands) idle = setTimeout(() => stop('Hands-free stopped'), 90000);
  }
  function schedule() {
    clearTimeout(pauseTimer);
    if (hands && draft.value.trim()) {
      pauseTimer = setTimeout(finish, Number(get('delay').value)*1000);
    }
  }
  function browserListen(id) {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition || !window.isSecureContext) return stop('Use the Android app or speech recognition over HTTPS.');
    const engine = web = new Recognition();
    engine.lang = locale;
    engine.continuous = false;
    engine.interimResults = true;
    engine.onspeechstart = () => { if(ticket===id) clearTimeout(pauseTimer); };
    engine.onresult = event => {
      const lines = Array.from(event.results);
      audio(id, lines.map(r=>r[0].transcript).join(' '), lines.every(r=>r.isFinal) ? '' : 'partial');
    };
    engine.onerror = e => audio(id, '', e.error === 'no-speech' ? 'quiet' : 'Recognition failed · '+e.error);
    engine.onend = () => audio(id, '', 'quiet');
    engine.start();
  }
  function listen() {
    if (!visible() || document.hidden || !enabled || !socket.isConnected) return stop('Connect to the laptop first.');
    cancel();
    running = true;
    const id = ticket = String(++serial);
    status.textContent = hands ? 'Hands-free · Listening…' : 'Listening… Tap ' + (typing ? 'Send when ready.' : 'Done when ready.');
    render();
    try {
      if (port()) port().postMessage('mic:start:' + id + ':' + locale);
      else browserListen(id);
    } catch { stop('Could not start speech recognition. Check microphone permission.'); }
  }
  function append(text) {
    partial.textContent = '';
    if (!text) return;
    draft.value = [draft.value.trim(),text].filter(Boolean).join(' ');
    draft.scrollTop = draft.scrollHeight;
  }
  function audio(id, text, error = '') {
    if (!ticket || ticket !== id || !visible() || document.hidden) return;
    if (error === 'unavailable' && !finishing) {
      try { return browserListen(id); } catch { return stop('Speech recognition unavailable.'); }
    }
    if (error === 'partial' || error === 'started') {
      clearTimeout(pauseTimer); pauseTimer = null; renew();
      if (error === 'partial') partial.textContent = text;
      return;
    }
    ticket = ''; web = null;
    clearTimeout(watchdog);
    if (error === 'permission-ready' && !finishing) { restart = setTimeout(listen,350); return; }
    if (error && error !== 'quiet' && !finishing) {
      append(partial.textContent);
      return stop(error);
    }
    text = (text || partial.textContent || '').trim();
    if (!training.hidden) {
      phrase.value = text.slice(0,120);
      return stop('Check the phrase, then tap Save.');
    }
    append(text);
    if (finishing) return submit();
    if (text) renew();
    if (text || !pauseTimer) schedule();
    if (running) restart = setTimeout(listen,350);
  }
  function finish() {
    if (sending || finishing || !training.hidden) return;
    finishing = true;
    clearTimeout(restart); clearTimeout(pauseTimer);
    if (!ticket) return submit();
    const id = ticket;
    render();
    status.textContent = 'Finishing…';
    watchdog = setTimeout(() => { if(ticket===id) { cancel(); append(partial.textContent); submit(); } },1800);
    try {
      if (web) web.stop();
      else port().postMessage('mic:finish');
    } catch { audio(id,'','quiet'); }
  }
  function submit() {
    const again = hands;
    const current = session;
    const text = draft.value.trim();
    if (!text || text.length > draft.maxLength) return stop(text ? 'Shorten the text before sending.' : 'Speak or type first.');
    sending = true;
    stop(typing ? 'Sending text…' : 'Checking the TV…');
    const request = typing ? {cmd:'voice_type', value:text, enter:get('enter').checked} :
      {cmd:'voice_text', text, speak:get('speak').checked};
    const learned = !typing && clean(text) && apps.find(a=>clean(saved(a.id))===clean(text));
    if (learned) request.learned_app = learned.id;
    if (!socket.send(request, ack => {
      if (current !== session) return;
      sending = false;
      if (ack.status !== 'ok') return stop(ack.error?.message || 'TV connection lost');
      if (ack.clarify) return stop(ack.voice_action);
      if (ack.confirm_popup) {
        const action = ack.confirm_popup;
        const confirm = get('confirm');
        stop('Tap to confirm or cancel.');
        confirm.textContent = {clear:'Clear detected streams',reset:'Restore Aethvyr defaults',download:'Download video'}[action];
        confirm.hidden = false;
        confirm.onclick = ev => {
          if (!ev.isTrusted || session!==current || confirm.hidden) return;
          close();
          socket.send({cmd:'aethvyr_popup',action,confirmed:true}, response=>{
            Toast.show(response.status==='ok' ? 'Aethvyr updated' : response.error?.message || 'Check Aethvyr');
          });
        };
        return;
      }
      if (ack.confirm_power) { close(); return confirmPower(ack.confirm_power); }
      if (ack.voice_page) { close(); page(ack.voice_page); }
      const feedback = typing ? 'Text sent to TV' : text + ' → ' + ack.voice_action;
      Toast.show(feedback, 'info', 3500);
      if (!again || ack.voice_stop || ack.voice_page) return close();
      draft.value = '';
      hands = running = true;
      get('last').textContent = feedback;
      renew(); render();
      restart = setTimeout(listen,request.speak ? 3000 : 400);
    })) { sending = false; stop('Reconnect to your laptop.'); }
  }
  function open(continuous = false, dictation = false) {
    close();
    typing = dictation;
    draft.maxLength = typing ? 2048 : 512;
    get('enter').checked = false;
    panel.classList.add('active');
    hands = continuous;
    renew();
    listen();
  }
  function configure(value) {
    enabled = !!value;
    if (!enabled) close();
  }
  function localVideo() {
    Toast.show('Choose a file on the laptop or use Live Screen', 'info');
    socket.send({cmd:'aethvyr_local'});
  }
  for (const button of languages) button.onclick = () => {
    locale = button.dataset.lang;
    try { localStorage.setItem('momtv_voice_language', locale); } catch {}
    listen();
  };
  function pause() {
    append(partial.textContent);
    stop('Paused · Edit or continue speaking.');
  }
  record.onclick = () => running ? pause() : listen();
  done.onclick = finish;
  draft.onfocus = () => { if (running) pause(); };
  get('clear').onclick = () => {
    const resume = running;
    cancel(); clearTimeout(pauseTimer); pauseTimer = null;
    draft.value = partial.textContent = phrase.value = '';
    if (resume) listen();
  };
  get('cancel').onclick = close;
  get('delay').onchange = schedule;
  wake.onclick = () => {
    if (hands) return pause();
    hands = true;
    renew();
    schedule();
    if (ticket) render(); else listen();
  };
  get('close').onclick = close;
  document.addEventListener('visibilitychange', () => { if (document.hidden && visible()) close(); });
  return {open, type:()=>open(false,true), close, visible, configure, audio, localVideo, setApps};
}

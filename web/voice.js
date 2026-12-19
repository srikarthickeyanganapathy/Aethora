/* The phone owns recognition. Only a final transcript crosses the paired socket. */
function createVoiceControl({socket, Toast}) {
  const get = id => document.getElementById('voice-' + id);
  const panel = get('panel'), status = get('status'), record = get('record'), wake = get('wake');
  const languages = panel.querySelectorAll('[data-lang]');
  const visible = () => panel.classList.contains('active');
  const port = () => location.origin === 'https://momtv.invalid' && socket.ws?.ws?.port;
  let enabled = false, hands = false, locale = 'ta-IN', serial = 0, ticket = '', web;
  let idle, restart, watchdog;
  try { if (localStorage.getItem('momtv_voice_language') === 'en-IN') locale = 'en-IN'; } catch {}

  function render() {
    wake.textContent = hands ? 'Stop hands-free' : 'Start hands-free';
    wake.setAttribute('aria-pressed', String(hands));
    record.hidden = hands;
    record.textContent = ticket ? 'Listening · Cancel' : 'Tap to speak';
    record.setAttribute('aria-pressed', String(!!ticket));
    for (const button of languages) button.setAttribute('aria-pressed', String(button.dataset.lang === locale));
  }
  function cancel() {
    clearTimeout(restart);
    clearTimeout(watchdog);
    const active = ticket;
    ticket = '';
    if (web) { web.abort(); web = null; }
    else if (active && port()) port().postMessage('mic:cancel');
  }
  function stop(message = '') {
    cancel();
    clearTimeout(idle);
    hands = false;
    status.textContent = message;
    render();
  }
  function close() {
    stop();
    panel.classList.remove('active');
  }
  function renew() {
    clearTimeout(idle);
    if (hands) idle = setTimeout(() => stop('Hands-free stopped'), 90000);
  }
  function browserListen(id) {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition || !window.isSecureContext) return stop('Use the Android app or a browser with speech recognition over HTTPS.');
    const engine = web = new Recognition();
    engine.lang = locale;
    engine.continuous = engine.interimResults = false;
    engine.onresult = event => {
      for (const result of Array.from(event.results)) {
        if (result.isFinal) return audio(id, result[0].transcript);
      }
    };
    engine.onerror = event => audio(id, '', event.error === 'no-speech' ? 'quiet' : 'Phone speech recognition failed · ' + event.error);
    engine.onend = () => audio(id, '', 'quiet');
    engine.start();
  }
  function listen() {
    if (!visible() || document.hidden || !enabled || !socket.isConnected) return stop('Connect to the updated laptop app first.');
    cancel();
    const id = ticket = String(++serial);
    status.textContent = 'Listening…';
    render();
    watchdog = setTimeout(() => stop('Tap to try again.'), 25000);
    try {
      if (port()) port().postMessage('mic:start:' + id + ':' + locale);
      else browserListen(id);
    } catch { stop('Could not start speech recognition. Check microphone permission.'); }
  }
  function audio(id, text, error = '') {
    if (!ticket || ticket !== id || !visible() || document.hidden) return;
    if (error === 'unavailable') {
      try { return browserListen(id); } catch { return stop('Speech recognition unavailable.'); }
    }
    ticket = '';
    web = null;
    clearTimeout(watchdog);
    render();
    if (error === 'permission-ready') { restart = setTimeout(listen, 350); return; }
    if (error && error !== 'quiet') return stop(error);
    text = (text || '').trim();
    if (text) {
      renew();
      status.textContent = text;
      if (!socket.send({cmd:'voice_text', text}, ack => {
        if (ack.status === 'ok') Toast.show(text + ' → ' + ack.voice_action, 'info', 3000);
        else Toast.show(ack.error?.message || 'TV connection lost', 'error');
      })) return stop('Reconnect to your laptop.');
      if (!hands) return close();
    } else if (!hands) return stop('No speech heard. Try again.');
    restart = setTimeout(listen, 500);
  }
  function open(continuous = false) {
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
  record.onclick = () => ticket ? stop() : listen();
  wake.onclick = () => {
    if (hands) return stop();
    hands = true;
    renew();
    if (ticket) render(); else listen();
  };
  get('close').onclick = close;
  document.addEventListener('visibilitychange', () => { if (document.hidden && visible()) close(); });
  return {open, close, visible, configure, audio, localVideo};
}

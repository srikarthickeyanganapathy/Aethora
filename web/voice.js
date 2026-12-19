/* Offline commands use the authenticated, ordered transport. Only named actions can run. */
function createVoiceControl({socket, page, Mode, LiveView, Commands, Toast}) {
  const element = name => document.getElementById('voice-' + name);
  const panel = element('panel'), words = element('words'), run = element('run');
  const record = element('record'), status = element('status');
  const languages = [...panel.querySelectorAll('[data-lang]')];
  const visible = () => panel.classList.contains('active');
  const port = () => location.origin === 'https://momtv.invalid' && socket.ws?.ws?.port;
  const apps = {youtube:'YouTube TV',netflix:'Netflix',hotstar:'JioHotstar',airtelxstream:'Airtel Xstream',
    zee5:'ZEE5',netmirror:'NetMirror'};
  const has = (obj,key) => Object.prototype.hasOwnProperty.call(obj,key);
  const keys = {pause:'Pause',play:'Play',rewind:'Rewind',forward:'Skip ahead',
    fullscreen:'Full screen',captions:'Toggle subtitles',back:'Back'};
  const desktop = {files:['win','e'],desktop:['win','d'],switch:['alt','tab']};
  const labels = {...keys,next:'Play next',local:'Choose local videos',files:'Open Files',desktop:'Show desktop',switch:'Switch app',
    scroll_down:'Scroll down',scroll_up:'Scroll up',live:'Live Screen',louder:'Volume up',quieter:'Volume down',
    mute:'Toggle mute',remote:'Remote',home:'TV home'};
  let enabled = false, ticket = '', language = 'auto', recording = false;
  const wake = element('wake');
  let handsFree = false, restart;
  let timer, proposal, counter = 0;

  function render() {
    wake.disabled = !!ticket && !recording && !handsFree;
    wake.hidden = !enabled || !port();
    wake.setAttribute('aria-pressed', String(handsFree));
    wake.textContent = handsFree ? 'Stop hands-free' : 'Start hands-free';
    record.hidden = words.hidden = run.hidden = handsFree;
    record.setAttribute('aria-pressed',String(recording));
    record.textContent = recording ? 'Listening · Tap to finish' : 'Tap to speak';
    record.disabled = !enabled || !port() || (!!ticket && !recording);
    run.disabled = !enabled || !!ticket || !words.value.trim();
    run.textContent = proposal ? 'Confirm · ' + proposal.label : 'Understand';
    words.disabled = !!ticket;
    for (const btn of languages) {
      btn.setAttribute('aria-pressed',String(language === btn.dataset.lang));
      btn.disabled = handsFree || (!!ticket && !recording);
    }
  }

  function listenAgain(message) {
    clearTimeout(timer);
    ticket = '';
    recording = false;
    status.textContent = message;
    render();
    clearTimeout(restart);
    restart = setTimeout(() => {
      if ((handsFree || message === 'Microphone ready') && visible() && !document.hidden && socket.isConnected) begin(true);
    }, 140);
  }
  function cancel(message) {

    clearTimeout(restart);
    handsFree = false;
    if (ticket) {
      if (port()) port().postMessage('mic:cancel');
      if (socket.isConnected) socket.send({cmd:'voice_cancel'});
    }
    clearTimeout(timer);
    recording = false;
    proposal = null;
    ticket = '';
    if (message) status.textContent = message;
    render();
  }
  function close() {
    cancel();
    words.value = '';
    panel.classList.remove('active');
  }
  function configure(value) {
    enabled = Boolean(value);
    if (!enabled) close();
  }

  function begin(mic) {
    if (!enabled || ticket) return;
    ticket = String(++counter);
    proposal = null;
    recording = mic;
    timer = setTimeout(() => cancel('Please try again.'), 26000);
    if (mic) {
      words.value = '';
      status.textContent = handsFree ? 'Listening · Say “இளையராஜா பாட்டு போடு” or “அடுத்தது போடு”' :
        'Say a title to play it, or ask me to control the TV.';
      port().postMessage('mic:start:' + ticket);
    } else {
      status.textContent = 'Understanding on the laptop…';
      send('voice_text', {ticket, text:words.value.trim()});
    }
    render();
  }
  function open(continuous = false) {
    panel.classList.add('active');
    try { language = localStorage.getItem('momtv_voice_language') || 'auto'; } catch (_) {}
    if (!['ta','en','auto'].includes(language)) language = 'auto';
    status.textContent = !enabled ? 'Connect to a laptop with MOM TV 1.11 in the Android app.' :
      'Try “Netflix போடு” or “turn the volume down”.';
    render();
    if (port() && enabled) {
      handsFree = continuous;
      begin(true);
    }
  }

  function send(cmd, values={}) {
    const owner = ticket;
    const accepted = socket.send({cmd,...values}, ack => {
      if (owner === ticket && ack.status !== 'ok') {
        if (handsFree && ack.error?.code === 'voice_busy') return listenAgain('Listening…');
        cancel(ack.error?.message || 'Please try again.');
      }
    });
    if (!accepted) cancel('Check the connection and try again.');
    return accepted;
  }

  function audio(id, encoded, error) {
    if (ticket !== id || !recording || !visible()) return;
    recording = false;
    if (error === 'permission-ready') return listenAgain('Microphone ready');
    if (handsFree && error === 'quiet') return listenAgain('Listening…');
    if (error === 'quiet') error = 'Tap to try again · சத்தம் கேட்கவில்லை';
    if (error || !encoded) return cancel(error || 'Please try again.');
    status.textContent = 'Listening on your laptop…';
    render();
    if (!send('voice_begin')) return;
    // 8 KiB of base64 per message fits the server's 16 KiB envelope limit.
    for (let offset=0; offset<encoded.length; offset+=8192) {
      if (!send('voice_data', {pcm:encoded.slice(offset,offset+8192)})) return;
    }
    send('voice_finish',{ticket,language:handsFree ? (language === 'en' ? 'hands_en' : 'hands') : language});
  }

  function describe(result) {
    const {action,app,destination,query} = result;
    if (action === 'open' && has(apps, app)) return 'Open ' + apps[app];
    if (action === 'youtube_play' && destination === 'youtube' && typeof query === 'string' && query.trim())
      return 'Play “' + query.slice(0,120) + '” on YouTube TV';
    if (action === 'search' && ['youtube','hotstar'].includes(destination) && typeof query === 'string' && query.trim())
      return 'Search ' + apps[destination] + ' for “' + query.slice(0,120) + '”';
    return has(labels,action) ? labels[action] : '';
  }
  function sendAction(packet) {
    if (!socket.send(packet, ack => {
      if (ack.status !== 'ok') Toast.show(ack.error?.message || 'Try again', 'error');
    })) Toast.show('Connect to the laptop first', 'error');
  }
  function localVideo() {
    Toast.show('Choose a file on the laptop or use Live Screen', 'info');
    sendAction({cmd:'aethvyr_local'});
  }
  function execute(item) {
    if (!visible() || !socket.isConnected || !describe(item)) return;
    const {action,app,destination,query,label} = item;
    if (!handsFree) close();
    if (action === 'louder' || action === 'quieter' || action === 'mute') {
      Commands.sendVolume({louder:'up',quieter:'down',mute:'mute'}[action]);
      return;
    }
    if (action === 'live') return Mode.switch('live');
    if (action === 'back' && LiveView.stream) return LiveView.stage.querySelector('[data-win-back]').click();
    if (action === 'remote') return page('remote');
    if (action === 'home') { page('apps'); return Commands.sendHome(); }
    const key = action === 'captions' ? 'subtitles' : action;
    if (LiveView.stream && (has(keys,action) || has(desktop,action) || action.startsWith('scroll_'))) {
      socket.send({cmd:'live_action',stream_id:LiveView.stream,action:key}, ack => {
        if (ack.status !== 'ok') Toast.show(ack.error?.message || 'Tap the target window first.', 'error');
      });
      return;
    }
    if (has(desktop, action)) {
      Mode.switch('desktop');
      if (Mode.current() === 'desktop') socket.send({cmd:'combo',keys:desktop[action]});
      return;
    }
    if (action.startsWith('scroll_')) {
      if (Mode.current() === 'remote') Mode.switch('trackpad');
      socket.send({cmd:'mouse_scroll',dx:0,dy:action === 'scroll_up' ? -520 : 520});
      return;
    }
    if (action === 'next') sendAction({cmd:'youtube_next'});
    if (action === 'youtube_play') sendAction({cmd:'youtube_play',query:query.slice(0,120)});
    if (action === 'local') return localVideo();
    if (action === 'open') sendAction({cmd:'launch',app,url:app});
    if (action === 'search') sendAction({cmd:'search',destination,query:query.slice(0,120)});
    if (has(keys,action)) {
      if (Mode.current() !== 'remote') page('apps');
      Commands.sendKey(key);
    }
    Toast.show(label, 'info');
  }
  function result(data) {
    if (!visible() || !ticket || ticket !== data.ticket || document.hidden) return;
    clearTimeout(timer);
    ticket = '';
    recording = false;
    if (!handsFree && data.heard) words.value = data.heard;
    const label = describe(data);
    if (handsFree) {
      if (data.action === 'stop_listening') return cancel('Hands-free stopped');
      if (data.error) return listenAgain(data.error);
      if (!label || data.confirm || (LiveView.stream && data.action === 'open')) {
        return listenAgain(data.heard ? 'Please say it again · மீண்டும் சொல்லுங்கள்' : 'Listening…');
      }
      execute({...data,label});
      return listenAgain(label);
    }
    if (!label) {
      status.textContent = data.error || 'Please rephrase or edit the words. Try “volume கொஞ்சம் குறை”.';
    } else {
      proposal = {...data,label};
      if (!data.confirm && !has(desktop,data.action) && data.action !== 'live' &&
          !(LiveView.stream && ['open','home','remote','local'].includes(data.action))) return execute(proposal);
      status.textContent = 'Is this what you meant?';
    }
    render();
  }

  for (const button of languages) button.onclick = () => {
    language = button.dataset.lang;
    try { localStorage.setItem('momtv_voice_language',language); } catch (_) {}
    render();
  };
  wake.onclick = () => {
    if (handsFree) return cancel('Hands-free stopped');
    if (!enabled || !port() || (ticket && !recording)) return;
    words.value = '';
    handsFree = true;

    if (recording) {
      status.textContent = 'Listening · Say “அடுத்தது போடு” for the next video.';
      render();
    } else begin(true);
  };
  record.onclick = () => recording ? port()?.postMessage('mic:finish') : begin(true);
  element('close').onclick = close;
  panel.onclick = event => { if (event.target === panel) close(); };
  words.oninput = () => { proposal = null; render(); };
  words.onkeydown = event => { if (event.key === 'Enter' && !event.isComposing) run.click(); };
  run.onclick = () => proposal ? execute(proposal) : begin(false);
  document.addEventListener('visibilitychange', () => { if (document.hidden && visible()) close(); });
  return {open, close, visible, result, audio, configure, localVideo};
}

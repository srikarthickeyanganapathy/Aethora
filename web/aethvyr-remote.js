/* Aethvyr 2.10.6 popup controls. */
(() => {
  const panel = document.getElementById('aethvyr-controls');
  const status = panel.querySelector('[data-aethvyr-status]');
  const streams = panel.querySelector('[data-streams]');
  const videos = streams.querySelector('select');
  const settings = panel.querySelector('#player-options');
  const fields = settings.querySelector('[data-fields]');
  let send, privileged = false;
  let busy = false;
  let generation = 0;
  function controls() {
    for (const control of panel.querySelectorAll('[data-player-command], [data-native] select,[data-history] button,[data-local], [data-rescan], [data-streams] > *, [data-fields] :is(input,select)'))
      control.disabled = busy || !send;
    panel.querySelector('[data-aethvyr-refresh]').disabled = busy || !send;
  }

  function request(cmd, extra, complete) {
    if (busy || !send) return;
    const ticket = generation;
    busy = true;
    controls();
    if (send({ cmd, ...extra }, ack => {
      if (ticket !== generation) return;
      busy = false;
      if (ack.status === 'ok') complete(ack);
      else {
        status.textContent = ack.error?.message || 'Aethvyr request failed';
        if (ack.error?.code === 'aethvyr_unavailable') {
          settings.hidden = streams.hidden = true;
          status.textContent += ' Use the website player with Smart TV or Live Screen.';
        }
      }
      controls();
    })) return;
    busy = false;
    status.textContent = 'Connect to MOM TV first';
    controls();
  }

  function refresh(action = 'list', extra = {}) {
    if (busy || !send) return;
    status.textContent = action === 'launch' ? 'Opening player…' : 'Checking Aethvyr…';
    request('aethvyr_popup', {action, ...extra}, ({result}) => {
      const find = selector => panel.querySelector(selector);
      const site = result.native;
      find('[data-native]').hidden = !site;
      find('[data-session]').hidden = !result.player && (!site || site.mode === 'original');
      for (const name of ['download','close']) find('[data-player-command='+name+']').hidden = !result.player;
      find('[data-player-command=download]').hidden = !privileged || !result.player;
      if (site) {
        find('[data-native-mode]').value = site.mode;
        find('[data-player-command=cinema]').setAttribute('aria-pressed',String(site.cinema));
        find('[data-shade]').hidden = !site.cinema;
        find('[data-shade]').value = site.shade || 'dark';
      }
      const activity = result.activity;
      find('[data-activity]').textContent = activity ?
        [activity.bitrate, activity.cache+' cached', activity.ahead+' s ahead',activity.workers+' workers'].join(' · ') :
        'No playback activity';
      const history = find('[data-history]');
      history.replaceChildren();
      for (const item of result.history || []) {
        const btn = document.createElement('button');
        btn.textContent = item.title + ' · ' + item.minutes + ' min';
        btn.onclick = () => refresh('resume', {token:item.token});
        history.append(btn);
      }
      if (!history.children.length) history.textContent = 'No unfinished videos';
      if (action === 'link') find('[data-link]').value = '';
      const previous = videos.value;
      videos.replaceChildren(...result.streams.map(({type,token,ad,height}, i) =>
        new Option((ad ? 'Possible ad ' : 'Video ') + (i+1) + ' · ' + type.toUpperCase() + (height ? ' · '+height+'p' : ''), token, false, token === previous)));
      streams.hidden = !videos.options.length;
      settings.hidden = !result.fields.length;
      fields.replaceChildren(...result.fields.map(({key,label,value,options}) => {
        const row = document.createElement('label');
        row.textContent = label;
        const input = document.createElement(options.length ? 'select' : 'input');
        if (options.length) {
          for (const [id,name] of options) input.add(new Option(name,id));
          input.value = String(value);
        } else {
          input.type = 'checkbox';
          input.checked = Boolean(value);
        }
        input.onchange = () => {
          const next = options.length ? input.value : String(input.checked);
          if (options.length) input.value = String(value);
          else input.checked = Boolean(value);
          refresh('set', {key, value: next});
        };
        row.append(input);
        return row;
      }));
      if (!result.fallback && ['launch','link','resume','close'].includes(action)) {
        const current = generation;
        setTimeout(() => { if (generation === current && panel.getClientRects().length) refresh(); }, 1400);
      }
      if (result.fallback) {
        status.textContent = 'Using the website player. Use Remote or Live Screen.';
      } else if (action === 'set') status.textContent = 'Setting saved';
      else if (['resume','library','download','clear','close','link','toggle','mute'].includes(action)) {
        status.textContent = {resume:'Opened on TV',library:'Library opened on TV',download:'Download requested',
          clear:'Stream list cleared',close:'Player closed',link:'Opening video',toggle:'Playback toggled',mute:'Mute toggled'}[action];
      } else {
        status.textContent = action === 'launch' ? 'Opened in Aethvyr 2.10.6. Use Remote to control playback.' :
          'Aethvyr 2.10.6 · ' + (videos.options.length ? 'Choose a video.' : 'Play a video on the website, then scan again.');
      }
    });
  }

  panel.querySelector('[data-native-mode]').onchange = e => refresh('mode',{value:e.target.value});
  panel.querySelector('[data-shade]').onchange = e => refresh('shade',{value:e.target.value});
  for (const btn of panel.querySelectorAll('[data-player-command]')) btn.onclick = () => {
    const action = btn.dataset.playerCommand;
    refresh(action,action === 'link' ? {url:panel.querySelector('[data-link]').value.trim()} : {});
  };
  panel.querySelector('[data-local]').onclick = () => {
    status.textContent = 'Opening the laptop file chooser…';
    request('aethvyr_local', {}, () => {
      status.textContent = 'Choose videos on the laptop. You can use Live Screen to select them.';
    });
  };
  panel.querySelector('[data-aethvyr-refresh]').onclick = () => refresh();
  panel.querySelector('[data-rescan]').onclick = () => refresh('scan');
  panel.querySelector('[data-launch]').onclick = () => refresh('launch', {token:videos.value});
  window.MomAethvyrControls = {
    refresh,
    configure(enabled, transport, approved = false) {
      privileged = approved;
      for (const control of panel.querySelectorAll('[data-player-command=library],[data-player-command=clear],[data-player-command=download]'))
        control.hidden = !approved;
      panel.querySelector('[data-history]').hidden = !approved;
      settings.hidden = streams.hidden = true;
      panel.querySelector('[data-history]').replaceChildren();
      panel.querySelector('[data-session]').hidden = panel.querySelector('[data-native]').hidden = true;
      videos.replaceChildren();
      fields.replaceChildren();
      generation++;
      busy = false;
      status.textContent = enabled ? 'Scan to find videos' : 'Enable Aethvyr on this MOM TV host';
      send = enabled ? transport : null;
      panel.open = true;
      controls();
    },
  };
})();

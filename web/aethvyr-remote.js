/* Aethvyr 2.10.6 popup controls. */
(() => {
  const panel = document.getElementById('aethvyr-controls');
  const status = panel.querySelector('[data-aethvyr-status]');
  const streams = panel.querySelector('[data-streams]');
  const videos = streams.querySelector('select');
  const settings = panel.querySelector('#player-options');
  const fields = settings.querySelector('[data-fields]');
  let send;
  let busy = false;
  let generation = 0;
  function controls() {
    for (const control of panel.querySelectorAll('[data-rescan], [data-streams] > *, [data-fields] :is(input,select)'))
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
      if (result.fallback) {
        status.textContent = 'Using the website player. Use Remote or Live Screen.';
      } else if (action === 'set') status.textContent = 'Setting saved';
      else {
        status.textContent = action === 'launch' ? 'Opened in Aethvyr 2.10.6. Use Remote to control playback.' :
          'Aethvyr 2.10.6 · ' + (videos.options.length ? 'Choose a video.' : 'Play a video on the website, then scan again.');
      }
    });
  }

  panel.querySelector('[data-aethvyr-refresh]').onclick = () => refresh();
  panel.querySelector('[data-rescan]').onclick = () => refresh('scan');
  panel.querySelector('[data-launch]').onclick = () => refresh('launch', {token:videos.value});
  window.MomAethvyrControls = {
    refresh,
    configure(enabled, transport) {
      settings.hidden = streams.hidden = true;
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

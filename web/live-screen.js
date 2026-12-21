/* Receive an approved monitor stream and map the visible video content to its source. */
(function (root) {
  'use strict';

  function mapVideoPoint(rect, frameWidth, frameHeight, x, y, clamp = false) {
    if (Math.min(rect.width, rect.height, frameWidth, frameHeight) <= 0) return null;
    const scale = Math.min(rect.width / frameWidth, rect.height / frameHeight);
    const width = frameWidth * scale, height = frameHeight * scale;
    const nx = (x - rect.left - (rect.width - width) / 2) / width;
    const ny = (y - rect.top - (rect.height - height) / 2) / height;
    if (!clamp && (nx < 0 || nx > 1 || ny < 0 || ny > 1)) return null;
    return { x: Math.max(0, Math.min(1, nx)), y: Math.max(0, Math.min(1, ny)) };
  }

  function iceReady(peer) {
    if (peer.iceGatheringState === 'complete') return Promise.resolve();
    return new Promise((resolve, reject) => {
      const finish = (error) => {
        clearTimeout(timer);
        peer.removeEventListener('icegatheringstatechange', changed);
        if (error) reject(error); else resolve();
      };
      const changed = () => { if (peer.iceGatheringState === 'complete') finish(); };
      const timer = setTimeout(() => finish(new Error('WebRTC could not gather local addresses')), 5000);
      peer.addEventListener('icegatheringstatechange', changed);
      changed();
    });
  }

  class TapProbe {
    constructor(panel, video, request) {
      this.video = video;
      this.request = request;
      this.panel = panel.querySelector('[data-live-probe]');
      this.startButton = panel.querySelector('[data-live-probe-start]');
      this.finishButton = panel.querySelector('[data-live-probe-finish]');
      this.status = panel.querySelector('[data-live-probe-status]');
      this.startButton.addEventListener('click', () => this.start());
      this.finishButton.addEventListener('click', () => this.finish());
      this.stop();
    }

    allow(enabled, autoStart) {
      this.panel.hidden = !enabled;
      this.autoStart = autoStart;
    }

    connected(stream) {
      this.stream = stream;
      this.startButton.disabled = !this.video.requestVideoFrameCallback;
      if (this.autoStart && !this.startButton.disabled) this.start();
    }

    async start() {
      if (!this.stream) return;
      this.startButton.disabled = true;
      if (!this.context) {
        const canvas = document.createElement('canvas');
        canvas.width = 1;
        canvas.height = 4;
        this.context = canvas.getContext('2d', { willReadFrequently: true });
      }
      try {
        await this.request('live_measure', { stream_id: this.stream, action: 'reset' });
        this.active = true;
        this.samples = 0;
        this.status.textContent = 'Tap the fixture target and wait for each color change.';
      } catch (error) {
        this.status.textContent = error.message;
        this.startButton.disabled = false;
      }
    }

    color(point) {
      const width = this.video.videoWidth, height = this.video.videoHeight;
      if (!width || !height) return 0;
      const x = point.x * width, y = point.y * height;
      const offsets = [[-18, 0], [18, 0], [0, -18], [0, 18]];
      for (const [i, [dx, dy]] of offsets.entries()) {
        const px = Math.max(0, Math.min(width - 1, x + dx));
        const py = Math.max(0, Math.min(height - 1, y + dy));
        this.context.drawImage(this.video, px, py, 1, 1, 0, i, 1, 1);
      }
      const pixels = this.context.getImageData(0, 0, 1, 4).data;
      let score = 0;
      for (let i = 0; i < pixels.length; i += 4) {
        const [red, green, blue] = pixels.subarray(i, i + 3);
        if (red > green + 55 && red > blue + 55) score++;
        if (green > red + 55 && green > blue + 55) score--;
      }
      return Math.abs(score) >= 2 ? Math.sign(score) : 0;
    }

    arm(point, started) {
      if (!this.active || this.pending || !this.context) return;
      const color = this.color(point);
      if (!color) {
        this.status.textContent = 'Tap the crosshair on the red or green fixture.';
        return;
      }
      this.pending = { point, color, started };
      this.timer = setTimeout(() => {
        this.pending = null;
        this.status.textContent = 'No color change detected. Try the next tap.';
      }, 3000);
    }

    frame(now, metadata) {
      const pending = this.pending;
      if (!pending || this.color(pending.point) !== -pending.color) return;
      this.pending = null;
      clearTimeout(this.timer);
      const ms = (metadata.expectedDisplayTime ?? now) - pending.started;
      if (ms < 0 || ms > 3000) return;
      const stream = this.stream;
      this.request('live_measure', { stream_id: stream, action: 'sample', ms }).then(({ samples }) => {
        if (this.stream !== stream) return;
        this.samples = samples;
        this.finishButton.disabled = samples < 5;
        this.status.textContent = samples + ' taps measured';
        if (samples === 32) this.finish();
        else if (samples === 12 || samples === 20 || samples === 28) {
          // Checkpoint on the host so changing apps on the phone cannot lose a timing run.
          this.request('live_measure', { stream_id: stream, action: 'finish' }).catch(() => {});
        }
      }).catch((error) => {
        if (this.stream === stream) this.status.textContent = error.message;
      });
    }

    async finish() {
      if (!this.active || this.samples < 5) return;
      this.active = false;
      this.pending = null;
      clearTimeout(this.timer);
      this.finishButton.disabled = true;
      try {
        const result = await this.request('live_measure', { stream_id: this.stream, action: 'finish' });
        this.status.textContent = result.median_ms + ' ms median · ' + result.p95_ms +
          ' ms p95 (' + result.samples + ' taps)';
      } catch (error) {
        this.status.textContent = error.message;
      }
      this.startButton.disabled = !this.stream;
    }

    stop() {
      clearTimeout(this.timer);
      this.stream = this.pending = null;
      this.active = false;
      this.startButton.disabled = this.finishButton.disabled = true;
      this.status.textContent = '';
    }
  }

  class LiveScreenView {
    constructor(panel, send) {
      this.panel = panel;
      this.send = send;
      this.video = panel.querySelector('video');
      this.image = panel.querySelector('.live-stage img');
      this.compat = panel.querySelector('[data-live-frames]');
      this.epoch = 0;
      this.stage = panel.querySelector('.live-stage');
      this.select = panel.querySelector('select');
      this.startButton = panel.querySelector('[data-live-start]');
      this.stopButton = panel.querySelector('[data-live-stop]');
      this.status = panel.querySelector('[data-live-status]');
      this.metrics = panel.querySelector('[data-live-metrics]');
      this.pointers = new Map();
      this.probe = new TapProbe(panel, this.video, (...args) => this.request(...args));
      this.profile = 2;
      this.trackEpoch = 0;
      this.fullButton = panel.querySelector('[data-live-full]');
      this.exitButton = panel.querySelector('[data-live-exit]');
      this.dragSwitch = panel.querySelector('[data-live-drag]');
      this.dragSwitch.onclick = () => {
        this.cancelPointer();
        const drag = this.dragSwitch.getAttribute('aria-pressed') !== 'true';
        this.dragSwitch.setAttribute('aria-pressed', String(drag));
        this.dragSwitch.textContent = drag ? 'Drag on' : 'Drag';
      };
      this.zoom = panel.querySelector('input[type="range"]');
      this.focus = this.stage.querySelector('[data-focus]');
      this.sheet = this.stage.querySelector('[data-button-sheet]');
      this.hint = this.stage.querySelector('[data-hint]');
      this.focus.onclick = () => {
        this.cancelPointer();
        if (this.zoom.value > 1 || this.choosing) this.resetZoom();
        else {
          this.choosing = true;
          this.hint.textContent = 'Tap where you want to zoom';
          this.focus.textContent = 'Cancel';
          this.focus.setAttribute('aria-pressed', 'true');
          this.hint.hidden = false;
        }
      };
      this.stage.querySelector('[data-buttons]').onclick = () => this.showButtons();
      this.stage.querySelector('[data-dismiss]').onclick = () => this.hideButtons();
      this.stage.querySelector('[data-end]').onclick = () => this.stop();
      this.fullButton.addEventListener('click', () => {
        if (this.readyForFull) this.expand(true);
        else { this.pendingFull = true; this.start(); }
      });
      this.exitButton.addEventListener('click', () => this.expand(false));
      this.stage.querySelector('[data-win-back]').onclick = async () => {
        this.cancelPointer();
        const id = this.stream;
        try { await this.request('live_back', {stream_id:id}); }
        catch (error) {
          if (id !== this.stream) return;
          this.resetZoom();
          this.hint.textContent = error.message;
          this.hint.hidden = false;
          setTimeout(() => { if (!this.choosing) this.hint.hidden = true; }, 2500);
        }
      };
      document.addEventListener('fullscreenchange', () => {
        if (!document.fullscreenElement && this.expanded) this.expand(false);
      });
      document.addEventListener('keydown', event => {
        if (event.key === 'Escape' && this.expanded) this.expand(false);
      });
      this.startButton.addEventListener('click', () => this.start());
      this.stopButton.addEventListener('click', () => this.stop());
      panel.querySelector('[data-live-refresh]').addEventListener('click', () => this.listDisplays());
      this.zoom.addEventListener('input', (event) => {
        this.cancelPointer();
        this.transform(Number(event.target.value), .5, .5);
      });
      this.stage.addEventListener('pointerdown', (event) => this.pointerDown(event));
      this.stage.addEventListener('pointermove', (event) => this.pointerMove(event));
      this.stage.addEventListener('pointerup', (event) => this.pointerUp(event));
      for (const name of ['pointercancel', 'lostpointercapture']) {
        this.stage.addEventListener(name, (event) => {
          if (this.pointers.has(event.pointerId)) this.cancelPointer();
        });
      }
      this.stage.addEventListener('wheel', (event) => {
        if (event.target.closest('[data-button-sheet],.touch-bar') || !this.canTouch()) return;
        const point = this.point(event);
        if (!point) return;
        event.preventDefault();
        const scale = event.deltaMode === 1 ? 36 : event.deltaMode === 2 ? 240 : 1;
        this.queueMotion('scroll', point, event.deltaX * scale, event.deltaY * scale);
      }, { passive: false });
      this.stage.addEventListener('contextmenu', (event) => event.preventDefault());
      this.video.addEventListener('playing', () => {
        if (this.stream && this.peer) {
          this.status.textContent = 'Live · ' + this.display.name;
          this.previewReady();
          if (!this.probe.stream) this.probe.connected(this.stream);
        }
      });
      window.addEventListener('resize', () => this.cancelPointer());
      window.addEventListener('pagehide', () => this.stop());
      document.addEventListener('visibilitychange', () => {
        if (document.hidden) this.stop();
      });
    }

    transform(scale, x, y) {
      this.choosing = false;
      this.hint.hidden = true;
      this.zoom.value = String(scale);
      this.focus.textContent = scale > 1 ? 'Fit' : 'Zoom';
      this.focus.setAttribute('aria-pressed', String(scale > 1));
      for (const surface of [this.image, this.video]) {
        surface.style.transformOrigin = (100*x) + '% ' + (100*y) + '%';
        surface.style.transform = scale > 1 ? 'scale(' + scale + ')' : '';
      }
    }

    resetZoom() { this.transform(1, .5, .5); }

    back() {
      if (!this.sheet.hidden) this.hideButtons();
      else if (this.choosing || this.zoom.value > 1) this.resetZoom();
      else if (this.expanded) this.expand(false);
      else return false;
      return true;
    }

    hideButtons() {
      this.sheet.hidden = true;
      this.sheet.querySelector('[data-native-list]').replaceChildren();
      this.sheet.querySelector('[data-caption]').textContent = '';
      this.buttonsTicket = null;
    }

    async showButtons() {
      this.cancelPointer();
      this.hideButtons();
      this.sheet.hidden = false;
      const ticket = this.buttonsTicket = {};
      const caption = this.sheet.querySelector('[data-caption]');
      const list = this.sheet.querySelector('[data-native-list]');
      caption.textContent = 'Finding visible buttons…';
      try {
        const {buttons} = await this.request('live_buttons', {stream_id:this.stream});
        if (this.buttonsTicket !== ticket) return;
        caption.textContent = buttons.length ? buttons[0].app : 'No supported buttons here. Use touch.';
        for (const item of buttons) {
          const button = document.createElement('button');
          button.textContent = item.label;
          button.onclick = async () => {
            list.replaceChildren();
            caption.textContent = 'Checking window…';
            try {
              await this.request('live_press', {stream_id:this.stream, button:item.id});
              if (this.buttonsTicket === ticket) this.hideButtons();
            } catch (error) {
              if (this.buttonsTicket === ticket) caption.textContent = error.message;
            }
          };
          list.append(button);
        }
      } catch (error) {
        if (this.buttonsTicket === ticket) caption.textContent = error.message;
      }
    }

    expand(enabled) {
      if (enabled === Boolean(this.expanded) || (enabled && !this.stream)) return;
      this.cancelPointer();
      this.hideButtons();
      this.expanded = enabled;
      document.body.classList.toggle('preview-open', enabled);
      this.stage.classList.toggle('expanded', enabled);
      this.onExpand?.(enabled);
      if (enabled) {
        this.resetZoom();
        if (location.origin !== 'https://momtv.invalid' && this.stage.requestFullscreen) {
          this.stage.requestFullscreen().catch(() => {}); // Fixed viewport remains available.
        }
        this.exitButton.focus({preventScroll:true});
      } else {
        if (document.fullscreenElement === this.stage) document.exitFullscreen().catch(() => {});
        this.fullButton.focus({preventScroll:true});
      }
    }

    previewReady() {
      if (this.readyForFull) return;
      this.readyForFull = true;
      this.stage.classList.add('streaming');
      this.fullButton.disabled = false;
      if (this.pendingFull || location.origin === 'https://momtv.invalid') this.expand(true);
      this.pendingFull = false;
    }

    request(cmd, payload = {}, timeout = 18000) {
      return new Promise((resolve, reject) => {
        const timer = setTimeout(() => reject(new Error('Live Screen request timed out')), timeout);
        if (!this.send({ cmd, ...payload }, (ack) => {
          clearTimeout(timer);
          if (ack.status === 'ok') resolve(ack);
          else reject(new Error(ack.error?.message || 'Live Screen request failed'));
        })) {
          clearTimeout(timer);
          reject(new Error('Connect to Aethora first'));
        }
      });
    }

    allowProbe(enabled, autoStart) { this.probe.allow(enabled, autoStart); }

    async listDisplays() {
      if (this.peer || this.frames) return;
      this.fullButton.disabled = this.startButton.disabled = true;
      try {
        const { displays } = await this.request('live_displays');
        const resume = this.resumeDevice;
        this.resumeDevice = null;
        const previous = resume || this.select.value;
        this.select.replaceChildren(...displays.map((display) => {
          const suffix = display.primary ? ' · Primary' : '';
          const id = /DISPLAY[0-9]+$/i.exec(display.device)?.[0] || display.device;
          return new Option(display.name + ' · ' + id + ' · ' + display.width + ' × ' + display.height + suffix, display.device);
        }));
        if (displays.some((display) => display.device === previous)) this.select.value = previous;
        if (resume && previous === this.select.value && !this.panel.hidden && !document.hidden) {
          this.start();
          return;
        }
        this.status.textContent = displays.length ? 'Choose a display, then tap Start preview.' : 'No displays available';
      } catch (error) {
        this.status.textContent = error.message;
      } finally {
        this.fullButton.disabled = this.startButton.disabled = !this.select.value || !!this.peer || !!this.frames;
      }
    }

    configure(available) {
      this.compat.parentElement.hidden = !available;
      this.fallbackAvailable = available;
      this.compat.checked = available && !window.RTCPeerConnection;
      this.compat.disabled = !window.RTCPeerConnection;
    }

    async startFrames(epoch) {
      this.frames = true;
      this.profile = 1;
      this.lastChange = 0;
      this.video.hidden = true;
      this.image.hidden = false;
      try {
        const answer = await this.request('live_frames', {device: this.select.value});
        if (epoch !== this.epoch) {
          this.send({cmd:'live_stop', stream_id:answer.stream_id});
          return;
        }
        this.stream = answer.stream_id;
        this.display = answer.display;
        while (epoch === this.epoch) {
          const began = performance.now();
          const frame = await this.request('live_frame', {stream_id:this.stream}, 5000);
          if (epoch !== this.epoch) return;
          const src = 'data:image/jpeg;base64,' + frame.jpeg;
          const next = new Image();
          next.src = src;
          await next.decode();
          if (epoch !== this.epoch) return;
          const now = performance.now();
          const target = now - began > 160 || now < this.interactionUntil ? 0 : 1;
          if (target !== this.profile && now - this.lastChange > 2400) {
            this.lastChange = now;
            this.send({cmd:'live_quality', stream_id:this.stream, profile:target}, ack => {
              if (this.epoch === epoch && ack.status === 'ok') this.profile = ack.profile;
            });
          }
          this.image.src = src;
          this.previewReady();
          this.status.textContent = 'Live · ' + this.display.name;
          await new Promise(requestAnimationFrame);
        }
      } catch (error) {
        if (epoch === this.epoch) this.recover(error.message);
      }
    }

    recover(message) {
      if (!this.peer && !this.frames) return;
      const retry = this.fallbackAvailable && !document.hidden && !this.panel.hidden && !this.retried;
      const full = this.pendingFull || this.expanded;
      this.stop(message);
      if (!retry) return;
      this.compat.checked = true;
      this.pendingFull = full;
      this.start(true);
    }

    async start(retry = false) {
      if (!this.select.value || this.peer || this.frames || this.panel.hidden) return;
      this.retried = retry;
      this.startButton.disabled = this.select.disabled = true;
      this.stopButton.disabled = false;
      this.status.textContent = retry ? 'Reconnecting in compatibility mode…' : 'Starting Windows capture…';
      this.compat.disabled = true;
      const epoch = ++this.epoch;
      if (this.compat.checked) return this.startFrames(epoch);
      let peer;
      try { peer = new RTCPeerConnection({ iceServers: [] }); }
      catch (_) {
        if (this.fallbackAvailable) { this.compat.checked = true; return this.startFrames(epoch); }
        this.stop('WebRTC unavailable.'); return;
      }
      this.peer = peer;
      this.profile = 2;
      this.stable = 0;
      this.previous = null;
      this.latencies = [];
      peer.onconnectionstatechange = () => {
        if (this.peer !== peer) return;
        if (['failed', 'closed'].includes(peer.connectionState)) {
          this.recover('The video connection ended. Start again to reconnect.');
        }
      };
      peer.ontrack = ({ track, receiver }) => {
        if (this.peer !== peer) return;
        if ('jitterBufferTarget' in receiver) {
          try { receiver.jitterBufferTarget = 0; } catch (_) {}
        }
        this.video.srcObject = new MediaStream([track]);
        this.video.play().catch(() => {
          if (this.peer === peer) this.recover('The browser could not play the Live Screen preview');
        });
        this.watchFrames(peer);
      };
      try {
        peer.addTransceiver('video', { direction: 'recvonly' });
        await peer.setLocalDescription(await peer.createOffer());
        await iceReady(peer);
        if (this.peer !== peer) return;
        const answer = await this.request('live_offer', {
          device: this.select.value, sdp: peer.localDescription.sdp,
        });
        if (this.peer !== peer) {
          this.send({ cmd: 'live_stop', stream_id: answer.stream_id });
          return;
        }
        this.stream = answer.stream_id;
        this.display = answer.display;
        this.status.textContent = 'Waiting for video…';
        await peer.setRemoteDescription({ type: 'answer', sdp: answer.sdp });
        if (this.peer !== peer) return;
        this.heartbeat = setInterval(() => {
          this.send({ cmd: 'live_heartbeat', stream_id: this.stream });
        }, 1000);
        this.statsTimer = setInterval(() => this.adjustQuality(peer), 1500);
        this.lastFrame = performance.now();
        this.watchdog = setInterval(() => {
          if (this.peer !== peer) return;
          const count = this.video.getVideoPlaybackQuality?.().totalVideoFrames;
          if (count && count !== this.frameCount) {
            this.frameCount = count;
            this.lastFrame = performance.now();
          }
          if (performance.now() - this.lastFrame > (this.readyForFull ? 3500 : 6000))
            this.recover('Video stalled. Start preview again.');
        }, 750);
      } catch (error) {
        if (this.peer === peer) this.recover(error.message);
      }
    }

    watchFrames(peer) {
      if (!this.video.requestVideoFrameCallback) return;
      const callback = (now, meta) => {
        if (this.peer !== peer) return;
        this.lastFrame = performance.now();
        this.probe.frame(now, meta);
        const estimate = meta.expectedDisplayTime - meta.captureTime;
        if (Number.isFinite(estimate) && estimate >= 0 && estimate < 5000) {
          this.latencies.push(estimate);
          if (this.latencies.length > 180) this.latencies.shift();
        }
        this.videoFrame = this.video.requestVideoFrameCallback(callback);
      };
      this.videoFrame = this.video.requestVideoFrameCallback(callback);
    }

    async adjustQuality(peer) {
      if (this.peer !== peer || peer.connectionState !== 'connected') return;
      let report;
      try { report = await peer.getStats(); } catch (_) { return; }
      if (this.peer !== peer) return;
      const video = [...report.values()].find(({ type, kind }) => type === 'inbound-rtp' && kind === 'video');
      if (video && this.previous) {
        const received = video.packetsReceived - this.previous.packetsReceived;
        const lost = Math.max(0, video.packetsLost - this.previous.packetsLost);
        const emitted = video.jitterBufferEmittedCount - this.previous.jitterBufferEmittedCount;
        const delay = (video.jitterBufferDelay - this.previous.jitterBufferDelay) / emitted;
        let next = this.profile;
        if ((lost > 2 && lost / (lost + received) > 0.03) || (emitted > 5 && delay > 0.18)) {
          this.stable = 0;
          next = Math.max(0, next - 1);
        } else if (performance.now() < this.interactionUntil) {
          this.stable = 0;
          next = Math.min(1, next);
        } else if (received > 15 && ++this.stable >= 3) {
          this.stable = 0;
          next = Math.min(2, next + 1);
        }
        if (next !== this.profile) {
          this.send({ cmd: 'live_quality', profile: next, stream_id: this.stream }, (ack) => {
            if (this.peer === peer && ack.status === 'ok') this.profile = ack.profile;
          });
        }
      }
      this.previous = video;
      const values = this.latencies.slice().sort((a, b) => a - b);
      const size = this.video.videoWidth + ' × ' + this.video.videoHeight;
      this.metrics.textContent = values.length < 10 ? size :
        size + ' · WebRTC estimate ' + Math.round(values[Math.floor(values.length / 2)]) +
        ' ms median, ' + Math.round(values[Math.ceil(values.length * 0.95) - 1]) + ' ms p95';
    }

    stop(message = 'Preview stopped', tellHost = true) {
      const peer = this.peer, stream = this.stream;
      this.cancelPointer(tellHost);
      this.hideButtons();
      this.resetZoom();
      this.resumeDevice = null;
      this.dragSwitch.setAttribute('aria-pressed','false');
      this.dragSwitch.textContent = 'Drag';
      this.expand(false);
      this.readyForFull = this.pendingFull = false;
      this.stage.classList.remove('streaming');
      this.fullButton.disabled = !this.select.value;
      this.probe.stop();
      this.epoch++;
      this.frames = false;
      this.image.hidden = true;
      this.image.removeAttribute('src');
      this.video.hidden = false;
      this.compat.disabled = !window.RTCPeerConnection;
      this.peer = this.stream = null;
      clearInterval(this.heartbeat);
      clearInterval(this.statsTimer);
      clearInterval(this.watchdog);
      this.frameCount = 0;
      if (this.videoFrame !== undefined) this.video.cancelVideoFrameCallback?.(this.videoFrame);
      peer?.close();
      this.video.srcObject = null;
      if (stream && tellHost) this.send({ cmd: 'live_stop', stream_id: stream });
      this.stopButton.disabled = true;
      this.select.disabled = false;
      this.startButton.disabled = !this.select.value;
      this.status.textContent = message;
      this.metrics.textContent = '';
    }

    canTouch() {
      if (this.frames) return Boolean(this.stream && this.image.naturalWidth);
      return Boolean(this.stream && this.peer?.connectionState === 'connected' &&
                     this.video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA);
    }

    geometry() {
      const surface = this.frames ? this.image : this.video;
      return {stage:this.stage.getBoundingClientRect(), rect:surface.getBoundingClientRect(),
              width:this.frames ? surface.naturalWidth : surface.videoWidth,
              height:this.frames ? surface.naturalHeight : surface.videoHeight};
    }

    point(event, clamp = false) {
      const frame = this.touchGeometry || this.geometry();
      const stage = frame.stage;
      const x = clamp ? Math.max(stage.left, Math.min(stage.right, event.clientX)) : event.clientX;
      const y = clamp ? Math.max(stage.top, Math.min(stage.bottom, event.clientY)) : event.clientY;
      return mapVideoPoint(frame.rect, frame.width, frame.height, x, y, clamp);
    }

    input(action, point = {}, additional = {}, done) {
      if (!this.stream) return false;
      if (action === 'move' || action === 'scroll') this.interactionUntil = performance.now() + 1800;
      return this.send({ cmd: 'live_pointer', stream_id: this.stream, action, ...point, ...additional }, done);
    }

    pointerDown(event) {
      if (event.target.closest("button,[data-button-sheet],.touch-bar") || !this.canTouch() || event.button !== 0 || this.pointers.size >= 2) return;
      const point = this.point(event);
      if (!point) return;
      event.preventDefault();
      if (this.choosing) {
        const rect = this.geometry().rect;
        this.transform(2.5, (event.clientX - rect.left)/rect.width, (event.clientY - rect.top)/rect.height);
        return;
      }
      const raw = { x: event.clientX, y: event.clientY };
      this.stage.setPointerCapture(event.pointerId);
      this.pointers.set(event.pointerId, raw);
      if (this.pointers.size === 1) {
        if (this.motion) this.flushMotion();
        this.touchGeometry = this.geometry();
        this.anchor = { point, raw, at: performance.now() };
        this.scrolling = false;
        this.multi = false;
      } else {
        this.multi = true;
        if (this.dragging) this.input('cancel');
        this.dragging = false;
        this.motion = null;
      }
    }

    pointerMove(event) {
      const previous = this.pointers.get(event.pointerId);
      if (!previous || !this.canTouch()) return;
      const raw = { x: event.clientX, y: event.clientY };
      this.pointers.set(event.pointerId, raw);
      if (this.multi) {
        if (this.pointers.size === 2) {
          this.queueMotion('scroll', this.anchor.point, (previous.x - raw.x) * 1.5, (previous.y - raw.y) * 1.5);
        }
        return;
      }
      let previousPoint = previous;
      if (!this.dragging && !this.scrolling) {
        if (Math.hypot(raw.x - this.anchor.raw.x, raw.y - this.anchor.raw.y) < 7) return;
        this.scrolling = event.pointerType === 'touch' &&
          this.dragSwitch.getAttribute('aria-pressed') !== 'true' &&
          performance.now() - this.anchor.at < 380;
        if (this.scrolling) previousPoint = this.anchor.raw;
      }
      if (this.scrolling) {
        const dx = previousPoint.x - raw.x, dy = previousPoint.y - raw.y;
        this.queueMotion('scroll', this.anchor.point, Math.abs(dx) > Math.abs(dy) ? dx * 3 : 0,
                         Math.abs(dy) >= Math.abs(dx) ? dy * 3 : 0);
        return;
      }
      if (!this.dragging) {
        this.dragging = this.input('down', this.anchor.point, {}, (ack) => {
          if (ack.status !== 'ok') this.cancelPointer();
        });
      }
      if (this.dragging) this.queueMotion('move', this.point(event, true));
    }

    scheduleMotion() {
      if (!this.frame) this.frame = requestAnimationFrame(() => this.flushMotion());
    }

    queueMotion(action, point, dx = 0, dy = 0) {
      if (!point) return;
      const previous = this.motion?.action === action ? this.motion : { dx: 0, dy: 0 };
      this.motion = { action, point, dx: previous.dx + dx, dy: previous.dy + dy };
      this.scheduleMotion();
    }

    flushMotion() {
      this.frame = 0;
      if (!this.motion || this.motionInFlight) return;
      const { action, point, dx, dy } = this.motion;
      const epoch = this.trackEpoch;
      const bounded = action === 'scroll' ? {
        dx: Math.max(-1200, Math.min(dx, 1200)), dy: Math.max(-1200, Math.min(dy, 1200))
      } : {};
      if (this.input(action, point, bounded, () => {
        if (this.trackEpoch !== epoch) return;
        this.motionInFlight = false;
        if (this.motion) this.scheduleMotion();
      })) {
        this.motion = null;
        this.motionInFlight = true;
      }
    }

    pointerUp(event) {
      if (!this.pointers.delete(event.pointerId) || this.pointers.size) return;
      if (this.dragging) {
        const point = this.point(event, true);
        if (point) this.input('up', point); else this.input('cancel');
        this.motion = null;
      } else if (!this.multi && !this.scrolling) {
        const point = this.point(event);
        if (point) {
          if (!this.probe.pending) {
            this.probe.arm(point, performance.now());
            this.input('tap', point);
          }
        }
      }
      this.dragging = this.multi = false;
      this.touchGeometry = null;
    }

    cancelPointer(tellHost = true) {
      const ids = [...this.pointers.keys()];
      this.pointers.clear();
      this.touchGeometry = null;
      for (const id of ids) if (this.stage.hasPointerCapture(id)) this.stage.releasePointerCapture(id);
      if (this.dragging && tellHost) this.input('cancel');
      this.dragging = this.multi = this.motionInFlight = false;
      this.trackEpoch++;
      this.motion = null;
      cancelAnimationFrame(this.frame);
      this.frame = 0;
    }
  }

  root.MomTVLive = { LiveScreenView, mapVideoPoint };
})(globalThis);

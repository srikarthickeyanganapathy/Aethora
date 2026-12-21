/* Connection-scoped input commands and acknowledgement tracking. */
class MomTVConnection {
  constructor(url) {
    this.ws = location.origin === "https://momtv.invalid" ? new PhoneChannel() : new WebSocket(url);
    if (location.origin !== 'https://momtv.invalid') {
      this.ws.onopen = async () => {
        try {
          const res = await fetch('/api/socket-ticket', {method:'POST', cache:'no-store', credentials:'same-origin'});
          const {ticket} = await res.json();
          if (!res.ok || !ticket) return this.ws.close(4001, 'Pair on the TV');
          this.ws.send(JSON.stringify({ticket}));
        } catch (_) { this.close(); }
      };
    }
    this.seq = 0;
    this.pending = new Map();
    this.samples = [];
    this.ws.onmessage = ({ data }) => {
      let message;
      try { message = JSON.parse(data); } catch (_) { return; }
      if (message.type === 'welcome') {
        this.session = message.session_id;
        this.onready?.(message);
      } else if (message.type === 'ack') {
        const entry = this.pending.get(message.id);
        this.pending.delete(message.id);
        if (entry) {
          this.samples.push({ rtt_ms: performance.now() - entry.at, host_ms: message.host_ms });
          if (this.samples.length > 512) this.samples.shift();
          entry.done?.(message);
        }
      }
      this.onmessage?.(message);
    };
    this.ws.onclose = (event) => {
      this.session = null;
      const waiting = [...this.pending.values()];
      this.pending.clear();
      this.onclose?.(event);
      for (const entry of waiting) {
        entry.done?.({ status: 'error', error: { code: 'disconnected', message: 'Aethora disconnected' } });
      }
    };
    this.ws.onerror = () => this.close();
  }

  get ready() { return Boolean(this.session) && this.ws.readyState === WebSocket.OPEN; }

  send(payload, done) {
    if (!this.ready) return false;
    const release = ['release_all', 'live_stop'].includes(payload.cmd) || ['up', 'cancel'].includes(payload.action);
    if (!release && this.pending.size >= 64) return false;
    const seq = this.seq + 1;
    const id = this.session + ':' + seq;
    try {
      this.ws.send(JSON.stringify({ ...payload, id, seq, session_id: this.session }));
    } catch (_) {
      this.close();
      return false;
    }
    this.seq = seq;
    this.pending.set(id, { at: performance.now(), done });
    return true;
  }

  close() { this.ws.close(); }
}

window.MomTVConnection = MomTVConnection;

// Android transfers a private message port only to the bundled remote page.
class PhoneChannel {
  constructor() {
    this.readyState = WebSocket.CONNECTING;
    this.attach = event => {
      if (event.data !== 'momtv' || !event.ports[0]) return;
      window.removeEventListener('message', this.attach);
      this.port = event.ports[0];
      this.readyState = WebSocket.OPEN;
      this.port.onmessage = event => this.onmessage?.(event);
    };
    window.addEventListener('message', this.attach);
  }
  setPreview(expanded) { this.port?.postMessage(expanded ? 'preview:full' : 'preview:exit'); }
  send(data) { this.port.postMessage(data); }
  close() {
    window.removeEventListener('message', this.attach);
    this.readyState = WebSocket.CLOSED;
    this.port?.postMessage('close');
    this.port?.close();
    this.onclose?.({code: 1000});
  }
}

"""One-use pairing grants and process-local device sessions."""

import hmac
import secrets
import ssl
import threading
import time
from http.cookies import CookieError, SimpleCookie

from core.config import AUTH_TOKEN, DESKTOP_CONTROL, HTTP_PORT, HTTP_SCHEME, TLS_CERT, TLS_KEY

# A browser can block an HTTP response from overwriting a Secure cookie
# with the same name, host, and path left behind by an earlier HTTPS run.
COOKIE = "momtv_session" if TLS_CERT else "momtv_lan_session"
PAIR_SECONDS = 90
TICKET_SECONDS = 10
TV_JOB_SECONDS = 35
SESSION_SECONDS = 30 * 24 * 3600
MAX_SESSIONS = 64


def compare_token(candidate, expected=AUTH_TOKEN):
    return isinstance(candidate, str) and candidate.isascii() and hmac.compare_digest(candidate, expected)


def cookie_token(header):
    try:
        cookie = SimpleCookie(header or "").get(COOKIE)
        return cookie.value if cookie else None
    except CookieError:
        return None


def extract_token_from_headers(headers):
    return cookie_token(headers.get("Cookie"))


def allowed_origins(ip):
    return {f"{HTTP_SCHEME}://{host}:{HTTP_PORT}" for host in (("localhost", "127.0.0.1", ip) if TLS_CERT else ("localhost", "127.0.0.1"))}


def local_host(peer, host):
    return peer in ("127.0.0.1", "::1") and host in {
        f"localhost:{HTTP_PORT}", f"127.0.0.1:{HTTP_PORT}"
    }


class Pairing:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = threading.Lock()
        self.grants = {}
        self.devices = {}
        self.pin = None
        self.attempts = 0
        self.tickets = {}
        self.failures = []
        self.window = None
        self.cancelled = {}

    def ticket(self, token, origin):
        with self.lock:
            now = self.clock()
            self.tickets = {k:v for k,v in self.tickets.items() if v[2] > now}
            if len(self.tickets) >= 256:
                return None
            ticket = secrets.token_urlsafe(32)
            self.tickets[ticket] = (token, origin, now + TICKET_SECONDS)
            return ticket

    def consume(self, ticket, token, origin):
        if not isinstance(ticket, str) or len(ticket) != 43:
            return False
        with self.lock:
            grant = self.tickets.pop(ticket, None)
            return bool(grant and grant[2] > self.clock() and grant[:2] == (token, origin))

    def cancel_window(self, window):
        with self.lock:
            # Account for the close POST arriving before an in-flight issuance.
            now = self.clock()
            self.cancelled = {k:v for k,v in self.cancelled.items() if v > now}
            self.cancelled[window] = now + PAIR_SECONDS
            if window == self.window:
                self.pin = None

    def issue_pin(self, *, desktop=False, window=None):
        with self.lock:
            if window and self.cancelled.get(window, 0) > self.clock():
                return None
            self.window = window
            self.pin = f"{secrets.randbelow(10**10):010d}"
            self.pin_expiry = self.clock() + PAIR_SECONDS
            self.pin_desktop = desktop and DESKTOP_CONTROL
            self.attempts = 0
            return self.pin

    def issue(self, *, desktop=False):
        with self.lock:
            now = self.clock()
            self.grants = {code: grant for code, grant in self.grants.items() if grant[0] > now}
            if len(self.grants) >= 8:
                self.grants.pop(next(iter(self.grants)))
            code = secrets.token_urlsafe(24)
            self.grants[code] = (now + PAIR_SECONDS, desktop and DESKTOP_CONTROL)
            return code

    def redeem(self, code):
        if not isinstance(code, str) or len(code) not in (10, 32) or not code.isascii():
            return None
        with self.lock:
            now = self.clock()
            self.failures = [t for t in self.failures if t > now - 60]
            if len(self.failures) >= 16:
                return None
            self.failures.append(now)
            if len(code) == 10:
                if not self.pin or self.attempts >= 8:
                    return None
                self.attempts += 1
                if not hmac.compare_digest(self.pin, code):
                    return None
                expiry, desktop = self.pin_expiry, self.pin_desktop
                self.pin = None
            else:
                expiry, desktop = self.grants.pop(code, (0, False))
            if expiry <= now:
                return None
            self.failures.pop()
            return self._session(now, desktop)

    def resume_phone(self, desktop):
        with self.lock:
            return self._session(self.clock(), desktop and DESKTOP_CONTROL)

    def _session(self, now, desktop):
        self.devices = {key: value for key, value in self.devices.items() if value[1] > now}
        if len(self.devices) >= MAX_SESSIONS:
            return None
        token = secrets.token_urlsafe(32)
        self.devices[token] = (secrets.token_hex(12), now + SESSION_SECONDS, desktop)
        return token

    def identity(self, token, local=False):
        if local and compare_token(token):
            return ("launcher", True)
        with self.lock:
            device = self.devices.get(token)
            if device and device[1] > self.clock():
                return (device[0], device[2])
        return None

    def revoke(self, token):
        with self.lock:
            return self.devices.pop(token, None) is not None


pairing = Pairing()


def session_cookie(token, max_age=SESSION_SECONDS):
    secure = "; Secure" if TLS_CERT else ""
    return f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={max_age}{secure}"


def server_tls_context():
    if bool(TLS_CERT) != bool(TLS_KEY):
        raise ValueError("Configure both MOMTV_TLS_CERT and MOMTV_TLS_KEY")
    if not TLS_CERT:
        return None
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(TLS_CERT, TLS_KEY)
    return context


def web_url(value):
    """Allow browser navigation only to well-formed HTTP(S) URLs."""
    from urllib.parse import urlsplit

    if not isinstance(value, str) or len(value) > 4096 or any(ord(c) <= 32 for c in value) or "\\" in value:
        return False
    try:
        url = urlsplit(value)
        return url.scheme in {"http", "https"} and bool(url.hostname) and url.username is None
    except ValueError:
        return False

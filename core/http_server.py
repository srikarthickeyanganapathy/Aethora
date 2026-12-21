"""
core/http_server.py — Multi-Threaded HTTP Server & REST API Dispatcher
Responsibilities: Serving Remote PWA, TV Leanback Launcher, static assets, and handling REST endpoints.
Security: Dynamic CORS origin validation, session token auth on state-changing endpoints, SSRF defense,
anti-directory-traversal with os.path.commonpath, and strict public asset allowlist.
"""

import os
import sys
import ssl
import time
import json
import urllib.parse
import asyncio
import logging
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from core.config import (
    HTTP_PORT,
    HTTP_SCHEME,
    WS_PORT,
    AUTH_TOKEN,
    MIME_TYPES,
    ALLOWED_STATIC_FILES,
    ALLOWED_STATIC_DIRS,
    WEB_DIR,
)
from core.auth import (TV_JOB_SECONDS, allowed_origins, compare_token, extract_token_from_headers,
                       local_host, pairing, session_cookie, web_url)
from core.config import DESKTOP_CONTROL, MAX_INPUT_BYTES
from core.loop_registry import get_loop
from core.apps_manager import (
    APP_SHORTCUTS,
    load_all_apps,
    save_custom_app,
    delete_custom_app,
    extract_website_metadata, fetch_artwork,
)
from core.kiosk_supervisor import kiosk_supervisor
from core.cdp_bridge import cdp_bridge
from core.net_utils import LOCAL_IP, get_qr_svg_data
from core.ws_controller import handle_websocket_message, navigate_to, notify_apps_updated
from core.input_controller import RemoteInput
from core.input_protocol import InputError

__all__ = [
    "SmartTVHTTPRequestHandler",
    "ReusableThreadingHTTPServer",
    "start_http_server",
]

logger = logging.getLogger(__name__)
START_TIME = time.time()
_RATE_LIMITS = {}


class SmartTVHTTPRequestHandler(BaseHTTPRequestHandler):
    """Custom HTTP Handler serving Remote, TV Launcher, PWA assets & APIs."""

    timeout = 8

    def log_message(self, format, *args):
        # Suppress verbose GET logging to keep terminal clean
        pass

    def _is_origin_allowed(self):
        origin = self.headers.get("Origin")
        allowed = (len(self.headers.get_all("Origin", [])) == 1 and
                   len(self.headers.get_all("Host", [])) == 1 and
                   origin in allowed_origins(LOCAL_IP) and
                   origin == HTTP_SCHEME + "://" + self.headers.get("Host", ""))
        return allowed, origin

    def _is_local(self):
        return local_host(self.client_address[0], self.headers.get("Host"))

    def _verify_token(self):
        hosts = {origin.split("://", 1)[1] for origin in allowed_origins(LOCAL_IP)}
        if self.headers.get("Host") not in hosts:
            return None
        identity = pairing.identity(extract_token_from_headers(self.headers), local=self._is_local())
        if identity and not self._is_local():
            return (identity[0], False)
        return identity

    def _json(self, status, body, cookie=None):
        self.send_response(status)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        payload = json.dumps(body).encode()
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers_with_cors("application/json; charset=utf-8")
        self.wfile.write(payload)

    def end_headers_with_cors(self, content_type: str):
        allowed, origin_str = self._is_origin_allowed()
        self.send_header("Content-Type", content_type)
        if allowed:
            self.send_header("Access-Control-Allow-Origin", origin_str)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Vary", "Origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Auth-Token, Authorization")
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.end_headers()

    def do_OPTIONS(self):
        try:
            self.send_response(200)
            self.end_headers_with_cors("text/plain")
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass

    def serve_file_or_fallback(self, filename: str, content_type: str, fallback_bytes: bytes):
        try:
            root = WEB_DIR
            filepath = os.path.join(root, filename)
            data = fallback_bytes
            if os.path.isfile(filepath):
                try:
                    with open(filepath, "rb") as f:
                        data = f.read()
                    if filename in {"index.html", "tv.html"}:
                        data = data.replace(b"__MOMTV_WS_PORT__", str(WS_PORT).encode())
                except Exception as e:
                    print(f"[-] Error reading {filename}: {e}")

            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers_with_cors(content_type)
            self.wfile.write(data)
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass
        except Exception as e:
            print(f"[-] Error serving {filename}: {e}")

    def do_GET(self):
        try:
            self._handle_get()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass
        except Exception as e:
            print(f"[-] HTTP GET exception: {e}")

    def do_POST(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path.rstrip("/")
            if not path:
                path = "/"

            # Verify Origin
            allowed_origin, _ = self._is_origin_allowed()
            if not allowed_origin:
                self.send_response(403)
                self.end_headers_with_cors("application/json; charset=utf-8")
                self.wfile.write(b'{"status": "error", "message": "Cross-origin request rejected"}')
                return

            try:
                content_len = int(self.headers.get("Content-Length", 0))
            except ValueError:
                content_len = -1
            if not 0 <= content_len <= MAX_INPUT_BYTES:
                return self._json(413, {"status": "error", "message": "Invalid body size"})
            try:
                content_type = self.headers.get_content_type()
                raw = self.rfile.read(content_len)
                if content_type == "application/x-www-form-urlencoded" and path == "/api/search":
                    form = urllib.parse.parse_qs(raw.decode("utf-8"), max_num_fields=12)
                    body_json = {key: values[0] for key, values in form.items()}
                else:
                    body_json = json.loads(raw or b"{}")
                if not isinstance(body_json, dict):
                    raise ValueError
            except (ValueError, RecursionError):
                return self._json(400, {"status": "error", "message": "Invalid request body"})

            if path == "/api/pair":
                token = pairing.redeem(body_json.get("code"))
                if token:
                    return self._json(200, {"status": "ok"}, session_cookie(token))
                return self._json(401, {"status": "error", "message": "Pairing code expired or invalid"})

            identity = self._verify_token()
            if not identity:
                return self._json(401, {"status": "error", "message": "Pair this device on the TV"})
            if path == "/api/socket-ticket":
                ticket = pairing.ticket(extract_token_from_headers(self.headers), self.headers.get("Origin"))
                return self._json(200 if ticket else 429, {"ticket": ticket})
            if path in ("/api/pair/start", "/api/pair/close"):
                window = body_json.get("window")
                if identity[0] != "launcher" or not isinstance(window, str) or len(window) != 32:
                    return self._json(403, {"message": "Use Pair Phone on the TV"})
                if path.endswith("/close"):
                    pairing.cancel_window(window)
                    return self._json(200, {"closed": True})
                from core import phone
                import base64
                pin = pairing.issue_pin(desktop=body_json.get("desktop") is True, window=window)
                if not pin:
                    return self._json(409, {"message": "Pairing closed"})
                image = None
                if HTTP_SCHEME == "https":
                    url = f"https://{LOCAL_IP}:{HTTP_PORT}/remote#pair={pin}"
                    image = base64.b64encode(get_qr_svg_data(url=url)).decode()
                return self._json(200, {"pin":pin, "host_id":phone.FINGERPRINT[:16], "image":image})
            if path in ("/api/apps","/api/apps/add") and identity[0] != "launcher" and not identity[1]:
                return self._json(403, {"message": "Manage websites on the TV"})
            if path == "/api/unpair":
                pairing.revoke(extract_token_from_headers(self.headers))
                return self._json(200, {"status": "ok"}, session_cookie("", 0))
            if path in ("/api/kiosk/close", "/api/kiosk_close", "/api/exit") and identity[0] != "launcher":
                return self._json(403, {"status": "error", "message": "Desktop control disabled"})

            client_ip = self.client_address[0]
            now = time.time()
            if path in ("/api/launch", "/api/open", "/api/search", "/api/kiosk/close", "/api/kiosk_close", "/api/exit"):
                if client_ip not in _RATE_LIMITS:
                    _RATE_LIMITS[client_ip] = []
                _RATE_LIMITS[client_ip] = [t for t in _RATE_LIMITS[client_ip] if now - t < 60]
                if len(_RATE_LIMITS[client_ip]) >= 10:
                    self.send_response(429)
                    self.end_headers_with_cors("application/json; charset=utf-8")
                    self.wfile.write(b'{"status": "error", "message": "Too many requests"}')
                    return
                _RATE_LIMITS[client_ip].append(now)

            handlers = {
                "/api/apps": self._post_apps,
                "/api/apps/add": self._post_apps,
                "/api/app/preview": self._post_preview,
                "/api/preview": self._post_preview,
                "/api/launch": self._post_launch,
                "/api/open": self._post_launch,
                "/api/kiosk/close": self._post_kiosk_close,
                "/api/kiosk_close": self._post_kiosk_close,
                "/api/exit": self._post_kiosk_close,
                "/api/search": self._post_search,
            }
            handler = handlers.get(path)
            if handler:
                handler(body_json, parsed)
                return

            # Unknown API endpoint
            self.send_response(404)
            self.end_headers_with_cors("application/json; charset=utf-8")
            self.wfile.write(b'{"status": "error", "message": "Endpoint not found"}')
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass
        except Exception as e:
            print(f"[-] HTTP POST exception: {e}")

    def _post_apps(self, body_json, parsed):
        res = save_custom_app(body_json)
        if res.get("status") == "ok":
            notify_apps_updated()
        status_code = 200 if res.get("status") == "ok" else 400
        body = json.dumps(res, indent=2).encode("utf-8")
        self.send_response(status_code)
        self.end_headers_with_cors("application/json; charset=utf-8")
        self.wfile.write(body)

    def _post_preview(self, body_json, parsed):
        target_url = body_json.get("url") or body_json.get("target", "")
        res = extract_website_metadata(target_url)
        status_code = 200 if res.get("status") == "ok" else 400
        body = json.dumps(res, indent=2).encode("utf-8")
        self.send_response(status_code)
        self.end_headers_with_cors("application/json; charset=utf-8")
        self.wfile.write(body)

    def _post_launch(self, body_json, parsed):
        target = body_json.get("url") or body_json.get("app") or body_json.get("target", "")
        if not isinstance(target, str):
            return self._json(400, {"status": "error", "message": "Invalid launch URL"})
        resolved = APP_SHORTCUTS.get(target.lower(), target)
        if not web_url(resolved):
            return self._json(400, {"status": "error", "message": "Only HTTP(S) websites can be launched"})

        return self._run_command(navigate_to(resolved))

    def _run_command(self, command):
        loop = get_loop()
        if not loop or not loop.is_running():
            command.close()
            return self._json(503, {"status": "error", "message": "Input service unavailable"})
        future = asyncio.run_coroutine_threadsafe(command, loop)
        try:
            return self._json(200, {"status": "ok", **future.result(timeout=TV_JOB_SECONDS)})
        except InputError as error:
            return self._json(400, {"status": "error", "message": str(error)})
        except TimeoutError:
            future.cancel()
            return self._json(504, {"status": "error", "message": "Host did not finish in time"})

    def _post_kiosk_close(self, body_json, parsed):
        kiosk_supervisor.stop()
        return self._json(200, {"status": "ok", "cmd": "kiosk_close"})

    def _post_search(self, body_json, parsed):
        q_params = urllib.parse.parse_qs(parsed.query)
        query = body_json.get("query") or body_json.get("q") or body_json.get("text") or body_json.get("title") or body_json.get("url") or q_params.get("q", [""])[0] or q_params.get("query", [""])[0]
        destination = body_json.get("destination") or q_params.get("destination", ["youtube"])[0]
        return self._run_command(handle_websocket_message(
            {"cmd": "search", "query": query, "destination": destination}, RemoteInput(False)
        ))

    def do_DELETE(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path.rstrip("/")

            allowed_origin, _ = self._is_origin_allowed()
            if not allowed_origin:
                self.send_response(403)
                self.end_headers_with_cors("application/json; charset=utf-8")
                self.wfile.write(b'{"status": "error", "message": "Cross-origin request rejected"}')
                return

            identity = self._verify_token()
            if not identity:
                self.send_response(401)
                self.end_headers_with_cors("application/json; charset=utf-8")
                self.wfile.write(b'{"status": "error", "message": "Unauthorized: valid AUTH_TOKEN required"}')
                return

            if identity[0] != "launcher" and not identity[1]:
                return self._json(403, {"message": "Manage websites on the TV"})
            app_id = ""
            if path.startswith("/api/apps/"):
                app_id = urllib.parse.unquote(path.split("/api/apps/", 1)[1])
            elif path == "/api/apps":
                q_params = urllib.parse.parse_qs(parsed.query)
                app_id = q_params.get("id", [""])[0] or q_params.get("app", [""])[0]

            if app_id:
                deleted = delete_custom_app(app_id)
                if deleted:
                    notify_apps_updated()
                res = {"status": "ok" if deleted else "not_found", "deleted": deleted, "id": app_id}
                self.send_response(200 if deleted else 404)
            else:
                res = {"status": "error", "message": "Missing app id"}
                self.send_response(400)

            self.end_headers_with_cors("application/json; charset=utf-8")
            self.wfile.write(json.dumps(res, indent=2).encode("utf-8"))
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass
        except Exception as e:
            print(f"[-] HTTP DELETE exception: {e}")

    def _handle_get(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/")
        if not path:
            path = "/"
            
        if path == "/api/health":
            return self._json(200, {"status": "ok", "uptime": time.time() - START_TIME})

        # Block GET requests on state-changing endpoints (Fix for Bug 3 drive-by attacks)
        if path in ("/api/kiosk/close", "/api/kiosk_close", "/api/exit", "/api/search", "/api/launch", "/api/open"):
            self.send_response(405)
            self.send_header("Allow", "POST")
            self.end_headers_with_cors("application/json; charset=utf-8")
            self.wfile.write(b'{"status": "error", "message": "Method Not Allowed. State-changing endpoints require POST + token."}')
            return

        # 1. Remote Controller (index.html)
        if path in ("/", "/remote", "/index.html"):
            self.serve_file_or_fallback(
                "index.html",
                "text/html; charset=utf-8",
                b"<!DOCTYPE html><html><head><title>Aethora Remote</title></head>"
                b"<body style='background:#111;color:#fff;'><h1>Aethora Remote</h1></body></html>",
            )
            return

        # 2. TV Leanback Launcher (tv.html)
        if path in ("/tv", "/tv.html"):
            q_params = urllib.parse.parse_qs(parsed.query)
            token_param = q_params.get("token", [""])[0]
            if not self._is_local():
                return self._json(403, {"status": "error", "message": "Local launcher only"})
            if compare_token(token_param):
                self.send_response(303)
                self.send_header("Location", "/tv")
                self.send_header("Set-Cookie", session_cookie(AUTH_TOKEN))
                self.end_headers_with_cors("text/plain")
                return
            fallback_tv = (
                b"<!DOCTYPE html><html><head><meta charset='UTF-8'>"
                b"<title>Aethora Launcher</title></head>"
                b"<body style='background:#0b0c10;color:#fff;font-family:sans-serif;"
                b"display:flex;align-items:center;justify-content:center;height:100vh;margin:0;'>"
                b"<div style='text-align:center'><h1>Aethora 3.0 Launcher Ready</h1>"
                b"<p style='color:#888'>Waiting for TV interface assets...</p></div></body></html>"
            )
            self.serve_file_or_fallback("tv.html", "text/html; charset=utf-8", fallback_tv)
            return

        # 3. PWA Manifest
        if path == "/manifest.json":
            fallback_manifest = json.dumps(
                {
                    "name": "Aethora Remote",
                    "short_name": "Aethora",
                    "start_url": "/remote",
                    "display": "standalone",
                    "background_color": "#0b0c10",
                    "theme_color": "#0b0c10",
                    "orientation": "portrait",
                },
                indent=2,
            ).encode("utf-8")
            self.serve_file_or_fallback(
                "manifest.json", "application/manifest+json; charset=utf-8", fallback_manifest
            )
            return

        # 4. Service Worker
        if path == "/sw.js":
            fallback_sw = (
                b"self.addEventListener('install', (e) => self.skipWaiting());\n"
                b"self.addEventListener('activate', (e) => self.clients.claim());\n"
            )
            filepath = os.path.join(WEB_DIR, "sw.js")
            if os.path.isfile(filepath):
                with open(filepath, "rb") as f:
                    fallback_sw = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Service-Worker-Allowed", "/")
            self.end_headers_with_cors("application/javascript; charset=utf-8")
            self.wfile.write(fallback_sw)
            return

        if path in {"/api/info", "/api/status", "/info", "/api/apps", "/api/qr", "/api/qr.svg"}:
            identity = self._verify_token()
            if not identity or (path.startswith("/api/qr") and identity[0] != "launcher"):
                return self._json(401, {"status": "error", "message": "Authorization required"})

        # 5. System Info API
        if path in ("/api/info", "/api/status", "/info"):
            payload = {
                "status": "online",
                "ip": LOCAL_IP,
                "http_port": HTTP_PORT,
                "desktop_pairing": identity[0] == "launcher" and DESKTOP_CONTROL,
                "ws_port": WS_PORT,
                "cdp_connected": cdp_bridge.is_connected,
                "kiosk_active": kiosk_supervisor.is_running,
                "browser": kiosk_supervisor.browser_name,
                "remote_url": f"{HTTP_SCHEME}://{LOCAL_IP}:{HTTP_PORT}/remote",
                "tv_url": f"{HTTP_SCHEME}://localhost:{HTTP_PORT}/tv",
                "version": "3.0.0",
            }
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(200)
            self.end_headers_with_cors("application/json; charset=utf-8")
            self.wfile.write(body)
            return

        if path in ("/api/qr", "/api/qr.svg"):
            return self._json(405, {"message": "Open Pair Phone on the TV"})

        if path == "/api/apps":
            apps = load_all_apps()
            body = json.dumps({"status": "ok", "apps": apps}, indent=2).encode("utf-8")
            self.send_response(200)
            self.end_headers_with_cors("application/json; charset=utf-8")
            self.wfile.write(body)
            return

        if path == "/api/artwork":
            if not self._verify_token():
                return self._json(401, {"message": "Pair first"})
            try:
                source = urllib.parse.parse_qs(parsed.query, max_num_fields=2)["url"][0]
                mime, data = fetch_artwork(source)
            except (KeyError, ValueError, OSError, UnicodeError):
                return self._json(400, {"message": "Artwork unavailable"})
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.end_headers_with_cors(mime)
            self.wfile.write(data)
            return

        # 5d. App Preview API (Auto-extract metadata for custom website URL)
        if path in ("/api/app/preview", "/api/preview"):
            if not self._verify_token():
                self.send_response(401)
                self.end_headers_with_cors("application/json; charset=utf-8")
                self.wfile.write(b'{"status": "error", "message": "Unauthorized: valid AUTH_TOKEN required"}')
                return
            q_params = urllib.parse.parse_qs(parsed.query)
            target_url = q_params.get("url", [""])[0]
            meta = extract_website_metadata(target_url)
            status_code = 200 if meta.get("status") == "ok" else 400
            body = json.dumps(meta, indent=2).encode("utf-8")
            self.send_response(status_code)
            self.end_headers_with_cors("application/json; charset=utf-8")
            self.wfile.write(body)
            return

        # 6. Static Asset Handling (Strict Allowlist Enforcement & Safe Path Resolution)
        # Decode percent-encoded characters (e.g. %20 -> space), reject null bytes
        decoded_path = urllib.parse.unquote(parsed.path)
        if "\x00" in decoded_path:
            self.send_response(400)
            self.end_headers_with_cors("text/plain")
            self.wfile.write(b"Bad Request")
            return

        clean_rel = decoded_path.lstrip("/\\").replace("\\", "/")
        path_segments = [seg for seg in clean_rel.split("/") if seg]

        # Defense 1: Reject empty or hidden paths (.brave_tv_profile, .venv, .git, etc.)
        if not path_segments or any(seg.startswith(".") for seg in path_segments):
            self.send_response(403)
            self.end_headers_with_cors("text/plain")
            self.wfile.write(b"Forbidden")
            return

        # Defense 2: Validate against allowlists
        is_allowed = False
        if len(path_segments) == 1 and path_segments[0].lower() in {f.lower() for f in ALLOWED_STATIC_FILES}:
            is_allowed = True
        elif len(path_segments) > 1 and path_segments[0].lower() in ALLOWED_STATIC_DIRS:
            is_allowed = True

        if not is_allowed:
            self.send_response(404)
            self.end_headers_with_cors("text/plain")
            self.wfile.write(b"404 Not Found")
            return

        # Defense 3: Canonical path resolution & containment check via os.path.commonpath
        base_dir = os.path.normpath(os.path.realpath(WEB_DIR))
        norm_path = os.path.normpath(os.path.realpath(os.path.join(base_dir, clean_rel)))

        try:
            is_safe = os.path.commonpath([norm_path, base_dir]).lower() == base_dir.lower()
        except ValueError:
            is_safe = False

        if not is_safe:
            self.send_response(403)
            self.end_headers_with_cors("text/plain")
            self.wfile.write(b"Forbidden")
            return

        # Defense 4: Enforce known safe MIME types only (never serve unknown extensions or code files)
        ext = os.path.splitext(norm_path)[1].lower()
        if ext not in MIME_TYPES:
            self.send_response(404)
            self.end_headers_with_cors("text/plain")
            self.wfile.write(b"404 Not Found")
            return

        if os.path.isfile(norm_path):
            mime = MIME_TYPES[ext]
            try:
                with open(norm_path, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Length", str(len(content)))
                self.end_headers_with_cors(mime)
                self.wfile.write(content)
                return
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
                return
            except Exception as e:
                try:
                    self.send_response(500)
                    self.end_headers_with_cors("text/plain")
                    self.wfile.write(str(e).encode("utf-8"))
                except Exception:
                    pass
                return

        # Not Found
        self.send_response(404)
        self.end_headers_with_cors("text/plain")
        self.wfile.write(b"404 Not Found")


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    # Chromium opens several parallel connections for the launcher and remote.
    request_queue_size = 64
    allow_reuse_address = True
    daemon_threads = True

    def handle_error(self, request, client_address):
        # Gracefully ignore socket disconnects when browsers abort requests
        exc_type, _, _ = sys.exc_info()
        if exc_type in (ConnectionResetError, ConnectionAbortedError, BrokenPipeError) or isinstance(sys.exc_info()[1], ssl.SSLError):
            return
        super().handle_error(request, client_address)


def start_http_server(tls=None):
    """Run multi-threaded HTTP server on port 8765 with auto-recovery."""
    while True:
        try:
            server = ReusableThreadingHTTPServer(("0.0.0.0" if tls else "127.0.0.1", HTTP_PORT), SmartTVHTTPRequestHandler)
            with server:
                if tls:
                    server.socket = tls.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
                server.serve_forever()
        except Exception as e:
            print(f"[-] HTTP server error: {e}. Recovering in 2s...")
            time.sleep(2)

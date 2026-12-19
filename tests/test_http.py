import asyncio
import http.client
import json
import threading

from core import auth, http_server, loop_registry
from core.config import AUTH_TOKEN


def test_private_http_and_pairing_cookie(monkeypatch):
    handler = http_server.SmartTVHTTPRequestHandler
    with http_server.ReusableThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        port = server.server_port
        monkeypatch.setattr(auth, "HTTP_PORT", port)
        origin = f"http://127.0.0.1:{port}"

        def request(method, path, data=None, **headers):
            client = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
            try:
                raw = json.dumps(data).encode() if data is not None else None
                client.request(method, path, raw, {
                    "Content-Type": "application/json", **headers,
                })
                response = client.getresponse()
                return response.status, response.getheader("Set-Cookie"), response.read()
            finally:
                client.close()

        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            for path in ("/api/info", "/api/apps", "/api/qr.svg"):
                assert request("GET", path)[0] == 401
            assert request("HEAD", "/apps.json")[0] == 501
            for private in ("/apps.json", "/core/auth.py", "/windows_host.py", "/web/index.html"):
                assert request("GET", private)[0] == 404
            for asset in ("/remote", "/live-screen.js", "/remote-input.js", "/aethvyr-remote.js"):
                assert request("GET", asset)[0] == 200
            assert AUTH_TOKEN.encode() not in request("GET", "/manifest.json")[2]
            assert request("GET", "/api/info", Host="other.example")[0] == 401

            code = auth.pairing.issue()
            assert request("POST", "/api/pair", {"code": code}, Origin="http://other.example")[0] == 403
            status, cookie, _ = request("POST", "/api/pair", {"code": code}, Origin=origin)
            assert status == 200 and "HttpOnly" in cookie and "SameSite=Strict" in cookie
            assert request("POST", "/api/pair", {"code": code}, Origin=origin)[0] == 401
            device = cookie.split(";", 1)[0]
            status, _, body = request("GET", "/api/info", Cookie=device)
            assert status == 200 and AUTH_TOKEN.encode() not in body
            assert request("GET", "/api/qr.svg", Cookie=device)[0] == 401
            assert request("POST", "/api/launch", {"url": "file:///C:/Windows"}, Origin=origin, Cookie=device)[0] == 400
            async def launch(url):
                return {"url": url}

            async def launch_from_worker():
                loop_registry.set_loop(asyncio.get_running_loop())
                try:
                    return await asyncio.to_thread(request, "POST", "/api/launch",
                                                   {"app": "netflix"}, Origin=origin, Cookie=device)
                finally:
                    loop_registry.set_loop(None)

            monkeypatch.setattr(http_server, "navigate_to", launch)
            status, _, body = asyncio.run(launch_from_worker())
            assert status == 200 and json.loads(body)["url"] == "https://www.netflix.com/"
            status, _, body = request("POST", "/api/socket-ticket", Origin=origin, Cookie=device)
            assert status == 200 and auth.pairing.consume(json.loads(body)["ticket"], device.split("=", 1)[1], origin)
            assert request("POST", "/api/apps", {}, Origin=origin, Cookie=device)[0] == 403
            assert request("DELETE", "/api/apps/old", Origin=origin, Cookie=device)[0] == 403
            assert request("POST", "/api/unpair", Origin=origin, Cookie=device)[0] == 200
            assert request("GET", "/api/info", Cookie=device)[0] == 401
        finally:
            server.shutdown()
            worker.join()


def test_tv_pin_permissions_expiry_and_retry_limit(monkeypatch):
    monkeypatch.setattr(auth, "DESKTOP_CONTROL", True)
    now = [10]
    grants = auth.Pairing(clock=lambda: now[0])
    pin = grants.issue_pin(desktop=True)
    assert len(pin) == 10 and pin.isdigit()
    assert grants.identity(grants.redeem(pin))[1] is True
    assert grants.redeem(pin) is None
    expired = grants.issue_pin()
    now[0] += auth.PAIR_SECONDS
    assert grants.redeem(expired) is None
    pin = grants.issue_pin()
    for _ in range(8):
        assert grants.redeem("x" * 10) is None
    assert grants.redeem(pin) is None
    assert grants.identity(grants.redeem(grants.issue_pin()))[1] is False

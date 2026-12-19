"""Local policy regression tests. No requests to outside systems."""
import asyncio
from unittest.mock import AsyncMock
from types import SimpleNamespace

import pytest
from websockets.datastructures import Headers

from core import apps_manager, auth, ws_controller as ws, network_policy
from core.input_protocol import InputError
from core.input_controller import RemoteInput


def test_tickets_expire_are_bound_and_cannot_be_reused():
    now = [0]
    p = auth.Pairing(clock=lambda: now[0])
    token = p.redeem(p.issue())
    origin = "http://localhost:8765"
    ticket = p.ticket(token, origin)
    assert p.consume(ticket, token, origin)
    assert not p.consume(ticket, token, origin)
    assert not p.consume(p.ticket(token, origin), "other", origin)
    assert not p.consume(p.ticket(token, origin), token, "http://other.invalid")
    ticket = p.ticket(token, origin)
    now[0] += auth.TICKET_SECONDS
    assert not p.consume(ticket, token, origin)


def test_close_invalidates_code_and_late_issuance():
    p = auth.Pairing()
    pin = p.issue_pin(desktop=True, window="first")
    p.cancel_window("first")
    assert not p.redeem(pin)
    assert not p.issue_pin(window="first")
    second = p.issue_pin(window="second")
    p.cancel_window("first")
    assert p.redeem(second)


def test_pairing_rate_limit_survives_code_refresh():
    now = [0]
    p = auth.Pairing(clock=lambda: now[0])
    for _ in range(16):
        assert not p.redeem("x" * 32)
    pin = p.issue_pin()
    assert not p.redeem(pin)
    now[0] += 61
    assert p.redeem(pin)


@pytest.mark.parametrize("origin", ["null", "https://other.invalid", None, "local"])
def test_cookie_alone_cannot_start_socket(origin):
    token = auth.pairing.redeem(auth.pairing.issue())
    headers = Headers({"Host":f"127.0.0.1:{ws.WS_PORT}", "Cookie":f"{auth.COOKIE}={token}"})
    if origin:
        headers["Origin"] = f"http://127.0.0.1:{ws.HTTP_PORT}" if origin == "local" else origin
    channel = SimpleNamespace(request=SimpleNamespace(headers=headers), remote_address=("127.0.0.1", 1),
                              recv=AsyncMock(return_value="{}"), close=AsyncMock())
    asyncio.run(ws.websocket_handler(channel))
    channel.close.assert_awaited_once()
    assert channel.close.await_args.args[0] == 4001
    if origin != "local":
        channel.recv.assert_not_awaited()
    auth.pairing.revoke(token)


@pytest.mark.parametrize("url", [
    "file:///tmp", "ftp://example.invalid", "http://localhost@127.0.0.1/",
    "http://127.0.0.1/", "http://[::1]/", "http://[::ffff:127.0.0.1]/",
    "http://169.254.1.1/", "http://10.0.0.1/", "https://192.168.1.1/", "http://[fe80::1]/",
    "http://example.invalid:bad/", "https://example.invalid:0/",
])
def test_private_metadata_redirect_and_artwork_rejected(url):
    assert apps_manager.extract_website_metadata(url)["status"] == "error"
    assert not apps_manager.safe_asset("https://example.invalid", url)
    with pytest.raises(OSError):
        apps_manager.SafeRedirectHandler().redirect_request(None,None,302,"",{},url)


def test_mixed_dns_answers_denied(monkeypatch):
    monkeypatch.setattr(apps_manager.socket, "getaddrinfo",
                        lambda *a: [(0,0,0,"",(ip,443)) for ip in ("1.1.1.1","192.168.0.1")])
    assert not apps_manager.resolve_and_validate_host("example.invalid",443)[0]


@pytest.mark.parametrize("action", ["library","clear","download","resume"])
def test_guest_player_permissions(action):
    with pytest.raises(InputError, match="Windows approval"):
        asyncio.run(ws.handle_websocket_message(dict(cmd="aethvyr_popup",action=action), RemoteInput(False)))


def test_guest_history_redaction(monkeypatch):
    monkeypatch.setattr(ws.aethvyr, "dispatch", AsyncMock(return_value={"result":{"history":[{"title":"private"}]}}))
    reply = asyncio.run(ws.handle_websocket_message(dict(cmd="aethvyr_popup",action="list"),RemoteInput(False)))
    assert reply["result"]["history"] == []


@pytest.mark.parametrize("profile,expected", [("private", True), ("unknown", False), ("public", False)])
def test_network_permissions(monkeypatch, profile, expected):
    monkeypatch.setattr(auth, "DESKTOP_CONTROL", True)
    monkeypatch.setattr(network_policy, "profile", AsyncMock(return_value=profile))
    monkeypatch.setattr(ws, "allow_device", lambda identity, local: identity[1])
    token = auth.pairing.resume_phone(True)
    class Client:
        remote_address = ("192.168.1.2", 8767)
        send = AsyncMock()
        async def __aiter__(self):
            if False:
                yield
    channel = Client()
    asyncio.run(ws.serve_remote(channel, token, False, secure=True))
    import json
    welcome = json.loads(channel.send.await_args_list[0].args[0])
    assert welcome["desktop_allowed"] is expected and welcome["live_allowed"] is expected
    auth.pairing.revoke(token)

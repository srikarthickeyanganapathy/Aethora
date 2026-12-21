import asyncio
import hashlib
import json
import os
import base64
import secrets
import ssl

from core import auth, phone


def test_discovery_private_only(monkeypatch):
    replies = []
    class UDP:
        def sendto(self, data, target):
            replies.append((data, target))
    monkeypatch.setattr(phone, "FINGERPRINT", "b"*64)
    discovery = phone.Discovery()
    discovery.connection_made(UDP())
    query = b"MOMTV1 " + b"a"*32
    local = ("192.168.1.9", 45678)
    discovery.datagram_received(query, ("8.8.8.8", 45678))
    discovery.datagram_received(b"invalid", local)
    discovery.datagram_received(query, local)
    assert replies == [(query + b" " + b"b"*64, local)]


def test_phone_tls_restart_revoke_and_permissions(tmp_path, monkeypatch):
    monkeypatch.setattr(phone, "private", lambda ip: ip == "127.0.0.1")
    monkeypatch.setattr(auth, "DESKTOP_CONTROL", True)
    secret = secrets.token_hex(32)
    _, expected = phone.certificate(tmp_path)

    async def request(data, preview=False):
        ctx, identity = phone.certificate(tmp_path)
        assert identity == expected
        phones = phone.Phones(tmp_path)
        async with await asyncio.start_server(lambda r,w: phone.accept(r,w,phones),
                                              "127.0.0.1", 0, ssl=ctx) as server:
            client = ssl.create_default_context(cafile=str(tmp_path/"host.pem"))
            reader, writer = await asyncio.open_connection(
                "127.0.0.1", server.sockets[0].getsockname()[1], ssl=client, server_hostname="Aethora", limit=2**20)
            cert = writer.get_extra_info("ssl_object").getpeercert(binary_form=True)
            assert hashlib.sha256(cert).hexdigest() == expected
            writer.write(json.dumps(data).encode()+b"\n")
            reply = json.loads(await asyncio.wait_for(reader.readline(), 3))
            if reply["type"] == "welcome":
                sid = reply["session_id"]
                seq = 0

                async def command(cmd, **args):
                    nonlocal seq
                    seq += 1
                    payload = dict(cmd=cmd, session_id=sid, seq=seq, id=f"{sid}:{seq}", **args)
                    writer.write(json.dumps(payload).encode()+b"\n")
                    while True:
                        packet = json.loads(await asyncio.wait_for(reader.readline(), 12))
                        if packet["type"] == "ack":
                            assert packet["id"] == payload["id"]
                            return packet

                assert len((await command("get_apps"))["apps"]) >= 6
                result = await command("mode", mode="desktop")
                if reply["desktop_allowed"]:
                    assert result["mode"] == "desktop"
                else:
                    assert result["error"]["code"] == "permission_denied"
                    assert (await command("live_displays"))["error"]["code"] == "permission_denied"
                if preview:
                    assert reply["live_allowed"] and reply["frame_preview"]
                    displays = (await command("live_displays"))["displays"]
                    stream = await command("live_frames", device=displays[0]["device"])
                    stream_id = stream["stream_id"]
                    for _ in range(3):
                        jpeg = (await command("live_frame", stream_id=stream_id))["jpeg"]
                        assert base64.b64decode(jpeg).startswith(bytes.fromhex("ffd8"))
                    assert (await command("live_stop", stream_id=stream_id))["status"] == "ok"
                    assert (await command("mode", mode="desktop"))["mode"] == "desktop"
            writer.close()
            await writer.wait_closed()
            return reply

    async def run():
        assert (await request(dict(secret=secret)))["type"] == "denied"
        limited = await request(dict(secret=secret, pin=auth.pairing.issue_pin()))
        assert not limited["desktop_allowed"] and not limited["live_allowed"]
        phone.Phones(tmp_path).review_access(lambda prompt: "n")
        assert not (await request(dict(secret=secret)))["desktop_allowed"]
        phone.Phones(tmp_path).review_access(lambda prompt: "yes")
        monkeypatch.setattr(phone.config, "LIVE_SCREEN", True)
        result = await request(dict(secret=secret), preview=os.getenv("MOMTV_TEST_PREVIEW") == "1")
        assert result["desktop_allowed"] and result["phone_id"] == limited["phone_id"]
        pin = auth.pairing.issue_pin(desktop=True)
        assert (await request(dict(secret=secret,pin=pin)))["desktop_allowed"]
        assert secret not in (tmp_path/"phones.json").read_text()
        assert (await request(dict(secret=secrets.token_hex(32),pin=pin)))["type"] == "denied"
        assert (await request(dict(secret=secret)))["desktop_allowed"]
        monkeypatch.setattr(auth, "DESKTOP_CONTROL", False)
        assert not (await request(dict(secret=secret)))["desktop_allowed"]
        (tmp_path/"phones.json").unlink()
        assert (await request(dict(secret=secret)))["type"] == "denied"

    asyncio.run(run())

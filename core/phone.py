"""Android-only discovery and pinned TLS transport. Never advertise credentials."""
import asyncio
import datetime as dt
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import ssl
import time

from core import auth, config

PORT = 8767
ROOT = Path(os.getenv("LOCALAPPDATA", Path.home())) / "MOM-TV"
FINGERPRINT = ""
NETWORKS = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


def private(address):
    return any(ipaddress.ip_address(address) in net for net in NETWORKS)


def certificate(root):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    root.mkdir(parents=True, exist_ok=True)
    file = root / "host.pem"
    if not file.exists():
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Aethora")])
        now = dt.datetime.now(dt.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - dt.timedelta(days=1))
                .not_valid_after(now + dt.timedelta(days=3650)).sign(key, hashes.SHA256()))
        with file.open("xb") as out:
            out.write(cert.public_bytes(serialization.Encoding.PEM))
            out.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                        serialization.NoEncryption()))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(file)
    cert = x509.load_pem_x509_certificate(file.read_bytes())
    return ctx, cert.fingerprint(hashes.SHA256()).hex()


class Discovery(asyncio.DatagramProtocol):
    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        if private(addr[0]) and re.fullmatch(rb"MOMTV1 [0-9a-f]{32}", data):
            self.transport.sendto(data + b" " + FINGERPRINT.encode(), addr)


class Phones:
    def __init__(self, root):
        self.file = root / "phones.json"
        self.devices = json.loads(self.file.read_text()) if self.file.exists() else {}

    def _save(self, devices):
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(devices))
        tmp.replace(self.file)
        self.devices = devices

    def review_access(self, ask=input):
        """Only the local Windows operator can extend a remembered pairing."""
        if not auth.DESKTOP_CONTROL:
            return
        for digest, record in self.devices.copy().items():
            if record["expires"] <= time.time() or record["desktop"]:
                continue
            name = digest[:12].upper()
            answer = ask(f"TV-only phone {name}: remember Windows control and screen access? [y/N] ")
            if answer.strip().lower() in ("y", "yes"):
                self._save({**self.devices, digest: {**record, "desktop": True}})

    def login(self, request):
        if not isinstance(request, dict):
            return None
        secret = request.get("secret")
        if not isinstance(secret, str) or not re.fullmatch("[0-9a-f]{64}", secret):
            return None
        digest = hashlib.sha256(secret.encode()).hexdigest()
        now = time.time()
        if "pin" in request:
            pin = request["pin"]
            if not isinstance(pin, str) or len(pin) != 10:
                return None
            token = auth.pairing.redeem(pin)
            if not token:
                return None
            devices = {k: v for k, v in self.devices.items() if v["expires"] > now}
            if digest not in devices and len(devices) >= 32:
                auth.pairing.revoke(token)
                return None
            devices[digest] = dict(desktop=auth.pairing.identity(token)[1], expires=now + 180 * 86400)
            try:
                self._save(devices)
            except OSError:
                auth.pairing.revoke(token)
                raise
            return token
        record = self.devices.get(digest)
        if record and record["expires"] > now:
            return auth.pairing.resume_phone(record["desktop"])


class Channel:
    """Carry the same ordered command envelopes as the browser over newline-delimited TLS."""
    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer
        self.remote_address = writer.get_extra_info("peername")

    async def send(self, message):
        self.writer.write(message.encode() + b"\n")
        await asyncio.wait_for(self.writer.drain(), 5)

    async def close(self, *_):
        self.writer.close()

    async def __aiter__(self):
        while line := await asyncio.wait_for(self.reader.readline(), 60):
            yield line


async def accept(reader, writer, phones):
    from core.ws_controller import serve_remote
    channel = Channel(reader, writer)
    token = None
    try:
        if not private(channel.remote_address[0]):
            return
        hello = await asyncio.wait_for(reader.readline(), 8)
        request = json.loads(hello)
        token = phones.login(request)
        if not token:
            await channel.send('{"type":"denied"}')
            return
        channel.phone_id = hashlib.sha256(request["secret"].encode()).hexdigest()[:12].upper()
        await serve_remote(channel, token, False, secure=True)
    except (TimeoutError, ConnectionError, ValueError, RecursionError):
        pass
    finally:
        if token:
            auth.pairing.revoke(token)
        writer.close()


async def start():
    global FINGERPRINT
    ctx, fingerprint = certificate(ROOT)
    phones = Phones(ROOT)
    server = await asyncio.start_server(lambda r, w: accept(r, w, phones), "0.0.0.0", PORT,
                                        ssl=ctx, ssl_handshake_timeout=5, limit=config.MAX_INPUT_BYTES)
    try:
        udp, _ = await asyncio.get_running_loop().create_datagram_endpoint(
            Discovery, local_addr=("0.0.0.0", PORT))
    except Exception:
        server.close()
        raise
    FINGERPRINT = fingerprint
    return server, udp

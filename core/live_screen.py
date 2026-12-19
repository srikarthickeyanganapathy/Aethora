"""Authenticated LAN WebRTC signaling and lifetime for one monitor preview."""

import asyncio
from importlib.util import find_spec
import ipaddress
import logging
import os
import re
import secrets
from statistics import median
from time import monotonic

from core import touch_controls, config, win32_input as native
from core.input_protocol import InputError, choice, number, string

LOG = logging.getLogger(__name__)
LIVE_COMMANDS = {"live_action", "live_back", "live_buttons", "live_press", "live_frames", "live_frame", "live_displays", "live_offer", "live_stop", "live_quality", "live_pointer", "live_heartbeat", "live_measure"}
MAX_SDP = 12000
LEASE_SECONDS = 5
START_TIMEOUT = 15
MDNS = re.compile(r"[a-f0-9-]{36}\.local", re.I)


def available():
    return config.LIVE_SCREEN and all(find_spec(name) for name in ("aiortc", "av", "windows_capture"))


def allow_device(identity, local):
    return identity[0] != "launcher" and identity[1] and available() and (
        config.TLS_CERT or local or os.getenv("MOMTV_TRUSTED_LAN") == "1"
    )


def validate_offer(sdp, peer_ip):
    """Accept a single receive-only video m-line and local host ICE candidates."""
    if not sdp.isascii() or any(ord(character) < 32 and character not in "\r\n" for character in sdp):
        raise InputError("invalid_offer", "Invalid WebRTC signaling text")
    lines = sdp.splitlines()
    media = [line for line in lines if line.startswith("m=")]
    directions = [line for line in lines if line in {"a=sendrecv", "a=sendonly", "a=recvonly", "a=inactive"}]
    if len(media) != 1 or not media[0].startswith("m=video ") or directions != ["a=recvonly"]:
        raise InputError("invalid_offer", "Expected one receive-only WebRTC video track")

    from aioice.ice import get_host_addresses

    source = ipaddress.ip_address(peer_ip)
    allowed = {source}
    if source.is_loopback:
        allowed.update(ipaddress.ip_address(address) for address in get_host_addresses(True, True))
    accepted = []
    candidates = 0
    for line in lines:
        if line.startswith("a=candidate:"):
            fields = line.split()
            if len(fields) < 8 or fields[1] != "1" or fields[2].lower() != "udp" or fields[6:8] != ["typ", "host"]:
                continue
            address = fields[4]
            try:
                if ipaddress.ip_address(address) not in allowed:
                    continue
            except ValueError:
                if not MDNS.fullmatch(address):
                    continue
            candidates += 1
        accepted.append(line)
    if candidates == 0 or candidates > 16:
        raise InputError("invalid_offer", "No usable local WebRTC candidates")
    return "\r\n".join(accepted) + "\r\n"


def encode_preview(frame):
    """Encode one bounded preview on demand, without queuing stale frames."""
    import base64
    import cv2

    ok, encoded = cv2.imencode(".jpg", frame.to_ndarray(format="bgr24"),
                               [cv2.IMWRITE_JPEG_QUALITY, 72])
    if not ok:
        raise OSError("Preview encoding failed")
    return base64.b64encode(encoded).decode("ascii")


class LiveSession:
    def __init__(self, remote, display, peer, track, notify):
        self.id = secrets.token_hex(16)
        self.remote = remote
        self.display = display
        self.peer = peer
        self.track = track
        self.notify = notify
        self.last_heartbeat = monotonic()
        self.profile = track.profile
        self.last_quality = 0.0
        self.measurements = []
        self.buttons = set()
        self.buttons_until = self.next_scan = 0

    def usable(self):
        return ((self.peer is None or self.peer.connectionState == "connected") and not self.track.finished
                and monotonic() - self.last_heartbeat < LEASE_SECONDS)


class LiveScreen:
    def __init__(self, input_controller):
        self.controller = input_controller
        self.session = None
        self.lock = asyncio.Lock()

    async def close(self, remote, *, stream=None, reason=None):
        async with self.lock:
            session = self.session
            if not session or session.remote is not remote or (stream is not None and stream != session.id):
                return
            self.session = None
            self.controller.release(remote)
            if remote.mode == "live":
                remote.mode = "remote"
            try:
                if session.peer is not None:
                    await session.peer.close()
            finally:
                try:
                    await session.track.close()
                except Exception as error:
                    LOG.warning("Live Screen capture shutdown failed (%s)", type(error).__name__)
            if reason:
                await session.notify({"type": "live_ended", "stream_id": session.id, "reason": reason})

    async def _open(self, remote, data, peer_ip, notify):
        device = string(data, "device", limit=32)
        frames = data["cmd"] == "live_frames"
        sdp = None if frames else validate_offer(string(data, "sdp", limit=MAX_SDP), peer_ip)
        display = next((item for item in native.displays() if item.device == device), None)
        if display is None:
            raise InputError("display_unavailable", "Refresh the displays and select one again")

        async with self.lock:
            if self.session:
                raise InputError("capture_busy", "Stop the current Live Screen stream first")

            from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription
            from core.screen_capture import MonitorTrack

            peer = None if frames else RTCPeerConnection(RTCConfiguration(iceServers=[]))
            track = MonitorTrack(display, profile=1 if frames else 2)
            session = LiveSession(remote, display, peer, track, notify)

            async def state_changed():
                if peer.connectionState in {"failed", "closed"} and self.session is session:
                    await self.close(remote, stream=session.id, reason="The video connection ended")

            try:
                async with asyncio.timeout(START_TIMEOUT):
                    if peer is not None:
                        peer.on("connectionstatechange", state_changed)
                        await peer.setRemoteDescription(RTCSessionDescription(sdp, "offer"))
                        peer.addTrack(track)
                        await peer.setLocalDescription(await peer.createAnswer())
                    await track.open()
                    await self.controller.execute(remote, "mode", {"mode": "live"})
                session.last_heartbeat = monotonic()
                self.session = session
                return {"stream_id": session.id, "sdp": peer.localDescription.sdp if peer else None,
                        "display": display.client_info()}
            except BaseException as error:
                if peer is not None:
                    await peer.close()
                await track.close()
                if isinstance(error, (asyncio.CancelledError, InputError)):
                    raise
                LOG.warning("Live Screen startup failed (%s)", type(error).__name__)
                raise InputError("capture_failed", "Windows could not start capture on that display") from error

    async def watch(self, remote):
        session = self.session
        if not session or session.remote is not remote:
            return
        try:
            attached = native.display_unchanged(session.display)
        except OSError:
            attached = False
        if session.track.finished or not attached:
            await self.close(remote, stream=session.id, reason="The captured display changed or stopped")
        elif monotonic() - session.last_heartbeat >= LEASE_SECONDS:
            await self.close(remote, stream=session.id, reason="The preview was disconnected or backgrounded")

    def record_measurement(self, session, data, peer_ip):
        if not config.LIVE_MEASURE:
            raise InputError("permission_denied", "Live Screen measurements are disabled")
        action = choice(data, "action", {"sample", "reset", "finish"})
        samples = session.measurements
        if action == "reset":
            samples.clear()
        if action == "sample":
            if len(samples) >= 64:
                raise InputError("measurement_limit", "Finish or reset this measurement")
            samples.append(number(data, "ms", 0, 3000))
        if action != "finish":
            return {"samples": len(samples)}
        if len(samples) < 5:
            raise InputError("not_enough_samples", "Complete at least five measured taps")
        warmup = min(4, len(samples) - 5)
        values = sorted(samples[warmup:])
        p95 = values[(len(values) * 95 + 99) // 100 - 1]
        result = {"samples": len(values), "median_ms": round(median(values), 1), "p95_ms": round(p95, 1)}
        LOG.info("Live Screen tap-to-frame result on %s from %s: %s",
                 session.display.name, "loopback" if ipaddress.ip_address(peer_ip).is_loopback else "LAN",
                 result)
        return result

    async def dispatch(self, remote, cmd, data, peer_ip, notify):
        if cmd == "live_displays":
            return {"displays": [item.client_info() for item in native.displays()]}
        if cmd in {"live_offer", "live_frames"}:
            return await self._open(remote, data, peer_ip, notify)

        stream = string(data, "stream_id", limit=32)
        if cmd == "live_stop":
            await self.close(remote, stream=stream)
            return {}
        session = self.session
        if not session or session.remote is not remote or session.id != stream:
            raise InputError("stale_stream", "Live Screen session ended")
        if cmd == "live_heartbeat":
            session.last_heartbeat = monotonic()
            return {}
        if not session.usable():
            raise InputError("capture_unavailable", "Wait for the Live Screen preview")
        if cmd == "live_action":
            return await self.controller.live_action(remote, session.display, data)
        if cmd == "live_back":
            return self.controller.live_back(remote, session.display)
        if cmd in {"live_buttons", "live_press"}:
            now = monotonic()
            if cmd == "live_buttons" and now < session.next_scan:
                raise InputError("busy", "Please wait a moment")
            session.next_scan = now + .35
            if cmd == "live_press":
                token = string(data, "button", limit=24)
                if token not in session.buttons or now > session.buttons_until:
                    raise InputError("stale_control", "Refresh the buttons first")
            session.buttons.clear()
            items = await touch_controls.buttons(session.display)
            if self.session is not session or not session.usable() or not native.display_unchanged(session.display):
                raise InputError("stale_stream", "Restart Live Screen")
            if cmd == "live_buttons":
                session.buttons = set(items)
                session.buttons_until = monotonic() + 20
                return {"buttons": [{k: item[k] for k in ("id", "label", "app")} for item in items.values()]}
            item = items.get(token)
            if not item or item["hwnd"] != native.user32.GetForegroundWindow():
                raise InputError("stale_control", "The window changed. Refresh the buttons.")
            return self.controller.live_pointer(remote, session.display,
                                                {"action": "tap", "x": item["x"], "y": item["y"]})
        if cmd == "live_frame":
            if session.peer is not None:
                raise InputError("wrong_mode", "Start a compatibility preview first")
            session.last_heartbeat = monotonic()
            try:
                frame = await asyncio.wait_for(session.track.recv(), 1.5)
                return {"jpeg": await asyncio.to_thread(encode_preview, frame)}
            except Exception as error:
                await self.close(remote, stream=stream)
                raise InputError("capture_failed", "Windows stopped delivering frames. Restart preview.") from error
        if cmd == "live_measure":
            return self.record_measurement(session, data, peer_ip)
        if cmd == "live_quality":
            profile = number(data, "profile", 0, 2)
            if type(profile) is not int:
                raise InputError("invalid_payload", "Invalid Live Screen quality")
            now = monotonic()
            if now - session.last_quality >= 2:
                session.profile = session.track.profile = profile
                session.last_quality = now
            return {"profile": session.profile}

        return self.controller.live_pointer(remote, session.display, data)

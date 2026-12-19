"""Authenticated WebSocket transport and ordered command dispatch."""

import asyncio
import json
import logging
import secrets
from urllib.parse import quote, quote_plus, urlsplit

from websockets.exceptions import ConnectionClosed

from core.aethvyr import AethvyrClient, OPERATIONS, configured_extension
from core.apps_manager import APP_SHORTCUTS, delete_custom_app, load_all_apps, save_custom_app
from core.auth import TV_JOB_SECONDS, allowed_origins, cookie_token, pairing, web_url
from core.cdp_bridge import cdp_bridge
from core import config, voice_intents, network_policy
from core.youtube_tv import TVPlayer, URL as YOUTUBE_TV
from core.config import HTTP_PORT, HTTP_SCHEME, LIVE_MEASURE, WS_PORT
from core.input_controller import INPUT_COMMANDS, RemoteInput, controller, native
from core.input_protocol import InputError, Sequence, choice, string
from core.kiosk_supervisor import kiosk_supervisor
from core.loop_registry import get_loop
from core.live_screen import LIVE_COMMANDS, LiveScreen, allow_device
from core.net_utils import LOCAL_IP

LOG = logging.getLogger(__name__)
CONNECTED_CLIENTS = {}
live_screen = LiveScreen(controller)
aethvyr = AethvyrClient(cdp_bridge)


async def broadcast_status(data):
    message = json.dumps(data)
    await asyncio.gather(*(
        ws.send(message) for ws, (token, local) in list(CONNECTED_CLIENTS.items())
        if pairing.identity(token, local=local)
    ), return_exceptions=True)


def notify_apps_updated():
    loop = get_loop()
    if loop and loop.is_running():
        asyncio.run_coroutine_threadsafe(
            broadcast_status({"type": "apps_updated", "apps": load_all_apps()}), loop
        )


async def ensure_kiosk():
    # Start blank so CDP sets the TV user agent before the very first YouTube request.
    if not kiosk_supervisor.is_running:
        await asyncio.to_thread(kiosk_supervisor.start, initial_url="about:blank")
    if not await cdp_bridge.wait_connected(10):
        raise InputError("launch_failed", "The TV browser did not connect")


async def navigate_to(target):
    await ensure_kiosk()
    if not await cdp_bridge.navigate(target):
        raise InputError("navigation_failed", "The TV browser could not open the page")
    return {"method": "cdp"}


async def open_app(target):
    url = APP_SHORTCUTS.get(target.lower(), target)
    if target.lower() == "jiosaavn":
        url = "https://www.jiosaavn.com/"
    if not web_url(url):
        raise InputError("invalid_payload", "Only HTTP(S) websites can be launched")
    parsed = urlsplit(url)
    if parsed.hostname in {"youtube.com", "www.youtube.com"} and parsed.path.rstrip("/") in {"", "/tv"}:
        url = YOUTUBE_TV
    async with controller.browser_lock:
        return await navigate_to(url)


async def search_youtube(query, *, play=False):
    async with controller.browser_lock:
        await ensure_kiosk()
        if not await cdp_bridge.focus():
            raise InputError("tv_focus", "The TV tab is unavailable")
        return await TVPlayer(cdp_bridge).search(query, play=play)


SEARCH_URLS = {
    "web": "https://www.google.com/search?q=",
    "hotstar": "https://www.hotstar.com/in/explore?search_query=",
    "netflix": "https://www.netflix.com/search?q=",
    "jiosaavn": "https://www.jiosaavn.com/search/",
    "zee5": "https://www.zee5.com/search?q=",
    "airtelxstream": "https://www.airtelxstream.in/search?q=",
    "netmirror": "https://net11.cc/search?q=",
}


def search_url(destination, query):
    destination = {"google": "web", "disney": "hotstar"}.get(destination, destination)
    if destination in SEARCH_URLS:
        prefix = SEARCH_URLS[destination]
        return prefix + (quote(query, safe="") if prefix.endswith("/") else quote_plus(query))
    for app in load_all_apps():
        if (app.get("id") or app.get("app")) != destination or not web_url(app.get("url")):
            continue
        page = urlsplit(app["url"])
        # Optional per-site relative template in apps.json, never supplied by the phone.
        template = app.get("search_path", "/search?q={query}")
        if isinstance(template, str) and template.startswith("/") and "{query}" in template:
            url = f"{page.scheme}://{page.netloc}" + template.replace("{query}", quote(query, safe=""))
            if web_url(url) and urlsplit(url).netloc == page.netloc:
                return url
    raise InputError("invalid_payload", "Unsupported search destination")


def voice_packet(data):
    raw = string(data, "text", limit=512)
    normalized = voice_intents.normalize(raw)
    if not raw.strip():
        LOG.info("[VOICE] %r -> %r -> empty -> no action", raw, normalized)
        raise InputError("voice_empty", "No speech heard")
    packet = voice_intents.route(raw, load_all_apps())
    intent = packet["cmd"]
    label = {
        "volume": "Volume " + packet.get("action", ""),
        "key": packet.get("key", "").capitalize(),
        "launch": "Open " + packet.get("app", ""),
        "search": "Search " + packet.get("destination", ""),
        "home": "TV Home", "youtube_next": "Next video", "youtube_play": "Play on YouTube TV",
    }[intent]
    LOG.info("[VOICE] %r -> %r -> %s -> %s", raw, normalized, intent, packet)
    return packet, label


async def handle_websocket_message(data, remote):
    cmd = data["cmd"]
    if cmd in INPUT_COMMANDS:
        return {"status": "ok", **await controller.execute(remote, cmd, data)}
    if cmd in {"add_app", "delete_app"} and not remote.desktop_allowed:
        raise InputError("permission_denied", "Manage websites on the TV")
    if cmd in OPERATIONS:
        if not remote.desktop_allowed and data.get("action") in {"clear","download","library","resume"}:
            raise InputError("permission_denied", "Windows approval required for library and download controls")
        response = await aethvyr.dispatch(cmd, data)
        if not remote.desktop_allowed and isinstance(response.get("result"), dict):
            response["result"]["history"] = []
        return {"status": "ok", **response}
    if cmd == "ping":
        return {"status": "ok", "pong": True}
    if cmd == "get_apps":
        return {"status": "ok", "apps": load_all_apps()}
    if cmd == "netmirror_browser":
        if remote.mode != "desktop" or not remote.desktop_allowed:
            raise InputError("permission_denied", "Select approved Desktop mode first")
        import os
        await asyncio.to_thread(os.startfile, "https://net11.cc/")
        return {"status": "ok"}
    if cmd == "launch":
        target = string(data, "url", default=data.get("app"))
        return {"status": "ok", **await open_app(target)}
    if cmd == "home":
        return {"status": "ok", **await open_app("home")}
    if cmd == "youtube_next":
        async with controller.browser_lock:
            await ensure_kiosk()
            if not await cdp_bridge.focus():
                raise InputError("tv_focus", "The TV tab is unavailable")
            return {"status": "ok", **await TVPlayer(cdp_bridge).next()}
    if cmd in {"search", "youtube_play"}:
        query = " ".join(string(data, "query", limit=2048).split())[:120]
        if not query:
            raise InputError("invalid_payload", "Enter a search query")
        destination = string(data, "destination", default="youtube")
        if cmd == "youtube_play" or destination == "youtube":
            return {"status": "ok", **await search_youtube(query, play=cmd == "youtube_play")}
        return {"status": "ok", **await open_app(search_url(destination, query))}
    if cmd == "kiosk_close":
        if not remote.desktop_allowed or remote.mode != "desktop":
            raise InputError("permission_denied", "Select approved Desktop mode to close MOM TV")
        controller.release(remote)
        await asyncio.to_thread(kiosk_supervisor.stop)
        return {"status": "ok"}
    if cmd == "add_app":
        app = data.get("app")
        if not isinstance(app, dict) or not web_url(app.get("url")):
            raise InputError("invalid_payload", "Expected a website app")
        result = await asyncio.to_thread(save_custom_app, app)
        if result.get("status") != "ok":
            raise InputError("save_failed", "Could not save the website")
        notify_apps_updated()
        return {"status": "ok", "result": result}
    if cmd == "delete_app":
        app_id = string(data, "id", limit=128)
        if not await asyncio.to_thread(delete_custom_app, app_id):
            raise InputError("not_found", "Website was not found")
        notify_apps_updated()
        return {"status": "ok"}
    raise InputError("unknown_command", "Unknown command")


def _authenticate(ws):
    headers = ws.request.headers
    allowed = allowed_origins(LOCAL_IP)
    if any(len(headers.get_all(name)) != 1 for name in ("Host","Origin","Cookie")):
        return None, False
    origin = headers.get("Origin")
    if origin not in allowed:
        return None, False
    host = headers.get("Host")
    if host != origin.split("://", 1)[1].rsplit(":", 1)[0] + f":{WS_PORT}":
        return None, False
    local = (ws.remote_address[0] in {"127.0.0.1", "::1"} and
             origin in {f"{HTTP_SCHEME}://localhost:{HTTP_PORT}", f"{HTTP_SCHEME}://127.0.0.1:{HTTP_PORT}"})
    return cookie_token(headers.get("Cookie")), local


async def _watch_held_input(ws, remote, token, local):
    while True:
        await asyncio.sleep(0.2 if remote.held else 1)
        restricted = (remote.desktop_allowed and not local and ws.remote_address[0] not in {"127.0.0.1", "::1"}
                      and await network_policy.profile() != "private")
        if restricted or not pairing.identity(token, local=local):
            controller.release(remote)
            await live_screen.close(remote)
            await ws.close(4003 if restricted else 4001, "Network changed" if restricted else "Pair this device on the TV")
            return
        await live_screen.watch(remote)
        if remote.held and remote.target_pid and native.foreground_pid() != remote.target_pid:
            controller.release(remote)


async def _broadcast_clients():
    await broadcast_status({
        "type": "clients_update", "count": len(CONNECTED_CLIENTS),
        "has_remote": any(not local for _, local in CONNECTED_CLIENTS.values()),
    })


async def websocket_handler(ws):
    token, local = _authenticate(ws)
    if not pairing.identity(token, local=local):
        return await ws.close(4001, "Pair this device on the TV")
    try:
        packet = json.loads(await asyncio.wait_for(ws.recv(), 6))
        valid = isinstance(packet, dict) and pairing.consume(packet.get("ticket"), token, ws.request.headers["Origin"])
    except (ValueError, RecursionError, TimeoutError, ConnectionClosed):
        valid = False
    if not valid:
        return await ws.close(4001, "Socket authorization expired")
    await serve_remote(ws, token, local)


async def serve_remote(ws, token, local, *, secure=False):
    identity = pairing.identity(token, local=local)
    if not identity:
        await ws.close(4001, "Pair this device on the TV")
        return

    network = "local"
    if not local and ws.remote_address[0] not in {"127.0.0.1", "::1"}:
        network = await network_policy.profile()
        if network != "private" or not secure:
            identity = (identity[0], False)
    remote = RemoteInput(desktop_allowed=identity[1])
    controller.active.add(remote)
    sequence = Sequence(secrets.token_hex(16))
    CONNECTED_CLIENTS[ws] = (token, local)
    watcher = asyncio.create_task(_watch_held_input(ws, remote, token, local))

    live_allowed = bool(allow_device(identity, local or secure))
    frames_allowed = live_allowed and bool(local or secure or config.TLS_CERT)

    async def notify(event):
        try:
            await ws.send(json.dumps(event))
        except (ConnectionClosed, ConnectionError, TimeoutError):
            pass

    tv_job = None

    async def play_on_tv(data):
        try:
            async with asyncio.timeout(TV_JOB_SECONDS):
                result = await handle_websocket_message(data, remote)
            await notify({"type":"tv_result", **result})
        except InputError as error:
            await notify({"type":"tv_result", "message":str(error)})
        except Exception:
            await notify({"type":"tv_result", "message":"TV search took too long. Please try again."})

    async def dispatch(data):
        nonlocal tv_job
        if not pairing.identity(token, local=local):
            raise InputError("permission_denied", "Pair this device on the TV")
        try:
            cmd = data["cmd"]
            spoken = cmd == "voice_text"
            if spoken:
                data, label = voice_packet(data)
                cmd = data["cmd"]
            # Long TV navigation must not block WebRTC signaling or input acknowledgements.
            youtube = cmd in {"youtube_play", "youtube_next", "search"}
            if tv_job and not tv_job.done() and (youtube or cmd in {"home","launch","key","kiosk_close","aethvyr_local"}):
                tv_job.cancel()
                await asyncio.gather(tv_job, return_exceptions=True)
            if youtube:
                tv_job = asyncio.create_task(play_on_tv(data))
                reply = {"status": "ok", "accepted": True}
                if spoken:
                    reply["voice_action"] = label
                return reply
            if spoken:
                # Always target the TV even if the phone was previously in Desktop mode.
                reply = await handle_websocket_message(data, RemoteInput(False))
                return {**reply, "voice_action": label}
            if cmd in LIVE_COMMANDS:
                if not live_allowed or (cmd in {"live_frames", "live_frame"} and not frames_allowed):
                    raise InputError("permission_denied", "Live Screen requires host approval and secure signaling")
                result = await live_screen.dispatch(remote, cmd, data, ws.remote_address[0], notify)
                return {"status": "ok", **result}
            if cmd == "mode":
                if data.get("mode") == "live":
                    raise InputError("wrong_mode", "Start Live Screen with an approved capture request")
                await live_screen.close(remote)
            return await handle_websocket_message(data, remote)
        except InputError:
            raise
        except Exception as error:
            LOG.warning("Command %s failed (%s)", data["cmd"], type(error).__name__)
            raise InputError("execution_failed", "Host could not complete the command") from error

    try:
        await ws.send(json.dumps({
            "type": "welcome", "session_id": sequence.session, "ip": LOCAL_IP, "http_port": HTTP_PORT,
            "desktop_allowed": remote.desktop_allowed, "live_allowed": live_allowed, "network": network,
            "phone_id": getattr(ws, "phone_id", None),
            "desktop_enabled": config.DESKTOP_CONTROL,
            "live_enabled": config.LIVE_SCREEN,
            "frame_preview": frames_allowed,
            "voice_text": True,
            "live_measure": live_allowed and LIVE_MEASURE,
            "cdp_active": cdp_bridge.is_connected,
            "aethvyr_enabled": configured_extension() is not None,
        }))
        await _broadcast_clients()
        async for raw in ws:
            try:
                data = json.loads(raw)
            except (ValueError, RecursionError):
                data = None
            ack = await sequence.execute(data, dispatch)
            await ws.send(json.dumps(ack))
    except (ConnectionClosed, ConnectionError, TimeoutError):
        pass
    finally:
        if tv_job:
            tv_job.cancel()
            await asyncio.gather(tv_job, return_exceptions=True)
        CONNECTED_CLIENTS.pop(ws, None)
        controller.active.discard(remote)
        controller.release(remote)
        watcher.cancel()
        await asyncio.gather(watcher, return_exceptions=True)
        await live_screen.close(remote)
        await _broadcast_clients()

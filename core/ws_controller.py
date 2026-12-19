"""Authenticated WebSocket transport and ordered command dispatch."""

import asyncio
import json
import logging
import secrets
from urllib.parse import quote_plus

from websockets.exceptions import ConnectionClosed

from core.aethvyr import AethvyrClient, OPERATIONS, configured_extension
from core.apps_manager import APP_SHORTCUTS, delete_custom_app, load_all_apps, save_custom_app
from core.auth import allowed_origins, cookie_token, pairing, web_url
from core.cdp_bridge import cdp_bridge
from core import config, voice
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


async def navigate_to(target):
    if not kiosk_supervisor.is_running:
        await asyncio.to_thread(kiosk_supervisor.start, initial_url=target)
        if kiosk_supervisor.is_running:
            return {"method": "kiosk_launch"}
        raise InputError("launch_failed", "Could not start the MOM TV browser")
    if not await cdp_bridge.navigate(target):
        raise InputError("navigation_failed", "The MOM TV browser could not open the page")
    return {"method": "cdp"}


async def handle_websocket_message(data, remote):
    cmd = data["cmd"]
    if cmd in INPUT_COMMANDS:
        return {"status": "ok", **await controller.execute(remote, cmd, data)}
    if cmd in OPERATIONS:
        return {"status": "ok", **await aethvyr.dispatch(cmd, data)}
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
        url = APP_SHORTCUTS.get(target.lower(), target)
        if not web_url(url):
            raise InputError("invalid_payload", "Only HTTP(S) websites can be launched")
        return {"status": "ok", **await navigate_to(url)}
    if cmd == "home":
        from core.config import TV_URL

        return {"status": "ok", **await navigate_to(TV_URL)}
    if cmd in ("youtube_play", "youtube_next") or (cmd == "search" and data.get("destination","youtube") == "youtube"):
        async with controller.browser_lock:
            player = TVPlayer(cdp_bridge)
            if cmd == "youtube_next":
                return {"status":"ok", **await player.next()}
            query = " ".join(string(data, "query", limit=2048).split())[:120]
            if not query:
                raise InputError("invalid_payload", "Say a title to play")
            if not kiosk_supervisor.is_running:
                await navigate_to(YOUTUBE_TV)
                await cdp_bridge.wait_connected(8)
            return {"status":"ok", **await player.search(query, play=cmd=="youtube_play")}
    if cmd == "search":
        query = string(data, "query", limit=2048).strip()
        destination = choice(data, "destination", {"youtube", "web", "google", "hotstar", "disney"}, "youtube")
        if not query:
            raise InputError("invalid_payload", "Enter a search query")
        urls = {
            "web": "https://www.google.com/search?q=",
            "hotstar": "https://www.hotstar.com/in/explore?search_query=",
        }
        destination = {"google": "web", "disney": "hotstar"}.get(destination, destination)
        return {"status": "ok", **await navigate_to(urls[destination] + quote_plus(query))}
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
        if not pairing.identity(token, local=local):
            controller.release(remote)
            await live_screen.close(remote)
            await ws.close(4001, "Pair this device on the TV")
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
    await serve_remote(ws, token, local)


async def serve_remote(ws, token, local, *, secure=False):
    identity = pairing.identity(token, local=local)
    if not identity:
        await ws.close(4001, "Pair this device on the TV")
        return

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

    speech = voice.VoiceSession(notify)
    voice_enabled = bool((secure or local) and voice.available())

    tv_job = None

    async def play_on_tv(data):
        try:
            async with asyncio.timeout(35):
                result = await handle_websocket_message(data, remote)
            await notify({"type":"tv_result", **result})
        except InputError as error:
            await notify({"type":"tv_result", "message":str(error)})
        except Exception:
            await notify({"type":"tv_result", "message":"YouTube TV took too long. Please try again."})

    async def dispatch(data):
        nonlocal tv_job
        if not pairing.identity(token, local=local):
            raise InputError("permission_denied", "Pair this device on the TV")
        try:
            cmd = data["cmd"]
            # Keep acknowledgements, audio chunks and Live Screen traffic moving during TV navigation.
            youtube = cmd in {"youtube_play","youtube_next"} or (
                cmd == "search" and data.get("destination","youtube") == "youtube")
            if tv_job and not tv_job.done() and (youtube or cmd in {"home","launch","key","kiosk_close","aethvyr_local"}):
                tv_job.cancel()
                await asyncio.gather(tv_job, return_exceptions=True)
            if youtube:
                tv_job = asyncio.create_task(play_on_tv(data))
                return {"status":"ok","accepted":True}
            if cmd in voice.COMMANDS:
                if not voice_enabled:
                    raise InputError("permission_denied", "Use the paired Android app for offline voice")
                return {"status": "ok", **speech.dispatch(data)}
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
            "desktop_allowed": remote.desktop_allowed, "live_allowed": live_allowed,
            "phone_id": getattr(ws, "phone_id", None),
            "desktop_enabled": config.DESKTOP_CONTROL,
            "live_enabled": config.LIVE_SCREEN,
            "frame_preview": frames_allowed,
            "offline_voice": voice_enabled,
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
        speech.clear()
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

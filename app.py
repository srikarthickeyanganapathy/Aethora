"""Start the Windows kiosk, remote servers and Android discovery."""
import argparse
import asyncio
import sys
import threading
import traceback

import websockets

from core.auth import server_tls_context
from core.cdp_bridge import cdp_bridge
from core.config import BRAVE_PROFILE_DIR, CDP_PORT, HTTP_PORT, HTTP_SCHEME, MAX_INPUT_BYTES, WS_PORT
from core.http_server import start_http_server
from core.kiosk_supervisor import kiosk_supervisor
from core.logging_config import setup_logging
from core.loop_registry import set_loop
from core.net_utils import LOCAL_IP
from core.ws_controller import websocket_handler

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def print_startup_banner():
    """Print an ASCII QR code and setup guide in the console."""
    from core.net_utils import get_pairing_url

    remote_url = get_pairing_url()
    tv_url = f"{HTTP_SCHEME}://localhost:{HTTP_PORT}/tv"

    print("\n" + "═" * 65)
    print("  📺  Aethora 3.0 — SMART TV KIOSK & CDP REMOTE SERVER RUNNING")
    print("═" * 65)
    print(f"  ▶ Local LAN IP:        {LOCAL_IP}")
    print(f"  ▶ HTTP Web Server:     {HTTP_SCHEME}://localhost:{HTTP_PORT} (Port {HTTP_PORT})")
    print(f"  ▶ WebSocket Engine:    ws://localhost:{WS_PORT} (Port {WS_PORT})")
    print(f"  ▶ Brave CDP Port:      http://127.0.0.1:{CDP_PORT} (Port {CDP_PORT})")
    print(f"  ▶ Browser Binary:      {kiosk_supervisor.browser_name} ({kiosk_supervisor.browser_path or 'Standard'})")
    print(f"  ▶ TV User Profile:     {BRAVE_PROFILE_DIR}")
    print("─" * 65)
    print(f"  📱 MOM'S PHONE REMOTE: {remote_url}")
    print(f"  🖥️  TV 10-FOOT LAUNCHER: {tv_url}")
    print("─" * 65)

    # Generate and print ASCII QR code
    try:
        import qrcode
        qr = qrcode.QRCode(border=1)
        qr.add_data(remote_url)
        qr.make(fit=True)
        print("  SCAN QR CODE WITH PHONE CAMERA TO CONNECT:\n")
        qr.print_ascii(invert=True)
    except Exception:
        print(f"  Scan or open in phone browser: {remote_url}")

    print("═" * 65 + "\n")


# ==============================================================================
# MAIN ENTRY POINT & LIFECYCLE SUPERVISOR
# ==============================================================================
async def main():
    parser = argparse.ArgumentParser(description="Aethora Server")
    parser.add_argument("--no-kiosk", action="store_true", help="Skip starting the browser kiosk")
    args = parser.parse_args()
    from core.aethvyr import configured_extension
    aethvyr = configured_extension()

    set_loop(asyncio.get_running_loop())
    setup_logging()

    from core import phone
    mobile = None
    try:
        mobile = await phone.start()
    except (OSError, ValueError, ImportError) as error:
        print(f"Android discovery unavailable: {error}")

    # 1. Start HTTP Server in background daemon thread
    from core.auth import allowed_origins
    tls = server_tls_context()
    http_thread = threading.Thread(target=start_http_server, args=(tls,), name="HTTPServerThread", daemon=True)
    http_thread.start()

    # 2. Print Startup Banner & QR code
    if sys.stdout is not None and tls:
        print_startup_banner()
    elif sys.stdout is not None:
        print("Use Pair Phone on the TV with the Android app. Browser access is local only.")
    if aethvyr:
        print("Aethvyr 3.0.0")

    # 3. Launch Brave in SEB Kiosk Mode with Remote Debugging
    if not args.no_kiosk:
        kiosk_supervisor.start()

    # 4. Start CDP Controller Bridge Background Worker
    cdp_task = asyncio.create_task(cdp_bridge.run())

    # 5. Start Resilient WebSocket Automation Server on port 8766
    try:
        async with websockets.serve(websocket_handler, "0.0.0.0" if tls else "127.0.0.1", WS_PORT,
                                    origins=list(allowed_origins(LOCAL_IP)),
                                    ssl=tls, compression=None, max_size=MAX_INPUT_BYTES, max_queue=8, ping_interval=5, ping_timeout=5, close_timeout=1):
            await asyncio.Future()  # Run indefinitely
    except asyncio.CancelledError:
        pass
    finally:
        set_loop(None)
        if mobile:
            for listener in mobile:
                listener.close()
        # Cancel the CDP bridge task and actually wait for it to unwind before
        # calling cdp_bridge.stop() — previously these ran concurrently, so
        # stop() could tear down state the task's own cancellation handler
        # was still mid-cleanup on.
        cdp_task.cancel()
        try:
            await asyncio.wait_for(cdp_task, timeout=5)
        except asyncio.CancelledError:
            pass
        except asyncio.TimeoutError:
            print("[-] Timeout waiting for CDP bridge task to cancel")
        except Exception:
            traceback.print_exc()
        await cdp_bridge.stop()
        kiosk_supervisor.stop()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Aethora Server stopped by user.")
    except Exception:
        print("[-] Aethora Server crashed:")
        traceback.print_exc()
    finally:
        kiosk_supervisor.stop()
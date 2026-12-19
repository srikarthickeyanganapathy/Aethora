"""Interactive startup for the packaged host and CMD shortcut."""
import asyncio
import os
import sys
from pathlib import Path


async def check_preview():
    """Exercise packaged capture locally with no socket, file or pointer events."""
    from core import win32_input
    from core.input_controller import RemoteInput, controller
    from core.live_screen import LiveScreen

    display = next(item for item in win32_input.displays() if item.primary)
    remote = RemoteInput(True)
    service = LiveScreen(controller)
    await controller.execute(remote, "mode", {"mode": "desktop"})
    try:
        result = await service.dispatch(remote, "live_frames",
            {"cmd": "live_frames", "device": display.device}, "127.0.0.1", None)
        for _ in range(3):
            frame = await service.dispatch(remote, "live_frame",
                {"stream_id": result["stream_id"]}, "127.0.0.1", None)
            assert frame["jpeg"].startswith("/9j/")
    finally:
        await service.close(remote)
    print("Desktop mode and local preview passed")


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    if getattr(sys, "frozen", False) and "MOMTV_AETHVYR_PATH" not in os.environ:
        os.environ["MOMTV_AETHVYR_PATH"] = str(Path(sys._MEIPASS) / "players" / "2.10.6")
    if getattr(sys, "frozen", False) and len(sys.argv) == 1:
        from core.tray import run
        run()
        sys.exit(0)
    if "--check-preview" in sys.argv:
        asyncio.run(check_preview())
        sys.exit(0)
    if "--forget-phones" in sys.argv:
        from core.phone import ROOT
        (ROOT / "phones.json").unlink(missing_ok=True)
        print("Saved phones removed. Restart the host before pairing again.")
        sys.exit(0)
    if "--check" in sys.argv:
        from core import tray
        tray.apply_access({"desktop": True})
        from core import auth, config
        assert auth.DESKTOP_CONTROL and config.LIVE_SCREEN
        import core.screen_capture
        import tempfile
        from core.phone import certificate
        with tempfile.TemporaryDirectory() as folder:
            certificate(Path(folder))
            if getattr(sys, "frozen", False):
                from core import tray, touch_controls
                import subprocess
                import time
                tray.ROOT = Path(folder)
                tray.save_json(tray.ROOT / "phones.json", {"test": {"expires": time.time()+60, "desktop": False}})
                tray.run(smoke=True)
                subprocess.run([str(touch_controls.helper()), "--check"], check=True,
                               creationflags=subprocess.CREATE_NO_WINDOW, timeout=8)
        from core.voice import worker
        try:
            assert worker.predict(("turn on the captions", b"", "auto")).get("action") == "captions"
            assert "heard" in worker.predict(("", b"\x00\x03" * 8000, "ta"))
        finally:
            worker.stop()
        import app
        from core.config import WEB_DIR
        for name in ("index.html", "tv.html", "live-screen.js", "remote-input.js"):
            assert (Path(WEB_DIR) / name).is_file()
        print("Host and capture modules loaded")
        sys.exit(0)
    if sys.stdin and sys.stdin.isatty() and len(sys.argv) == 1:
        print("MOM TV | Choose which phones can control Windows and view the screen.")
        if not os.getenv("MOMTV_TLS_CERT"):
            print("Android uses encrypted pairing. Browser HTTP is for trusted Wi-Fi only.")
        if input("Allow Desktop and Live Screen for approved phones (including remembered phones) this session? [y/N] ").strip().lower() in ("y", "yes"):
            os.environ.update(MOMTV_ALLOW_DESKTOP="1", MOMTV_LIVE_SCREEN="1")
            from core.phone import ROOT, Phones
            try:
                Phones(ROOT).review_access()
            except (OSError, ValueError) as error:
                print(f"Unable to update saved phone permissions: {error}")

    import app
    try:
        asyncio.run(app.main())
    except KeyboardInterrupt:
        pass


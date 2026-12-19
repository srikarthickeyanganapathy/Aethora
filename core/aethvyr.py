"""Access Aethvyr 2.10.6 through its local popup."""


import asyncio
import base64
from dataclasses import dataclass
from hashlib import sha256
import json
import logging
import os
from pathlib import Path
from core.aethvyr_popup import popup, popup_request
from core.input_protocol import InputError

OPERATIONS = {"aethvyr_popup", "aethvyr_local"}


def extension_id(path, manifest):
    # Chromium hashes the public key or the unpacked Windows FilePath bytes.
    value = manifest.get("key")
    if value:
        source = base64.b64decode(value, validate=True)
    else:
        resolved = str(path)
        if len(resolved) >= 2 and resolved[1] == ":":
            resolved = resolved[0].upper() + resolved[1:]
        source = resolved.encode("utf-16-le")
    return sha256(source).hexdigest()[:32].translate(str.maketrans("0123456789abcdef", "abcdefghijklmnop"))


@dataclass(frozen=True)
class Extension:
    path: Path
    id: str


def configured_extension(*, strict=False):
    setting = os.environ.get("MOMTV_AETHVYR_PATH")
    if not setting:
        return None
    try:
        path = Path(setting).expanduser().resolve(strict=True)
        if "," in str(path):
            raise ValueError
        manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8-sig"))
        version = tuple(int(part) for part in manifest["version"].split("."))
        if (manifest.get("short_name") != "Aethvyr" or manifest.get("manifest_version") != 3
                or version != (2, 10, 6) or not (path / "popup" / "popup.html").is_file()):
            raise ValueError
        return Extension(path, extension_id(path, manifest))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        if strict:
            raise ValueError("MOMTV_AETHVYR_PATH must point to an unpacked Chromium Aethvyr 2.10.6 build") from None
        logging.getLogger(__name__).warning("Aethvyr unavailable. Using website playback.")
        return None


class AethvyrClient:
    def __init__(self, browser):
        self.browser = browser
        self.lock = asyncio.Lock()

    async def dispatch(self, cmd, data):
        if cmd not in OPERATIONS:
            raise InputError("unsupported-control", "Use the Remote tab for playback")
        extension = configured_extension()
        if not extension:
            raise InputError("aethvyr_unavailable", "Enable Aethvyr 2.10.6 on the laptop")
        async with self.lock:
            if cmd == "aethvyr_local":
                return await self.open_local(extension)
            return await popup(self.browser, extension.id, popup_request(data))

    async def open_local(self, extension):
        # Only the browser's own chooser can grant file access. No phone-supplied paths.
        url = f"chrome-extension://{extension.id}/player/player.html?mode=local"
        if not await self.browser.navigate(url):
            raise InputError("navigation_failed", "Could not open Aethvyr")
        for _ in range(55):
            result = await self.browser.send("Runtime.evaluate", {
                "expression": """(() => {
                    if (location.href !== %s) return false;
                    const root = document.getElementById('velostream-host')?.shadowRoot;
                    const open = root?.querySelector('.local-intake [data-open]');
                    if (!open || !open.getClientRects().length) return false;
                    open.focus();
                    open.click();
                    return true;
                })()""" % json.dumps(url),
                "returnByValue": True, "userGesture": True,
            })
            if result and result["result"].get("result", {}).get("value"):
                return {"method": "aethvyr_local"}
            await asyncio.sleep(.1)
        raise InputError("aethvyr_unavailable", "Local player unavailable. Check Aethvyr on the laptop.")

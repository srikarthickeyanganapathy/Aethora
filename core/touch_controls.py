"""Expose a short-lived snapshot of visible Windows buttons for a live display."""
import asyncio
import base64
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

from core.input_protocol import InputError


def helper():
    root = Path(__file__).parents[1]
    return (root if getattr(sys, "frozen", False) else root / "build") / "TouchControls.exe"


def parse_controls(output, bounds):
    left, top, width, height = bounds
    items = {}
    for row in output.splitlines()[:16]:
        hwnd, identity, x, y, label, app = row.split("|")
        x, y = int(x) - left, int(y) - top
        if not (0 <= x < width and 0 <= y < height):
            continue
        token = sha256(row.encode()).hexdigest()[:24]
        items[token] = dict(id=token, label=base64.b64decode(label).decode(),
                            app=base64.b64decode(app).decode(), hwnd=int(hwnd),
                            x=x / max(1, width-1), y=y / max(1, height-1))
    return items


def scan(bounds):
    try:
        result = subprocess.run([str(helper()), *map(str, bounds)], capture_output=True,
                                timeout=2, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return parse_controls(result.stdout.decode("ascii"), bounds)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise InputError("controls_unavailable", "Use direct touch or try Buttons again.") from error


async def buttons(display):
    return await asyncio.to_thread(scan, display.bounds)

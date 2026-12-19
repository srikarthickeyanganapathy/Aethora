"""Gate Windows control on the connected Windows network profiles."""
import asyncio
import subprocess
from time import monotonic

from core.touch_controls import helper

_cached = ("unknown", 0.0)
_lock = asyncio.Lock()


def read_profile():
    try:
        result = subprocess.run([str(helper()), "--network"], timeout=4, capture_output=True,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        return {0: "private", 2: "public"}.get(result.returncode, "unknown")
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"


async def profile():
    global _cached
    async with _lock:
        if monotonic() >= _cached[1]:
            _cached = (await asyncio.to_thread(read_profile), monotonic() + 20)
        return _cached[0]

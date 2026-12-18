"""Share the server loop with HTTP worker threads."""
import asyncio

_main_loop: asyncio.AbstractEventLoop | None = None


def get_loop() -> asyncio.AbstractEventLoop | None:
    return _main_loop


def set_loop(loop: asyncio.AbstractEventLoop | None):
    global _main_loop
    _main_loop = loop

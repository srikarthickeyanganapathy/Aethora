"""Wire format and numeric validation for Aethora input."""

import math
from dataclasses import dataclass
from time import perf_counter


class InputError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def number(data, name, lower, upper, default=None):
    value = data.get(name, default)
    if type(value) not in (int, float) or not lower <= value <= upper:
        raise InputError("invalid_payload", f"Invalid {name}")
    return value


def string(data, name, *, limit=4096, default=None):
    value = data.get(name, default)
    if not isinstance(value, str) or len(value) > limit:
        raise InputError("invalid_payload", f"Invalid {name}")
    try:
        value.encode("utf-8")
    except UnicodeError as error:
        raise InputError("invalid_payload", f"Invalid {name}") from error
    return value


def choice(data, name, allowed, default=None):
    value = string(data, name, limit=64, default=default)
    if value not in allowed:
        raise InputError("invalid_payload", f"Unsupported {name}")
    return value


@dataclass
class Sequence:
    session: str
    last: int = 0

    async def execute(self, data, dispatch):
        started = perf_counter()
        reply = {"type": "ack", "session_id": self.session}
        try:
            if not isinstance(data, dict) or data.get("session_id") != self.session:
                raise InputError("invalid_session", "Command belongs to another connection")
            seq = data.get("seq")
            if type(seq) is not int or not 1 <= seq < 2**53 or data.get("id") != f"{self.session}:{seq}":
                raise InputError("invalid_envelope", "Invalid command sequence or ID")
            reply.update(seq=seq, id=data["id"])
            if seq <= self.last:
                raise InputError("duplicate", "Command was already received")
            if seq != self.last + 1:
                raise InputError("out_of_order", "Command sequence contains a gap")
            self.last = seq
            cmd = string(data, "cmd", limit=32)
            reply["cmd"] = cmd
            reply.update(await dispatch(data))
        except InputError as error:
            reply.update(status="error", error={"code": error.code, "message": str(error)})
        reply["host_ms"] = round((perf_counter() - started) * 1000, 3)
        return reply


def apply_fraction(delta, remainder):
    total = delta + remainder
    pixels = math.trunc(total)
    return pixels, total - pixels


def map_display(x, y, bounds):
    left, top, width, height = bounds
    return left + round(x * (width - 1)), top + round(y * (height - 1))

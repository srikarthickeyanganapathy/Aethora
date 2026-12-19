"""Run with python -m tests.benchmark_input [samples]. Measures loopback ACK only."""

import asyncio
import json
import statistics
import sys
from time import perf_counter

import websockets

from core import ws_controller as transport
from core.auth import COOKIE, pairing
from core.config import HTTP_SCHEME


def summary(samples):
    ordered = sorted(samples)
    return {"median_ms": round(statistics.median(ordered), 3),
            "p95_ms": round(ordered[(len(ordered) * 95 + 99) // 100 - 1], 3)}


async def run(samples):
    token = pairing.redeem(pairing.issue())
    async with websockets.serve(transport.websocket_handler, "127.0.0.1", 0,
                                max_queue=8, compression=None) as server:
        transport.WS_PORT = server.sockets[0].getsockname()[1]
        url = f"ws://127.0.0.1:{transport.WS_PORT}"
        origin = f"{HTTP_SCHEME}://127.0.0.1:{transport.HTTP_PORT}"
        async with websockets.connect(url, origin=origin, compression=None,
                                      additional_headers={"Cookie": f"{COOKIE}={token}"}) as ws:
            await ws.send(json.dumps({"ticket": pairing.ticket(token, origin)}))
            welcome = json.loads(await ws.recv())
            session = welcome["session_id"]
            rtt, host = [], []
            for seq in range(1, samples + 41):
                message = json.dumps({
                    "cmd": "ping", "seq": seq, "id": f"{session}:{seq}", "session_id": session,
                })
                now = perf_counter()
                await ws.send(message)
                while True:
                    ack = json.loads(await ws.recv())
                    if ack.get("type") == "ack":
                        break
                assert ack["status"] == "ok" and ack["seq"] == seq
                if seq > 40:
                    rtt.append((perf_counter() - now) * 1000)
                    host.append(ack["host_ms"])
    print(json.dumps({"samples": samples, "ack_round_trip": summary(rtt), "host_dispatch": summary(host)}, indent=2))


if __name__ == "__main__":
    asyncio.run(run(int(sys.argv[1]) if len(sys.argv) > 1 else 1000))

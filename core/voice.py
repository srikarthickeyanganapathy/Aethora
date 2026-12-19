"""Bounded, per-connection utterances and a single, low-priority offline inference worker."""
import asyncio
import base64
import ctypes
import multiprocessing
import os
from pathlib import Path
import sys
from time import monotonic

from core.input_protocol import choice, string, InputError

MAX_BYTES = 16000 * 2 * 7
COMMANDS = {"voice_begin", "voice_data", "voice_finish", "voice_text", "voice_cancel"}


def available():
    root = Path(__file__).resolve().parents[1]
    pack = (root if getattr(sys, "frozen", False) else root / "build") / "voice"
    return all((pack / name).is_file() for name in (
        "indic/encoder.onnx", "indic/ctc_decoder.onnx", "indic/languages.json", "indic/mel_filters.f32",
        "small/model.bin", "small/tokenizer.json", "small/vocabulary.txt", "small/config.json",
        "intent/model_quint8_avx2.onnx", "intent/tokenizer.json", "intent/examples.npy"))


def _worker(pipe):
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", OMP_WAIT_POLICY="PASSIVE",
                      KMP_BLOCKTIME="0", RAYON_NUM_THREADS="1", TOKENIZERS_PARALLELISM="false",
                      HF_HUB_OFFLINE="1")
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)  # BELOW_NORMAL_PRIORITY_CLASS
    from core.voice_model import Assistant
    engine = Assistant()
    try:
        while pipe.poll(90):
            packet = pipe.recv()
            if packet is None:
                return
            try:
                result = engine.recognize(*packet)
                pipe.send(result)
            except Exception:
                pipe.send({"error": "Voice unavailable. Try typing your request."})
            finally:
                packet = result = None
    except (EOFError, BrokenPipeError):
        pass
    finally:
        pipe.close()


class Worker:
    def __init__(self):
        self.process = self.pipe = None
        self.busy = False

    def stop(self):
        if self.process:
            if self.process.is_alive():
                self.process.terminate()
            self.process.join(.5)
            self.pipe.close()
            self.process = self.pipe = None

    def predict(self, packet):
        if not self.process or not self.process.is_alive():
            self.stop()
            ctx = multiprocessing.get_context("spawn")
            self.pipe, child = ctx.Pipe()
            self.process = ctx.Process(target=_worker, args=(child,), daemon=True)
            self.process.start()
            child.close()
        try:
            self.pipe.send(packet)
            if not self.pipe.poll(15):
                raise TimeoutError
            return self.pipe.recv()
        except (OSError, EOFError):
            self.stop()
            return {"error": "Voice timed out. Please try again."}


worker = Worker()


class VoiceSession:
    def __init__(self, notify):
        self.notify = notify
        self.pending = None
        self.generation = 0
        self.last = -10
        self.clear()

    def clear(self):
        self.generation += 1
        self.started = None
        self.audio = bytearray()

    async def _predict(self, packet, ticket, generation):
        try:
            result = await asyncio.to_thread(worker.predict, packet)
        except Exception:
            result = {"error": "Offline voice could not start."}
        finally:
            worker.busy = False
        if generation == self.generation:
            await self.notify({"type": "voice_result", "ticket": ticket, **result})

    def dispatch(self, data):
        cmd = data["cmd"]
        now = monotonic()
        if cmd == "voice_cancel":
            self.clear()
            return {}
        if cmd == "voice_begin":
            self.clear()
            self.started = now
            return {}
        if cmd in ("voice_data", "voice_finish") and (self.started is None or now-self.started > 15):
            self.clear()
            raise InputError("voice_timeout", "Please record again")
        if cmd == "voice_data":
            try:
                raw = base64.b64decode(string(data, "pcm", limit=11000), validate=True)
                if not raw or len(raw) % 2 or len(self.audio)+len(raw) > MAX_BYTES:
                    raise ValueError
            except ValueError:
                self.clear()
                raise InputError("invalid_voice", "Invalid microphone data") from None
            self.audio.extend(raw)
            return {}
        ticket = string(data, "ticket", limit=32)
        if cmd == "voice_finish":
            if len(self.audio) < 8000:
                self.clear()
                raise InputError("voice_short", "Speak a little longer")
            packet = ("", bytes(self.audio), choice(data, "language", {"ta", "en", "auto", "wake", "hands", "hands_en"}))
        elif cmd == "voice_text":
            packet = (string(data, "text", limit=180).strip(), b"", "auto")
        else:
            raise InputError("invalid_voice", "Unknown voice request")
        self.clear()
        if worker.busy or now-self.last < .65:
            raise InputError("voice_busy", "Please try again in a moment")
        worker.busy = True
        self.last = now
        self.pending = asyncio.create_task(self._predict(packet, ticket, self.generation))
        return {"accepted": True}

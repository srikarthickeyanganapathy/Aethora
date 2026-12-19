"""Compare a paced local VP8 preview plus H.264 playback with and without the offline assistant."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path
from statistics import median
import sys
from time import perf_counter, sleep
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import av
    from core.voice import worker
    parser = argparse.ArgumentParser()
    parser.add_argument("video", help="local 1080p30 H.264 fixture at least 8 seconds long")
    parser.add_argument("audio", help="16 kHz mono PCM16 spoken command WAV")
    args = parser.parse_args()
    with wave.open(args.audio) as f:
        assert f.getframerate() == 16000 and f.getnchannels() == 1 and f.getsampwidth() == 2
        clip = f.readframes(112000)

    def speak():
        before = perf_counter()
        result = worker.predict(("", clip, "auto"))
        return round((perf_counter()-before)*1000), result.get("action", "clarify")

    def trial(enabled):
        encoder = av.CodecContext.create("libvpx", "w")
        encoder.width, encoder.height = 1280, 720
        encoder.pix_fmt = "yuv420p"
        encoder.thread_count = 2
        encoder.time_base = Fraction(1, 30)
        encoder.bit_rate = 1800000
        encoder.options = {"deadline":"realtime", "cpu-used":"8", "lag-in-frames":"0"}
        decoder = av.CodecContext.create("vp8", "r")
        decoder.thread_count = 2
        times, jobs = [], []
        received = 0
        with av.open(args.video) as player, ThreadPoolExecutor(max_workers=1) as pool:
            player.streams.video[0].codec_context.thread_count = 2
            frames = player.decode(video=0)
            start = perf_counter()
            for i in range(240):
                due = start + i/30
                sleep(max(0, due-perf_counter()))
                if enabled and i in (12, 102, 159, 210):
                    jobs.append(pool.submit(speak))
                frame = next(frames).reformat(1280,720,"yuv420p")
                frame.pts, frame.time_base = i, encoder.time_base
                for packet in encoder.encode(frame):
                    received += len(decoder.decode(packet))
                times.append(1000*(perf_counter()-due))
            print("voice", enabled, "decoded", received, "late", sum(t>1000/30 for t in times),
                  "p50/p95 ms", round(median(times),2), round(sorted(times)[227],2),
                  "utterances", [job.result() for job in jobs], flush=True)
    try:
        trial(False)
        trial(True)
    finally:
        worker.stop()


if __name__ == "__main__":
    main()

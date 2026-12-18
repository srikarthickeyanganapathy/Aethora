"""A bounded Windows Graphics Capture source for an aiortc video track."""

import asyncio
from fractions import Fraction
from threading import Lock
from time import perf_counter_ns

from aiortc import VideoStreamTrack
from aiortc.mediastreams import MediaStreamError
from av import VideoFrame
from windows_capture import WindowsCapture

from core.win32_input import display_unchanged

PROFILES = ((640, 15), (960, 24), (1280, 30))
RTP_TIME_BASE = Fraction(1, 90000)


class MonitorTrack(VideoStreamTrack):
    """Keep one converted frame and one pending notification at most."""

    def __init__(self, display, profile=2):
        super().__init__()
        self.display = display
        self.profile = profile
        self.loop = asyncio.get_running_loop()
        self.ready = asyncio.Event()
        self.available = asyncio.Event()
        self.lock = Lock()
        self.origin = 0
        self.last_sample = 0
        self.frame = None
        self.repeat_source = None
        self.repeats = 0
        self.last_pts = -1
        self.last_emitted = 0
        self.notification_pending = False
        self.finished = False
        self.error = None
        self.control = None

    def _signal(self):
        with self.lock:
            self.notification_pending = False
        self.ready.set()
        self.available.set()

    def _notify(self):
        if not self.notification_pending and not self.loop.is_closed():
            self.notification_pending = True
            self.loop.call_soon_threadsafe(self._signal)

    def _finish(self, error=None):
        with self.lock:
            self.finished = True
            self.frame = None
            self.error = error or self.error
            self._notify()

    def _on_frame(self, frame, control):
        now = perf_counter_ns()
        width, height = self.display.bounds[2:]
        if (frame.width, frame.height) != (width, height):
            self._finish("Display geometry changed")
            control.stop()
            return
        limit, fps = PROFILES[self.profile]
        if now - self.last_sample < 1_000_000_000 // fps:
            return
        self.last_sample = now
        self.origin = self.origin or now
        # WGC's mapped BGRA buffer is valid during the callback. PyAV owns the
        # converted copy that crosses threads. The even dimensions suit YUV420.
        factor = min(1, limit / max(width, height))
        out_width = max(2, int(width * factor / 2) * 2)
        out_height = max(2, int(height * factor / 2) * 2)
        try:
            sample = VideoFrame.from_ndarray(frame.frame_buffer, format="bgra").reformat(
                width=out_width, height=out_height, format="yuv420p", interpolation="BILINEAR"
            )
        except (ValueError, RuntimeError):
            self._finish("Captured frame conversion failed")
            control.stop()
            return
        sample.pts = (now - self.origin) * 90000 // 1_000_000_000
        sample.time_base = RTP_TIME_BASE
        with self.lock:
            if not self.finished:
                self.frame = sample
                self._notify()

    def _start(self):
        if not display_unchanged(self.display):
            raise OSError("Display selection changed")
        capture = WindowsCapture(monitor_index=self.display.index, cursor_capture=True, draw_border=None)

        @capture.event
        def on_frame_arrived(frame, capture_control):
            self._on_frame(frame, capture_control)

        @capture.event
        def on_closed():
            self._finish()

        self.control = capture.start_free_threaded()
        if not display_unchanged(self.display):
            raise OSError("Display selection changed")

    async def open(self):
        startup = asyncio.create_task(asyncio.to_thread(self._start))
        try:
            await asyncio.shield(startup)
            await asyncio.wait_for(self.ready.wait(), 5)
            if self.finished:
                raise OSError(self.error or "Windows ended the capture")
        except BaseException:
            await asyncio.gather(startup, return_exceptions=True)
            await self.close()
            raise

    async def recv(self):
        while True:
            # With a static desktop, WGC may stop producing frames. Send a short
            # tail at capture cadence so the receiver can play the last update,
            # followed by a low-rate keepalive for its decoder and jitter buffer.
            fps = PROFILES[self.profile][1]
            interval = 1 / fps
            elapsed = (perf_counter_ns() - self.last_emitted) / 1_000_000_000
            if elapsed < interval:
                await asyncio.sleep(interval - elapsed)
            tail = interval if self.repeats < 2 else 0.33
            timeout = max(0, tail - elapsed) if self.repeat_source is not None else None
            try:
                if not self.available.is_set() and timeout != 0:
                    await asyncio.wait_for(self.available.wait(), timeout)
            except TimeoutError:
                pass
            self.available.clear()
            with self.lock:
                if self.finished or self.readyState != "live":
                    self.repeat_source = None
                    raise MediaStreamError
                sample = self.frame
                self.frame = None
            if sample is not None:
                self.repeat_source = sample
                self.repeats = 0
            elif self.repeat_source is not None:
                sample = VideoFrame.from_ndarray(self.repeat_source.to_ndarray(), format="yuv420p")
                sample.pts = (perf_counter_ns() - self.origin) * 90000 // 1_000_000_000
                self.repeats += 1
            else:
                continue
            sample.time_base = RTP_TIME_BASE
            sample.pts = max(sample.pts, self.last_pts + 90000 // fps) if self.last_pts >= 0 else sample.pts
            self.last_pts = sample.pts
            self.last_emitted = perf_counter_ns()
            return sample

    def stop(self):
        super().stop()
        self.repeat_source = None
        self._finish()

    async def close(self):
        self.stop()
        control, self.control = self.control, None
        if control and not control.is_finished():
            await asyncio.to_thread(control.stop)

"""Visible monitor target for an opt-in phone-to-Live-Screen check."""

import argparse
import ctypes
from ctypes import wintypes
import json
from pathlib import Path

from core.win32_input import LIVE_POINTER_MARKER, displays, user32

TAP_TARGETS = ((.50, .42), (.29, .65), (.71, .65))
DRAG_TARGETS = ((.26, .42), (.74, .68))
COLORS = ("#ed203b", "#21d94d")


def scale_for(handle):
    shcore = ctypes.WinDLL("shcore")
    scale = ctypes.c_int()
    shcore.GetScaleFactorForMonitor.argtypes = (wintypes.HMONITOR, ctypes.POINTER(ctypes.c_int))
    result = shcore.GetScaleFactorForMonitor(handle, ctypes.byref(scale))
    return scale.value if result == 0 else None


def summary(errors):
    return {"count": len(errors), "max_error_px": round(max(errors), 1)} if errors else {"count": 0}


class Fixture:
    def __init__(self, root, display, output, remote_only):
        import tkinter as tk

        self.root = root
        self.display = display
        self.output = output
        self.remote_only = remote_only
        user32.GetMessageExtraInfo.restype = wintypes.LPARAM
        self.taps = []
        self.drags = []
        self.pressed = None
        self.step = 0
        self.heading = tk.StringVar()
        root.title("Aethora phone test fixture")
        root.attributes("-topmost", True)
        tk.Label(root, textvariable=self.heading, font=("Segoe UI", 14, "bold")).pack(padx=12, pady=12)
        self.canvas = tk.Canvas(root, highlightthickness=0, bg=COLORS[0])
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.motion)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        tk.Button(root, text="Reset fixture", command=self.reset).pack(pady=10)
        root.update_idletasks()
        left, top, width, height = display.bounds
        box_width, box_height = min(760, width - 40), min(640, height - 40)
        user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
        user32.GetAncestor.restype = wintypes.HWND
        user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                        ctypes.c_int, ctypes.c_int, wintypes.UINT)
        self.window = user32.GetAncestor(root.winfo_id(), 2)
        if not user32.SetWindowPos(self.window, wintypes.HWND(-1), left + (width - box_width) // 2,
                                    top + (height - box_height) // 2, box_width, box_height, 0x0040):
            raise OSError("Could not position the test fixture on the selected display")
        self.reset()

    def title(self):
        if self.step < 32:
            return f"Tap the center crosshair ({self.step + 1}/32)"
        if self.step < 36:
            return f"Drag A to B ({self.step - 31}/4)"
        return "Fixture complete. Review your phone’s latency result."

    def position(self, fraction):
        return round(fraction[0] * self.canvas.winfo_width()), round(fraction[1] * self.canvas.winfo_height())

    def target(self, point, caption):
        x, y = point
        self.canvas.create_oval(x - 31, y - 31, x + 31, y + 31, outline="white", width=4)
        self.canvas.create_line(x - 18, y, x + 18, y, fill="white", width=3)
        self.canvas.create_line(x, y - 18, x, y + 18, fill="white", width=3)
        if caption:
            self.canvas.create_text(x, y + 55, text=caption, fill="white", font=("Segoe UI", 16, "bold"))

    def draw(self):
        self.heading.set(self.title())
        self.canvas.delete("all")
        self.canvas.configure(bg=COLORS[self.step % 2])
        if self.step < 32:
            self.target(self.position(TAP_TARGETS[self.step % len(TAP_TARGETS)]), "")
        elif self.step < 36:
            points = [self.position(fraction) for fraction in DRAG_TARGETS]
            self.canvas.create_line(*points[0], *points[1], fill="white", width=3, dash=(4, 7))
            for point, caption in zip(points, ("A", "B")):
                self.target(point, caption)

    def reset(self):
        self.taps.clear()
        self.drags.clear()
        self.step = 0
        self.pressed = None
        self.draw()
        self.save()

    def press(self, event):
        if self.remote_only and user32.GetMessageExtraInfo() != LIVE_POINTER_MARKER:
            return
        self.pressed = (event.x, event.y)
        self.moved = False

    def motion(self, event):
        if self.pressed:
            self.moved |= max(abs(event.x - self.pressed[0]), abs(event.y - self.pressed[1])) > 10

    def release(self, event):
        if self.remote_only and user32.GetMessageExtraInfo() != LIVE_POINTER_MARKER:
            return
        if self.pressed is None or self.step >= 36:
            return
        end = (event.x, event.y)

        def error(point, expected):
            return max(abs(point[0] - expected[0]), abs(point[1] - expected[1]))

        if self.step < 32:
            if self.moved:
                return
            self.taps.append(error(end, self.position(TAP_TARGETS[self.step % len(TAP_TARGETS)])))
        elif self.moved:
            self.drags.append((error(self.pressed, self.position(DRAG_TARGETS[0])),
                               error(end, self.position(DRAG_TARGETS[1]))))
        else:
            return
        self.pressed = None
        self.step += 1
        self.draw()
        self.save()

    def save(self):
        info = self.display.client_info()
        info["scale_percent"] = scale_for(self.display.handle)
        data = {"display": info, "mom_tv_tagged_events_only": self.remote_only, "tap": summary(self.taps),
                "drag_start": summary([start for start, _ in self.drags]),
                "drag_end": summary([end for _, end in self.drags])}
        temporary = self.output.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
        temporary.replace(self.output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--display", help="Name or Windows device identifier of the display")
    parser.add_argument("--report", type=Path, default=Path("dist/live-phone-mapping.json"))
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--remote-only", action="store_true", help="Count only tagged Aethora measurement input")
    args = parser.parse_args()
    attached = displays()
    if args.list:
        print(json.dumps([{**display.client_info(), "scale_percent": scale_for(display.handle),
                           "bounds": display.bounds} for display in attached], indent=2))
        return
    display = next((item for item in attached
                    if args.display in {item.name, item.device}), None) if args.display else next(
                        (item for item in attached if item.primary), None)
    if display is None:
        parser.error("Display is unavailable. Use --list to see the available displays.")
    import tkinter as tk

    args.report.parent.mkdir(parents=True, exist_ok=True)
    root = tk.Tk()
    Fixture(root, display, args.report, args.remote_only)
    root.mainloop()


if __name__ == "__main__":
    main()

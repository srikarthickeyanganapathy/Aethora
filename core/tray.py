"""Interactive Windows sign-in setup and host lifetime. Import server modules only after consent."""
import asyncio
import ctypes
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import winreg

ROOT = Path(os.environ["LOCALAPPDATA"]) / "MOM-TV"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def load_settings(root):
    try:
        settings = json.loads((root / "preferences.json").read_text())
        if type(settings.get("desktop")) is bool and type(settings.get("startup")) is bool:
            return settings
    except (OSError, ValueError, AttributeError):
        pass
    return None


def save_json(file, value):
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_suffix(".pending")
    tmp.write_text(json.dumps(value))
    tmp.replace(file)


def update_phones(root, changes):
    if not changes:
        return
    path = root / "phones.json"
    records = json.loads(path.read_text())
    for digest, (expiry, grant) in changes.items():
        record = records.get(digest)
        if record and record["expires"] == expiry and expiry > time.time():
            if grant is None:
                del records[digest]
            else:
                record["desktop"] = grant
    save_json(path, records)


def startup(enabled):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        try:
            winreg.DeleteValue(key, "MOM TV")
        except FileNotFoundError:
            pass
        if enabled:
            winreg.SetValueEx(key, "Aethora", 0, winreg.REG_SZ, '"' + sys.executable + '"')
        else:
            try:
                winreg.DeleteValue(key, "Aethora")
            except FileNotFoundError:
                pass


def apply_access(settings):
    access = "1" if settings["desktop"] else "0"
    os.environ.update(MOMTV_ALLOW_DESKTOP=access, MOMTV_LIVE_SCREEN=access)


def run(*, smoke=False):
    import tkinter as tk
    from tkinter import messagebox, ttk
    from PIL import Image
    from pystray import Icon, Menu, MenuItem

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    ctypes.set_last_error(0)
    mutex = kernel.CreateMutexW(None, False, "Local\\MOM-TV-Host" + ("-Test" if smoke else ""))
    if not mutex or ctypes.get_last_error() == 183:
        messagebox.showinfo("Aethora", "Aethora is already running. Open its icon near the clock.")
        return
    root = tk.Tk()
    root.withdraw()
    root.title("Aethora")
    root.iconbitmap(str(Path(__file__).parents[1] / "web/aethora.ico"))
    root.resizable(False, False)
    root.configure(bg="#f3f6fa")
    events = queue.Queue()
    settings = load_settings(ROOT)
    worker = None
    stop = threading.Event()
    restart = False
    pending = None
    icon = Icon("Aethora", Image.open(Path(__file__).parents[1] / "web/icon-192.png"),
                "Aethora", Menu(MenuItem("Settings and phones", lambda: events.put("settings"), default=True),
                               MenuItem("Quit Aethora", lambda: events.put("quit"))))

    def serve():
        async def host():
            import app
            task = asyncio.create_task(app.main())
            while not stop.is_set() and not task.done():
                await asyncio.sleep(.2)
            task.cancel()
            await task
        try:
            asyncio.run(host())
        except Exception as error:
            events.put(str(error) or "The Windows host could not start.")

    def start():
        nonlocal worker
        apply_access(settings)
        root.withdraw()
        worker = threading.Thread(target=serve, daemon=True)
        worker.start()

    def quit_host():
        stop.set()
        root.withdraw()

    def show():
        for child in root.winfo_children():
            child.destroy()
        body = tk.Frame(root, bg="#f3f6fa", padx=26, pady=20)
        body.pack()

        def label(text, size=11, weight="normal"):
            tk.Label(body, text=text, wraplength=430, justify="left", bg="#f3f6fa",
                     fg="#162435", font=("Segoe UI", size, weight)).pack(anchor="w", pady=5)

        label("Aethora", 22, "bold")
        label("Settings and phones" if worker else "Set up this laptop", 15, "bold")
        label("Use your phone on the same private Wi-Fi. Press Q on the TV to pair. "
              "Open the Aethora icon near the clock to change these settings.")
        access = tk.BooleanVar(value=bool(settings and settings["desktop"]))
        auto = tk.BooleanVar(value=bool(settings and settings["startup"]))
        for var, title in [(auto, "Start Aethora when I sign in to Windows"),
                           (access, "Allow Windows control for approved phones")]:
            tk.Checkbutton(body, variable=var, text=title, bg="#f3f6fa",
                           font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=5)
        label("Windows access includes viewing the display, typing, clicking and shutdown. "
              "Approve each phone separately here or when pairing on the TV.")
        rows = {}
        path = ROOT / "phones.json"
        devices = json.loads(path.read_text()) if path.exists() else {}
        active = [(k, v) for k, v in devices.items() if v["expires"] > time.time()]
        if active:
            label("Match the ID in the phone’s connection details.", 10)
            canvas = tk.Canvas(body, height=min(132, 38*len(active)), width=410, highlightthickness=0)
            scroll = ttk.Scrollbar(body, command=canvas.yview)
            canvas.configure(yscrollcommand=scroll.set)
            container = tk.Frame(canvas)
            canvas.create_window(0, 0, window=container, anchor="nw")
            for digest, record in active:
                row = tk.Frame(container)
                row.pack(fill="x", pady=3)
                tk.Label(row, text=digest[:12].upper(), font=("Consolas", 12), width=18).pack(side="left")
                choice = ttk.Combobox(row, state="readonly", values=("TV only", "Windows + TV", "Forget phone"))
                choice.current(int(record["desktop"]))
                choice.pack(side="left", ipady=3)
                rows[digest] = (record, choice)
            container.update_idletasks()
            canvas.configure(scrollregion=canvas.bbox("all"))
            line = tk.Frame(body)
            line.pack(fill="x")
            canvas.pack(in_=line, side="left")
            scroll.pack(in_=line, side="right", fill="y")

        def save():
            nonlocal settings, restart, pending
            changes = {k: (r["expires"], (False, True, None)[c.current()])
                       for k, (r, c) in rows.items() if c.current() != int(r["desktop"])}
            if any(grant is None for _, grant in changes.values()):
                if not messagebox.askyesno("Forget phones", "Remove the selected pairings? They will need a new code."):
                    return
            new = {"desktop": access.get(), "startup": auto.get()}
            try:
                startup(new["startup"])
                save_json(ROOT / "preferences.json", new)
                settings = new
                if worker:
                    pending = changes
                    restart = True
                    quit_host()
                else:
                    update_phones(ROOT, changes)
                    start()
            except OSError as error:
                messagebox.showerror("Could not save", str(error))

        tk.Button(body, text="Save and restart Aethora" if worker else "Save and start Aethora",
                  font=("Segoe UI", 12, "bold"), bg="#175bd6", fg="white", relief="flat",
                  pady=9, command=save).pack(fill="x", pady=(15, 2))
        if smoke:
            root.update_idletasks()
            return
        root.deiconify()
        root.lift()
        root.focus_force()

    def poll():
        if stop.is_set():
            if not worker or not worker.is_alive():
                root.quit()
                return
        elif not events.empty():
            event = events.get()
            if event == "settings":
                show()
            elif event == "quit":
                quit_host()
            else:
                messagebox.showerror("Aethora stopped", event)
                quit_host()
        root.after(150, poll)

    root.protocol("WM_DELETE_WINDOW", lambda: root.withdraw() if worker else quit_host())
    if smoke:
        show()
        root.destroy()
        kernel.CloseHandle(ctypes.c_void_p(mutex))
        return
    icon.run_detached()
    try:
        if settings is None:
            show()
        else:
            if settings["startup"]:
                try:
                    startup(True)
                except OSError as error:
                    messagebox.showwarning("Windows sign-in unavailable", str(error))
            start()
        poll()
        root.mainloop()
        if pending:
            update_phones(ROOT, pending)
    finally:
        icon.stop()
        root.destroy()
        kernel.CloseHandle(ctypes.c_void_p(mutex))
    if restart:
        subprocess.Popen([sys.executable], env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))

"""Dashboard loading surface and Windows notification area controls."""

from math import cos, exp, sin
import struct
from time import monotonic
import zlib
import tkinter as tk


def soft_light(master, width, height, rgb, opacity, tilt=0):
    """Build one soft RGBA spot at startup, before Pillow is installed."""
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))

    # Precompute the falloff. Each layer fades to clear before its edges.
    colors = [bytes((*rgb, round(opacity * exp(-6 * i / 1024)))) for i in range(1024)]
    colors.append(bytes(4))
    xs = [2 * x / width - 1 for x in range(width)]
    columns = [(round(1024 * x * x), tilt * x) for x in xs]
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        v = 2 * y / height - 1
        raw.extend(b"".join(
            colors[min(1024, h + round(1024 * (v + offset) ** 2))]
            for h, offset in columns
        ))
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
           + chunk(b"IDAT", zlib.compress(raw, 1)) + chunk(b"IEND", b""))
    return tk.PhotoImage(master=master, data=png, format="png")


class Splash(tk.Canvas):
    def __init__(self, window):
        super().__init__(
            window, width=560, height=320, highlightthickness=0, bg="#090a0c"
        )
        # Reuse the same soft edges for every frame, moving only canvas items.
        self.lights = [
            soft_light(self, 600, 440, (36, 51, 68), 90),
            soft_light(self, 720, 380, (188, 61, 12), 170, .22),
            soft_light(self, 420, 280, (227, 77, 19), 157, -.28),
            soft_light(self, 410, 180, (255, 145, 58), 168, .32),
        ]
        self.create_image(108, 72, image=self.lights[0])
        self.halo, self.lobe, self.core = [
            self.create_image(0, 0, image=light) for light in self.lights[1:]
        ]
        self.move_window = None
        self.drag_offset = None
        self.bind("<ButtonPress-1>", self.begin_drag)
        self.bind("<B1-Motion>", self.drag)
        self.bind("<ButtonRelease-1>", self.end_drag)
        self.bind("<Motion>", self.drag_cursor)
        self.motion_job = None
        self.bind("<Map>", self.start_motion)
        self.bind("<Unmap>", self.stop_motion)
        self.text = self.create_text(
            28, 269, anchor="sw", font=("Segoe UI", 11), fill="white", width=504
        )
        self.create_line(29, 289, 531, 289, fill="#414143", width=4, capstyle="round")
        self.fill = self.create_line(
            29, 289, 30, 289, fill="white", width=4, capstyle="round"
        )
        self.job = None
        self.position = 0

    def drag_cursor(self, event):
        cursor = "fleur" if event.y < 88 else ""
        if self.cget("cursor") != cursor:
            self.configure(cursor=cursor)

    def begin_drag(self, event):
        # Buttons are separate widgets and keep their normal click bindings.
        if event.y < 88:
            self.drag_offset = event.x, event.y
            self.grab_set()

    def drag(self, event):
        if self.drag_offset is not None:
            dx, dy = self.drag_offset
            if self.move_window:
                self.move_window(event.x - dx, event.y - dy)
            else:
                self.master.geometry(f"+{event.x_root - dx}+{event.y_root - dy}")

    def end_drag(self, event=None):
        if self.drag_offset is not None:
            self.drag_offset = None
            self.grab_release()

    def start_motion(self, event):
        if self.motion_job is None:
            self.move_lights()

    def move_lights(self):
        t = monotonic()
        x = 353 + 76 * sin(.61 * t)
        y = 121 + 29 * cos(.83 * t)
        self.coords(self.halo, x + 50, y - 9)
        self.coords(self.lobe, x + 83 * cos(1.09 * t), y + 36 * sin(.91 * t))
        self.coords(self.core, x - 47 * cos(.92 * t), y + 21 * sin(1.27 * t))
        self.motion_job = self.after(33, self.move_lights)

    def stop_motion(self, event=None):
        self.end_drag()
        if self.motion_job is not None:
            self.after_cancel(self.motion_job)
            self.motion_job = None

    def show(self, message, fraction):
        if not self.winfo_manager() or fraction < self.position:
            self.position = 0
        self.status(message, fraction)
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.tk.call("raise", self._w)

    def status(self, message, fraction):
        self.itemconfigure(self.text, text=message)
        self.target = fraction
        if self.job is None:
            self.animate()

    def animate(self):
        self.position += (self.target - self.position) * (0.48 if self.target == 1 else 0.13)
        self.coords(self.fill, 29, 289, 29 + 502 * self.position, 289)
        self.job = (
            self.after(25, self.animate)
            if abs(self.target - self.position) > 0.001
            else None
        )

    def hide(self):
        self.stop_motion()
        if self.job is not None:
            self.after_cancel(self.job)
            self.job = None
        self.place_forget()

"""Dashboard loading surface and Windows notification area controls."""

from math import exp, sin
import tkinter as tk


class Splash(tk.Canvas):
    def __init__(self, window):
        super().__init__(
            window, width=560, height=320, highlightthickness=0, bg="#090a0c"
        )
        # Draw once using Tk so first launch works before Pillow is installed.
        glow = tk.PhotoImage(width=560, height=320)
        rows = []
        for y in range(320):
            row = []
            for x in range(560):
                band = y - 122 + 44 * sin(x / 101 - 2)
                a = exp(-(((x - 403) / 156) ** 2) - (band / 74) ** 2)
                b = exp(-(((x - 362) / 110) ** 2) - ((band - 10) / 34) ** 2)
                c = exp(-(((x - 128) / 145) ** 2) - ((y - 77) / 112) ** 2)
                row.append(
                    "#%02x%02x%02x"
                    % (
                        round(9 + 120 * a + 92 * b + 10 * c),
                        round(10 + 42 * a + 57 * b + 15 * c),
                        round(12 + 13 * a + 18 * b + 21 * c),
                    )
                )
            rows.append("{" + " ".join(row) + "}")
        glow.put(" ".join(rows))
        self.glow = glow
        self.create_image(0, 0, anchor="nw", image=glow)
        self.text = self.create_text(
            28, 269, anchor="sw", font=("Segoe UI", 11), fill="white", width=504
        )
        self.create_line(29, 289, 531, 289, fill="#414143", width=4, capstyle="round")
        self.fill = self.create_line(
            29, 289, 30, 289, fill="white", width=4, capstyle="round"
        )
        self.job = None
        self.position = 0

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
        if self.job is not None:
            self.after_cancel(self.job)
            self.job = None
        self.place_forget()

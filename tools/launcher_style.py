"""Colors, fonts and controls for the launcher, after the look of early 80s game boxes."""
import tkinter as tk
from tkinter import font, ttk

RED = "#ee1111"
ORANGE = "#ff7a2f"
PINK = "#ff8fc8"
HOT_PINK = "#ff2f6e"
WHITE = "#ffffff"
NAVY = "#1c1446"
DEEP = "#120c30"        # Behind controls.
INDIGO = "#34287a"      # Faint lines.
CYAN = "#7fe0ee"
TEAL = "#2f9fb8"
YELLOW = "#f2dc3c"
MUTED = "#a9a3d6"       # Descriptions.
GREEN = "#6fe39a"

STRIPES = (WHITE, ORANGE, HOT_PINK)     # The frame round the box's picture, from outside in.


class Fonts:
    """Made once the window exists.  Bahnschrift comes with Windows 10 and later."""

    def __init__(self):
        family = "Bahnschrift" if "Bahnschrift" in font.families() else "Segoe UI"
        self.small = (family, 10)
        self.body = (family, 11)
        self.label = (family, 12, "bold")
        self.heading = (family, 13, "bold")
        self.title = (family, 26, "bold")
        self.play = (family, 20, "bold")


def style_lists(window, fonts):
    """Dark drop-down lists.  The theme is needed because Windows' own one ignores colors."""
    style = ttk.Style(window)
    style.theme_use("clam")
    style.configure("Box.TCombobox", fieldbackground=DEEP, background=DEEP, foreground=WHITE,
                    arrowcolor=CYAN, bordercolor=TEAL, lightcolor=DEEP, darkcolor=DEEP, padding=4)
    style.map("Box.TCombobox", fieldbackground=[("readonly", DEEP)],
              foreground=[("readonly", WHITE)],
              selectbackground=[("readonly", DEEP)], selectforeground=[("readonly", WHITE)],
              bordercolor=[("focus", YELLOW)])
    for option, value in (("background", DEEP), ("foreground", WHITE), ("font", fonts.body),
                          ("selectBackground", TEAL), ("selectForeground", WHITE)):
        window.option_add(f"*TCombobox*Listbox.{option}", value)


def text(parent, words="", color=WHITE, **options):
    """A label on the parent's own background."""
    return tk.Label(parent, text=words, fg=color, bg=parent["bg"], justify="left", anchor="w",
                    **options)


def outlined_button(parent, words, command, fonts, color=CYAN, size=None, **options):
    """A button with a colored outline that fills in when selected or under the mouse.

    The outline is `.master`."""
    edge = tk.Frame(parent, bg=color)
    button = tk.Button(edge, text=words, command=command, font=size or fonts.body, fg=color,
                       bg=DEEP, activebackground=color, activeforeground=DEEP, relief="flat", bd=0,
                       padx=12, pady=3, cursor="hand2", **options)
    button.pack(padx=2, pady=2, fill="both", expand=True)
    reasons = set()

    def light(reason, on):
        (reasons.add if on else reasons.discard)(reason)
        button.config(bg=color if reasons else DEEP, fg=DEEP if reasons else color)
    for event, reason, on in (("<Enter>", "mouse", True), ("<Leave>", "mouse", False),
                              ("<FocusIn>", "focus", True), ("<FocusOut>", "focus", False)):
        button.bind(event, lambda event, reason=reason, on=on: light(reason, on))
    return button


def disc_image(lit):
    """The check mark: a small disc, dark or lit."""
    image = tk.PhotoImage(width=18, height=18)
    rings = ((8.6, CYAN), (6.8, NAVY), (5.2, HOT_PINK), (2.2, WHITE)) if lit else ((8.6, TEAL),
                                                                                  (6.8, NAVY))
    for y in range(18):
        for x in range(18):
            distance = ((x - 8.5) ** 2 + (y - 8.5) ** 2) ** 0.5
            inside = [color for radius, color in rings if distance <= radius]
            if inside:
                image.put(inside[-1], (x, y))
    return image


class DiscChecks:
    """Makes check boxes that use the discs above, and keeps the pictures alive."""

    def __init__(self, fonts):
        self.fonts = fonts
        self.off, self.on = disc_image(False), disc_image(True)

    def add(self, parent, words, variable):
        background = parent["bg"]
        check = tk.Checkbutton(parent, text="  " + words, variable=variable, image=self.off,
                              selectimage=self.on, compound="left", indicatoron=False,
                              font=self.fonts.label, fg=WHITE, bg=background,
                              selectcolor=background,
                              activebackground=background, activeforeground=YELLOW, relief="flat",
                              offrelief="flat", overrelief="flat", bd=0, anchor="w", cursor="hand2",
                              highlightthickness=1, highlightbackground=background,
                              highlightcolor=YELLOW)
        check.bind("<FocusIn>", lambda event: check.config(fg=YELLOW))
        check.bind("<FocusOut>", lambda event: check.config(fg=WHITE))
        return check


def rounded(canvas, left, top, right, bottom, radius, color):
    """A filled rectangle with round corners."""
    corners = []
    for x, y, dx, dy in ((left, top, 1, 1), (right, top, -1, 1),
                         (right, bottom, -1, -1), (left, bottom, 1, -1)):
        along, down = (x + dx * radius, y), (x, y + dy * radius)
        corners += [down, down, (x, y), along, along] if dx == dy else [along, along, (x, y),
                                                                        down, down]
    canvas.create_polygon(corners, smooth=True, fill=color)

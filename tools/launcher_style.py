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
    outline = tk.Frame(parent, bg=color)
    button = tk.Button(outline, text=words, command=command, font=size or fonts.body, fg=color,
                       bg=DEEP, activebackground=color, activeforeground=DEEP, relief="flat", bd=0,
                       padx=12, pady=3, cursor="hand2", **options)
    button.pack(padx=2, pady=2, fill="both", expand=True)
    reasons = set()         # Why it is filled in now: "mouse", "focus" or both.

    def fill_in(reason, starts):
        if starts:
            reasons.add(reason)
        else:
            reasons.discard(reason)
        button.config(bg=color if reasons else DEEP, fg=DEEP if reasons else color)
    for event_name, reason, starts in (("<Enter>", "mouse", True),
                                       ("<Leave>", "mouse", False),
                                       ("<FocusIn>", "focus", True),
                                       ("<FocusOut>", "focus", False)):
        button.bind(event_name,
                    lambda event, reason=reason, starts=starts: fill_in(reason, starts))
    return button


CHECK_SIZE = 18                         # Pixels, across and down.
UNTICKED = ((8.6, TEAL), (6.8, NAVY))   # (radius, color) of each ring, from outside in.
TICKED = ((8.6, CYAN), (6.8, NAVY), (5.2, HOT_PINK), (2.2, WHITE))


def disc_image(rings):
    """The mark of a check box: a small disc made of these rings."""
    image = tk.PhotoImage(width=CHECK_SIZE, height=CHECK_SIZE)
    center = (CHECK_SIZE - 1) / 2
    for y in range(CHECK_SIZE):
        for x in range(CHECK_SIZE):
            distance = ((x - center) ** 2 + (y - center) ** 2) ** 0.5
            inside = [color for radius, color in rings if distance <= radius]
            if inside:
                image.put(inside[-1], (x, y))       # The smallest ring it is inside.
    return image


class DiscChecks:
    """Makes check boxes that use the discs above, and keeps the pictures alive."""

    def __init__(self, fonts):
        self.fonts = fonts
        self.off, self.on = disc_image(UNTICKED), disc_image(TICKED)

    def add(self, parent, words, variable):
        """A new check box that shows and sets a BooleanVar."""
        background = parent["bg"]
        check = tk.Checkbutton(parent, text="  " + words, variable=variable, image=self.off,
                              selectimage=self.on, compound="left", indicatoron=False,
                              font=self.fonts.label, fg=WHITE, bg=background,
                              selectcolor=background, activebackground=background,
                              activeforeground=YELLOW, relief="flat", offrelief="flat",
                              overrelief="flat", bd=0, anchor="w", cursor="hand2",
                              highlightthickness=1, highlightbackground=background,
                              highlightcolor=YELLOW)
        check.bind("<FocusIn>", lambda event: check.config(fg=YELLOW))
        check.bind("<FocusOut>", lambda event: check.config(fg=WHITE))
        return check


def rounded(canvas, left, top, right, bottom, radius, color):
    """A filled rectangle with round corners.

    Tk rounds a smooth polygon at every point, except where a point is given twice.  So each corner
    is one point between two doubled ones, and the sides between the corners stay straight."""
    points = []
    # Clockwise from the top left.  inward is the way from a corner into the rectangle.
    for x, y, inward_x, inward_y in ((left, top, 1, 1), (right, top, -1, 1),
                                     (right, bottom, -1, -1), (left, bottom, 1, -1)):
        across, down = (x + inward_x * radius, y), (x, y + inward_y * radius)
        # Going round, two corners are reached along their upright side and two along the other.
        first, last = (down, across) if inward_x == inward_y else (across, down)
        points += [first, first, (x, y), last, last]
    canvas.create_polygon(points, smooth=True, fill=color)

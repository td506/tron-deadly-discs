"""Use the launcher with a controller or the arrow keys: move about, tick, change page, play.

The controller counts only while the launcher is the active window, so the game never shares it.
"""
import time
import tkinter as tk
from tkinter import ttk

import right_stick

POLL = 40               # Milliseconds.
PUSH = 0.6              # How far the left stick counts as a direction.
REPEAT_AFTER, REPEAT_EVERY = 0.40, 0.14         # Seconds, while a direction is held.
SAME_PRESS = 0.15

BUTTONS = {0x0001: "up", 0x0002: "down", 0x0004: "left", 0x0008: "right", 0x0010: "start",
           0x0100: "previous", 0x0200: "next", 0x1000: "pick", 0x2000: "back"}
STEPS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


def pressed():
    """Names of the buttons and directions held now."""
    pad = right_stick.read_pad()
    if pad is None:
        return set()
    held = {name for bit, name in BUTTONS.items() if pad.wButtons & bit}
    x, y = pad.sThumbLX / 32767, pad.sThumbLY / 32767
    if max(abs(x), abs(y)) > PUSH:
        held.add(("right" if x > 0 else "left") if abs(x) > abs(y) else "up" if y > 0 else "down")
    return held


class PadControls:
    """Calls actions["start" | "previous" | "next" | "back"]; moving and picking are done here."""

    def __init__(self, window, actions, read=pressed):
        self.window, self.actions, self.read = window, actions, read
        self.held = None                # None: wait until everything is let go.
        self.repeat_at = 0
        self.last = None, False, 0      # What was done last, whether by a key, and when.
        self.bind_keys()
        self.poll()

    def bind_keys(self):
        """Arrow keys and Enter do the same; some handhelds send those for the D-pad and A."""
        def key(name):
            def run(event):
                self.do(name, by_key=True)
                return "break"          # Or a list would also change its choice.
            return run
        for keysym, name in (("Up", "up"), ("Down", "down"), ("Left", "left"), ("Right", "right"),
                             ("Return", "pick")):
            self.window.bind(f"<{keysym}>", key(name))
            self.window.bind_class("TCombobox", f"<{keysym}>", key(name))

    def active(self):
        """False while another window, such as the game, has the keyboard."""
        return bool(str(self.window.tk.call("focus")))

    def poll(self):
        held = self.read()
        if not self.active():
            self.held = None
        elif self.held is None:
            self.held = None if held else set()
        else:
            new = held - self.held
            if new:
                self.repeat_at = time.monotonic() + REPEAT_AFTER
            elif time.monotonic() >= self.repeat_at:
                new = held & STEPS.keys()
                self.repeat_at = time.monotonic() + REPEAT_EVERY
            self.held = held
            for name in sorted(new):
                self.do(name)
        self.window.after(POLL, self.poll)

    def do(self, name, by_key=False):
        """Once, even if a handheld sends one press both as a key and as a button."""
        before, was_key, when = self.last
        self.last = name, by_key, time.monotonic()
        if name == before and by_key != was_key and time.monotonic() - when < SAME_PRESS:
            return
        if name in STEPS:
            self.move(*STEPS[name])
        elif name == "pick":
            self.pick()
        else:
            self.actions[name]()

    def controls(self):
        """Every control that can be seen now, from top to bottom."""
        found, look = [], [self.window]
        while look:
            widget = look.pop()
            look += widget.winfo_children()
            if (isinstance(widget, (tk.Button, tk.Checkbutton, ttk.Combobox))
                    and widget.winfo_viewable()):
                found.append(widget)
        return sorted(found, key=lambda widget: (widget.winfo_rooty(), widget.winfo_rootx()))

    def current(self, controls):
        path = str(self.window.tk.call("focus", "-lastfor", "."))
        return next((widget for widget in controls if str(widget) == path), None)

    def on_page(self):
        """The controls of the page that is shown."""
        page = str(self.window.pages[self.window.page]) + "."
        return [widget for widget in self.controls() if str(widget).startswith(page)]

    def move(self, dx, dy):
        """One step.  From top to bottom there are the tabs with Exit, the page, and Play."""
        window, page = self.window, self.on_page()
        tab, tabs = window.tabs[window.page], list(window.tabs.values())
        here = self.current(self.controls())
        if here in tabs or here is window.leave:
            if dy > 0:
                page[0].focus_set()
            elif here is window.leave:
                if dx < 0:
                    tab.focus_set()
            elif dx > 0 and tab is tabs[-1]:
                window.leave.focus_set()
            elif dx and not (dx < 0 and tab is tabs[0]):
                window.turn_page(dx)
        elif here is None:
            window.play.focus_set()
        else:
            target = nearest(here, page, dx, dy)
            if target is None and here in page and dy:
                target = tab if dy < 0 else window.play
            if target is not None:
                target.focus_set()

    def pick(self):
        widget = self.current(self.controls())
        if isinstance(widget, ttk.Combobox):    # The next choice, round to the first again.
            widget.current((widget.current() + 1) % len(widget["values"]))
        elif widget is not None:
            widget.invoke()


def nearest(here, controls, dx, dy):
    """The closest control that way, preferring those in line with this one, or None."""
    left, top, right, bottom = box(here)
    best = None
    for widget in controls:
        l, t, r, b = box(widget)
        if dy:
            ahead = dy * (t + b - top - bottom) / 2
            gap, shift = max(l - right, left - r, 0), l - left
        else:
            ahead = dx * (l + r - left - right) / 2 if l >= right or r <= left else 0
            gap, shift = max(t - bottom, top - b, 0), t - top
        cost = ahead + 3 * gap + 0.3 * abs(shift)
        if ahead > 0 and (best is None or cost < best[0]):
            best = cost, widget
    return best and best[1]


def box(widget):
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    return x, y, x + widget.winfo_width(), y + widget.winfo_height()

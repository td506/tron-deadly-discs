"""Use the launcher with a controller: move between its controls, tick them, change page, play.

Only while the launcher is the active window, so the game never shares its buttons.
"""
import time
import tkinter as tk
from tkinter import ttk

import right_stick

POLL = 40               # Milliseconds.
PUSH = 0.6              # How far the left stick counts as a direction.
REPEAT_AFTER, REPEAT_EVERY = 0.40, 0.14         # Seconds, while a direction is held.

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

    def __init__(self, window, actions, skip, read=pressed):
        """skip: controls that moving passes over."""
        self.window, self.actions, self.skip, self.read = window, actions, skip, read
        self.held = None                # None: wait until everything is let go.
        self.repeat_at = 0
        self.poll()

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

    def do(self, name):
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
                    and widget.winfo_viewable() and widget not in self.skip):
                found.append(widget)
        return sorted(found, key=lambda widget: (widget.winfo_rooty(), widget.winfo_rootx()))

    def current(self, controls):
        path = str(self.window.tk.call("focus", "-lastfor", "."))
        return next((widget for widget in controls if str(widget) == path), None)

    def move(self, dx, dy):
        """To the nearest control that way, preferring those in line with this one."""
        controls = self.controls()
        here = self.current(controls)
        if here is None:
            self.focus_first()
            return
        left, top, right, bottom = box(here)

        def cost(widget):
            l, t, r, b = box(widget)
            if dy:
                ahead = dy * (t + b - top - bottom) / 2
                gap, shift = max(l - right, left - r, 0), l - left
            else:
                ahead = dx * (l + r - left - right) / 2 if l >= right or r <= left else 0
                gap, shift = max(t - bottom, top - b, 0), t - top
            return (ahead + 3 * gap + 0.3 * abs(shift)) if ahead > 0 else None

        costs = [(cost(widget), n) for n, widget in enumerate(controls) if widget is not here]
        costs = [item for item in costs if item[0] is not None]
        if costs:
            controls[min(costs)[1]].focus_set()

    def focus_first(self):
        controls = self.controls()
        if controls:
            controls[0].focus_set()

    def pick(self):
        widget = self.current(self.controls())
        if isinstance(widget, ttk.Combobox):    # The next choice, round to the first again.
            widget.current((widget.current() + 1) % len(widget["values"]))
        elif widget is not None:
            widget.invoke()


def box(widget):
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    return x, y, x + widget.winfo_width(), y + widget.winfo_height()

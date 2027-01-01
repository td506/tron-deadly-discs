"""Use the launcher with a controller or the arrow keys: move about, tick, change page, play.

The controller counts only while the launcher is the active window, so the game never shares it.
"""
import time
import tkinter as tk
from tkinter import ttk

import right_stick

POLL = 40               # Milliseconds between looks at the controller.
PUSH = 0.6              # How far the left stick must go to count: 1 is all the way.
REPEAT_AFTER = 0.40     # Seconds a direction is held before it repeats,
REPEAT_EVERY = 0.14     # and between repeats.
SAME_PRESS = 0.15       # Seconds within which a key and a button are one press.

BUTTONS = {             # XInput's bit for each button -> what it does here.
    0x0001: "up",
    0x0002: "down",
    0x0004: "left",
    0x0008: "right",
    0x0010: "start",
    0x0100: "previous",     # LB
    0x0200: "next",         # RB
    0x1000: "pick",         # A
    0x2000: "back",         # B
}
STEPS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}       # (x, y), y down.


def pressed():
    """Names of the buttons and directions held now."""
    pad = right_stick.read_pad()
    if pad is None:
        return set()
    held = {name for bit, name in BUTTONS.items() if pad.wButtons & bit}
    x, y = pad.sThumbLX / right_stick.STICK_MAX, pad.sThumbLY / right_stick.STICK_MAX
    if max(abs(x), abs(y)) > PUSH:
        if abs(x) > abs(y):
            held.add("right" if x > 0 else "left")
        else:
            held.add("up" if y > 0 else "down")
    return held


class PadControls:
    """Calls actions["start" | "previous" | "next" | "back"]; moving and picking are done here."""

    def __init__(self, window, actions, read=pressed):
        self.window, self.actions, self.read = window, actions, read
        self.held = None                # None: wait until everything is let go.
        self.repeat_at = 0
        self.last = None, False, 0      # The last thing done, whether by a key, and when.
        self.bind_keys()
        self.poll()

    def bind_keys(self):
        """Arrow keys and Enter do the same; some handhelds send those for the D-pad and A."""
        def handler(name):
            def handle(event):
                self.do(name, by_key=True)
                return "break"          # Or a list would also change its choice.
            return handle
        for key, name in (("Up", "up"), ("Down", "down"), ("Left", "left"), ("Right", "right"),
                          ("Return", "pick")):
            self.window.bind(f"<{key}>", handler(name))
            self.window.bind_class("TCombobox", f"<{key}>", handler(name))

    def active(self):
        """False while another window, such as the game, has the keyboard."""
        return bool(str(self.window.tk.call("focus")))

    def poll(self):
        """Do what was newly pressed, and repeat a direction that stays held."""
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
        """Carry out one press.

        A handheld can send the same press both as a key and as a button; the second is ignored."""
        now = time.monotonic()
        last_name, last_by_key, last_time = self.last
        self.last = name, by_key, now
        if name == last_name and by_key != last_by_key and now - last_time < SAME_PRESS:
            return
        if name in STEPS:
            self.move(*STEPS[name])
        elif name == "pick":
            self.pick()
        else:
            self.actions[name]()

    def controls(self):
        """Every control that can be seen now, from top to bottom."""
        found, to_visit = [], [self.window]
        while to_visit:
            widget = to_visit.pop()
            to_visit += widget.winfo_children()
            if (isinstance(widget, (tk.Button, tk.Checkbutton, ttk.Combobox))
                    and widget.winfo_viewable()):
                found.append(widget)
        return sorted(found, key=lambda widget: (widget.winfo_rooty(), widget.winfo_rootx()))

    def current(self, controls):
        """The one of these controls that is selected, or None."""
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
        """Press the selected button, tick the box, or go to a list's next choice."""
        widget = self.current(self.controls())
        if isinstance(widget, ttk.Combobox):    # After the last choice comes the first.
            widget.current((widget.current() + 1) % len(widget["values"]))
        elif widget is not None:
            widget.invoke()


def nearest(here, controls, dx, dy):
    """The closest control that way, preferring those in line with this one, or None."""
    from_left, from_top, from_right, from_bottom = edges(here)
    best, lowest_cost = None, None
    for widget in controls:
        left, top, right, bottom = edges(widget)
        # ahead: how far it is that way, from middle to middle.  aside: how far it is out of line,
        # which is 0 if the two overlap.  shift: how far their left or top edges are apart.
        if dy:
            ahead = dy * (top + bottom - from_top - from_bottom) / 2
            aside = max(left - from_right, from_left - right, 0)
            shift = abs(left - from_left)
        else:
            beside = left >= from_right or right <= from_left
            ahead = dx * (left + right - from_left - from_right) / 2 if beside else 0
            aside = max(top - from_bottom, from_top - bottom, 0)
            shift = abs(top - from_top)
        cost = ahead + 3 * aside + 0.3 * shift
        if ahead > 0 and (best is None or cost < lowest_cost):
            best, lowest_cost = widget, cost
    return best


def edges(widget):
    """Its (left, top, right, bottom) on the screen."""
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    return x, y, x + widget.winfo_width(), y + widget.winfo_height()

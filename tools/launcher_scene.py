"""The launcher's moving picture: the game's own 1981 sprites on a grid.

The sprites are read from the player's ROM each time, so none are kept in this repo.  Without a ROM
the grid and title are still drawn.
"""
import math
import random
import tkinter as tk

from launcher_style import CYAN, DEEP, HOT_PINK, INDIGO, NAVY, PINK, RED, TEAL, WHITE, YELLOW

WIDTH, HEIGHT = 936, 168
HORIZON = 62
GROUND = 152            # Where feet touch.
LOW_TOP, LOW_HEIGHT = 80, 80            # On a low screen only this band: the floor and the chase.
TICK = 70               # Milliseconds between pictures.

PICTURES = 0x518D       # MobGraphics in the ROM: 8 words for each picture.
RUN = range(0x00, 0x10, 2)              # Running, 8 steps of two pictures each.
BREAK_UP = (0x1E, 0x20, 0x22)
DISC = 0x29
RECOG_HALF, RECOG_DOME, RECOG_EYE = 0x30, 0x32, 0x34

TRON_COLORS = "#ff5a2a", YELLOW         # Tron and his disc,
RECOLORED = CYAN, "#4a7bff"             # and with the recolor mod.
ENEMIES = "#5f8bff", "#c58cff", "#4fd39a"


class Sprites:
    """Pictures out of the ROM as Tk images, made when first asked for."""

    def __init__(self, rom):
        self.rom = rom
        self.images = {}

    def rows(self, picture, count):
        """Bitmap rows of `count` pictures, one under the other."""
        start = (PICTURES - 0x5000 + 8 * picture) * 2
        return self.rom[start + 1:start + 16 * count:2]     # The low byte of each word.

    def get(self, picture, count, color, across, down, mirror=False, without=()):
        """An image with each bitmap pixel drawn across x down; `without` lists rows to skip."""
        key = picture, count, color, across, down, mirror, without
        if key not in self.images:
            rows = self.rows(picture, count)
            image = tk.PhotoImage(width=8 * across, height=len(rows) * down)
            for y, row in enumerate(rows):
                for x in range(8):
                    if y not in without and row >> (x if mirror else 7 - x) & 1:
                        image.put(color, (x * across, y * down, (x + 1) * across, (y + 1) * down))
            self.images[key] = image
        return self.images[key]


class Scene(tk.Canvas):
    """Tron chases a warrior past the Recognizer, throws, and catches his disc again."""

    def __init__(self, parent, fonts, recolored, open_gap, low=False):
        """low shows less of it.  recolored and open_gap tell whether those mods are
        on, so that the picture matches."""
        super().__init__(parent, width=WIDTH, height=LOW_HEIGHT if low else HEIGHT, bg=NAVY,
                         highlightthickness=0)
        if low:
            self.config(scrollregion=(0, LOW_TOP, WIDTH, LOW_TOP + LOW_HEIGHT))
            self.yview_moveto(0)
        self.low = low
        self.recolored, self.open_gap = recolored, open_gap
        self.sprites = None
        self.time = 0
        self.start_chase()
        self.draw_background()
        self.draw_title(fonts)

    def load(self, rom):
        """Use this ROM's sprites, or none if it is None."""
        first = self.sprites is None
        self.sprites = Sprites(rom) if rom else None
        self.delete("sprite")
        if first and rom:
            self.animate()

    # --- What stays still ---

    def draw_background(self):
        for radius in (150, 141, 118, 112, 88, 70, 64):     # A big disc, cut off by the edge.
            self.create_oval(700 - radius * 1.5, 40 - radius, 700 + radius * 1.5, 40 + radius,
                             outline=INDIGO, width=2)
        self.create_rectangle(0, HORIZON, WIDTH, HEIGHT, fill=DEEP, outline="")
        self.create_polygon(0, HORIZON, 210, HORIZON, 60, HEIGHT, 0, HEIGHT, fill="#5a1030")
        middle = WIDTH * 0.45
        for n in range(-14, 22):
            top = middle + n * 34
            bottom = middle + n * 110
            self.create_line(top, HORIZON, bottom, HEIGHT, fill=YELLOW if top < 210 else TEAL)
        for n in range(8):
            y = HORIZON + (HEIGHT - HORIZON) * (n / 7) ** 1.7
            self.create_line(0, y, 210 - 150 * (y - HORIZON) / (HEIGHT - HORIZON), y, fill=YELLOW)
            self.create_line(210 - 150 * (y - HORIZON) / (HEIGHT - HORIZON), y, WIDTH, y, fill=TEAL)
        self.create_line(0, HORIZON, WIDTH, HORIZON, fill=CYAN, width=2)

    def draw_title(self, fonts):
        """TRON in three nested lines, then the rest of the name."""
        letters = {
            "T": [[(0, 0), (40, 0)], [(20, 0), (20, 34)]],
            "R": [[(0, 34), (0, 0), (38, 0), (38, 18), (12, 18)], [(22, 18), (38, 34)]],
            "O": [[(0, 0), (38, 0), (38, 34), (0, 34), (0, 0), (38, 0)]],
            "N": [[(0, 34), (0, 0), (38, 34), (38, 0)]],
        }
        for width, color in ((15, HOT_PINK), (10, NAVY), (4, WHITE)):
            for n, letter in enumerate("TRON"):
                for stroke in letters[letter]:
                    points = [(24 + n * 60 + x, 16 + y) for x, y in stroke]
                    self.create_line(points, fill=color, width=width, capstyle="projecting",
                                     joinstyle="miter")
        self.create_text(272, 34, text="DEADLY DISCS", font=fonts.title, fill=CYAN, anchor="w")

    # --- What moves ---

    def start_chase(self):
        self.tron_x = -60
        self.enemy_x = 130
        self.enemy_color = random.choice(ENEMIES)
        self.hit_at = None              # When the disc reached the warrior.
        self.disc_x = None              # None while Tron holds it.
        self.throw_x = random.randint(160, 420)
        self.thrown = False

    def animate(self):
        """One step.  Nothing moves while the window is minimized."""
        if self.sprites is None:
            return
        if self.winfo_viewable():
            self.time += 1
            self.move()
            self.delete("sprite")
            if not self.low:
                self.draw_recognizer()
            self.draw_chase()
        self.after(TICK, self.animate)

    def move(self):
        self.tron_x += 6
        self.enemy_x += 6
        if not self.thrown and self.tron_x >= self.throw_x:
            self.thrown, self.disc_x = True, self.tron_x + 40
        elif self.disc_x is not None and self.hit_at is None:
            self.disc_x += 18
            if self.disc_x >= self.enemy_x:
                self.hit_at = self.time
        elif self.disc_x is not None:
            self.disc_x -= 12
            if self.disc_x <= self.tron_x + 30:
                self.disc_x = None
        if self.tron_x > WIDTH + 40:
            self.start_chase()

    def place(self, x, y, image, anchor="nw"):
        self.create_image(x, y, image=image, anchor=anchor, tags="sprite")

    def draw_chase(self):
        tron, disc = RECOLORED if self.recolored() else TRON_COLORS
        step = RUN[self.time % len(RUN)]
        self.place(self.tron_x, GROUND, self.sprites.get(step, 2, tron, 6, 3), "sw")
        if self.hit_at is None:
            step = RUN[(self.time + 3) % len(RUN)]
            image = self.sprites.get(step, 2, self.enemy_color, 6, 3)
            self.place(self.enemy_x, GROUND, image, "sw")
        else:
            stage = (self.time - self.hit_at) // 3
            if stage < len(BREAK_UP):
                image = self.sprites.get(BREAK_UP[stage], 2, self.enemy_color, 6, 3)
                self.place(self.enemy_x - 6 * (self.time - self.hit_at), GROUND, image, "sw")
        x = self.tron_x + 22 if self.disc_x is None else self.disc_x
        self.place(x, GROUND - 34, self.sprites.get(DISC, 1, disc, 6, 6))

    def draw_recognizer(self):
        """Its parts sit where the game puts them; one game pixel is 4 here."""
        x, y = 740, 14 + round(5 * math.sin(self.time / 14))
        halves = [(0, False), (60, True)]
        for dx, mirror in halves:
            self.place(x + dx, y, self.sprites.get(RECOG_HALF, 2, RED, 8, 8, mirror))
        flap = self.time // 5 % 2
        without = (2, 3) if self.open_gap() else ()
        self.place(x + 28, y + 4, self.sprites.get(RECOG_DOME + flap, 1, "#3fd07a", 8, 2, False,
                                                    without))
        open_eye = self.time % 120 > 80
        eye = self.sprites.get(RECOG_EYE + self.time // 7 % 4, 1, WHITE if open_eye else PINK, 4, 4)
        self.place(x + 44, y, eye)

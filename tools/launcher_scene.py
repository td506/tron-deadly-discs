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

# Where the sprites are in the ROM.  MobGraphics has 8 words for each picture, one for each row, and
# the other names are the numbers of pictures there.
ROM_START = 0x5000
MOB_GRAPHICS = 0x518D
ROWS = 8
RUN = range(0x00, 0x10, 2)              # Running: 8 steps of two pictures each.
BREAK_UP = (0x1E, 0x20, 0x22)           # Derezzing: 3 steps of two pictures each.
DISC = 0x29
RECOG_HALF, RECOG_DOME, RECOG_EYE = 0x30, 0x32, 0x34

TRON_COLORS = "#ff5a2a", YELLOW         # Tron and his disc,
RECOLORED = CYAN, "#4a7bff"             # and with the recolor mod.
ENEMIES = "#5f8bff", "#c58cff", "#4fd39a"

# The red corner on the left: its right edge runs from CORNER_TOP at the horizon to CORNER_BOTTOM.
CORNER_TOP, CORNER_BOTTOM = 210, 60


class Sprites:
    """Pictures out of the ROM as Tk images, made when first asked for."""

    def __init__(self, rom):
        self.rom = rom
        self.images = {}

    def rows(self, picture, count):
        """Bitmap rows of `count` pictures, one under the other."""
        start = 2 * (MOB_GRAPHICS - ROM_START + ROWS * picture)     # Two bytes to a word.
        return self.rom[start + 1:start + 2 * ROWS * count:2]       # The low byte of each.

    def get(self, picture, count, color, across, down, mirror=False, without=()):
        """`count` pictures, one under the other, as an image.

        across and down are the size of a bitmap pixel, and `without` lists rows to leave out."""
        key = picture, count, color, across, down, mirror, without
        if key not in self.images:
            rows = self.rows(picture, count)
            image = tk.PhotoImage(width=8 * across, height=len(rows) * down)
            for y, row in enumerate(rows):
                if y in without:
                    continue
                for x in range(8):
                    bit = x if mirror else 7 - x        # The highest bit is the leftmost pixel.
                    if row >> bit & 1:
                        image.put(color, (x * across, y * down, (x + 1) * across, (y + 1) * down))
            self.images[key] = image
        return self.images[key]


class Scene(tk.Canvas):
    """Tron chases a warrior past the Recognizer, throws, and catches his disc again."""

    def __init__(self, parent, fonts, recolored, open_gap, low=False):
        """recolored and open_gap are functions that tell whether those mods are on, so that the
        picture matches.  low shows only the part that fits a low screen."""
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
        """A faint disc, and the floor: a grid that runs to the horizon, with a red corner."""
        for radius in (150, 141, 118, 112, 88, 70, 64):     # A big disc, cut off by the edge.
            self.create_oval(700 - radius * 1.5, 40 - radius, 700 + radius * 1.5, 40 + radius,
                             outline=INDIGO, width=2)
        self.create_rectangle(0, HORIZON, WIDTH, HEIGHT, fill=DEEP, outline="")
        self.create_polygon(0, HORIZON, CORNER_TOP, HORIZON, CORNER_BOTTOM, HEIGHT, 0, HEIGHT,
                            fill="#5a1030")
        middle = WIDTH * 0.45
        for column in range(-14, 22):       # Lines that meet in the distance.
            top = middle + column * 34
            bottom = middle + column * 110
            color = YELLOW if top < CORNER_TOP else TEAL
            self.create_line(top, HORIZON, bottom, HEIGHT, fill=color)
        for row in range(8):                # Lines across, closer together toward the horizon.
            y = HORIZON + (HEIGHT - HORIZON) * (row / 7) ** 1.7
            share = (y - HORIZON) / (HEIGHT - HORIZON)
            edge = CORNER_TOP - (CORNER_TOP - CORNER_BOTTOM) * share
            self.create_line(0, y, edge, y, fill=YELLOW)
            self.create_line(edge, y, WIDTH, y, fill=TEAL)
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
            for index, letter in enumerate("TRON"):
                left = 24 + 60 * index
                for stroke in letters[letter]:
                    points = [(left + x, 16 + y) for x, y in stroke]
                    self.create_line(points, fill=color, width=width, capstyle="projecting",
                                     joinstyle="miter")
        self.create_text(272, 34, text="DEADLY DISCS", font=fonts.title, fill=CYAN, anchor="w")

    # --- What moves ---

    def start_chase(self):
        """Put Tron and a warrior at the left, with the disc in Tron's hand."""
        self.tron_x = -60
        self.enemy_x = 130
        self.enemy_color = random.choice(ENEMIES)
        self.hit_at = None              # The step at which the disc reached the warrior.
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
        """Both run on; the disc flies to the warrior and comes back."""
        self.tron_x += 6
        self.enemy_x += 6
        if not self.thrown and self.tron_x >= self.throw_x:
            self.thrown, self.disc_x = True, self.tron_x + 40
        elif self.disc_x is not None and self.hit_at is None:       # On its way there,
            self.disc_x += 18
            if self.disc_x >= self.enemy_x:
                self.hit_at = self.time
        elif self.disc_x is not None:                               # and on its way back.
            self.disc_x -= 12
            if self.disc_x <= self.tron_x + 30:
                self.disc_x = None
        if self.tron_x > WIDTH + 40:
            self.start_chase()

    def place(self, x, y, image, anchor="nw"):
        self.create_image(x, y, image=image, anchor=anchor, tags="sprite")

    def draw_chase(self):
        """Tron, the warrior (running, then breaking up where he was hit) and the disc."""
        tron, disc = RECOLORED if self.recolored() else TRON_COLORS
        step = RUN[self.time % len(RUN)]
        self.place(self.tron_x, GROUND, self.sprites.get(step, 2, tron, 6, 3), "sw")
        if self.hit_at is None:
            step = RUN[(self.time + 3) % len(RUN)]
            image = self.sprites.get(step, 2, self.enemy_color, 6, 3)
            self.place(self.enemy_x, GROUND, image, "sw")
        else:
            since_hit = self.time - self.hit_at
            stage = since_hit // 3
            if stage < len(BREAK_UP):
                image = self.sprites.get(BREAK_UP[stage], 2, self.enemy_color, 6, 3)
                self.place(self.enemy_x - 6 * since_hit, GROUND, image, "sw")
        disc_x = self.tron_x + 22 if self.disc_x is None else self.disc_x
        self.place(disc_x, GROUND - 34, self.sprites.get(DISC, 1, disc, 6, 6))

    def draw_recognizer(self):
        """Its parts sit where the game puts them; one game pixel is 4 here."""
        x, y = 740, 14 + round(5 * math.sin(self.time / 14))
        for offset, mirror in ((0, False), (60, True)):
            self.place(x + offset, y, self.sprites.get(RECOG_HALF, 2, RED, 8, 8, mirror))

        flap = self.time // 5 % 2       # The dome has two pictures, which take turns.
        flap_rows = (2, 3) if self.open_gap() else ()       # What the open-gap mod takes away.
        dome = self.sprites.get(RECOG_DOME + flap, 1, "#3fd07a", 8, 2, without=flap_rows)
        self.place(x + 28, y + 4, dome)

        eye_picture = RECOG_EYE + self.time // 7 % 4
        eye_open = self.time % 120 > 80                     # White: the time to hit it.
        eye = self.sprites.get(eye_picture, 1, WHITE if eye_open else PINK, 4, 4)
        self.place(x + 44, y, eye)

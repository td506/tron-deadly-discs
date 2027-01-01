"""The TRON Deadly Discs launcher window: pick mods, look and controller, check the files it
needs, then Play.  Choices are saved to tron_settings.ini; tron_build.py does the building and
starts jzIntv.

Pictures come from the player's own files: sprites from the ROM, screenshots from the test build,
and box art from art/boxart.png if there is one.  The launcher works without any of them."""
import ctypes
import ctypes.wintypes
import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

import game_files
import game_window
import launcher_style as style
import pad
import previews
import right_stick
import tron_build as tb
import launcher_scene
from launcher_scene import Scene
from launcher_style import (DEEP, GREEN, MUTED, NAVY, ORANGE, PINK, RED, STRIPES, TEAL,
                            WHITE, YELLOW, outlined_button, text)

MOD_COLUMNS = [  # Two columns of (heading, MOD_* symbols)
    [("LOOK", ["MOD_COLORS", "MOD_RECOG_NO_SHIELD", "MOD_RECOG_BIG_EYE", "MOD_DEREZZED"]),
     ("VARIANT", ["MOD_TRONBIN_BRANCH"])],
    [("GAMEPLAY", ["MOD_TRON_SPEED", "MOD_WALL_SLIDE", "MOD_RECOG_OPEN_GAP"]),
     ("SCORING", ["MOD_START_SCORE", "MOD_POINT_TIER", "MOD_TOP_TIER", "MOD_CROSS_SCORE"])],
]
# Who made the mods that aren't this project's own: {MOD_* symbol: tag beside its name}
CREDIT_TAGS = {**dict.fromkeys(tb.HACK_CFG_MODS, "HACK.CFG"), "MOD_TRONBIN_BRANCH": "TRON.BIN"}
CREDITS = ("Thanks to the makers of the HACK.CFG and TRON.BIN mods, found online\n"
           "with no names. If one is yours, open an issue on GitHub to be credited.")
SMOOTHING_ABOUT = {
    "Off (sharp pixels)": "Square pixels, the original look.",
    "Scale2x": "Rounds off jagged diagonal edges; keeps the colours flat.",
    "Scale3x": "Like Scale2x with a finer result. Best at 3x or larger.",
}
FILES = [  # (settings key, label, what to browse for)
    ("jzintv", "jzIntv (bin folder)", "folder"),
    ("bios", "Intellivision BIOS", "folder"),
    ("retail_rom", "TRON cartridge ROM", "rom"),
    ("jzintv_test", "jzIntv for NEON (optional, its folder)", "folder"),
    ("hd_pack", "NEON art (optional)", "pack"),
]
FILE_TYPES = {"rom": ("Intellivision ROM", "*.bin *.int *.rom"), "pack": ("HD art pack", "*.jzhd")}
OPTIONAL_FILES = {"jzintv_test", "hd_pack"}
BOX_ART = tb.ROOT / "art" / "boxart.png"

NOT_READY = "Some files are missing: see the Settings page."
CONTROLLER_HELP = (
    "Left stick moves, right stick or D-pad throws, A blocks.\n"
    "The View button quits the game.\n"
    "Keyboard: arrow keys move, number keys 1-9 throw.\n"
    "Quit Steam first, or turn off Steam Input.")

WIDTH, HEIGHT = 980, 760
PANEL = 14, 50, WIDTH - 14, HEIGHT - 66         # The framed part between the red strips.
PAGE_TOP = 264
PREVIEW = 640, 400
HIDDEN_TOP = 40         # On a low screen most of the top red strip goes,
CUT = launcher_scene.HEIGHT - launcher_scene.LOW_HEIGHT # and some of the picture.
LOW_HEIGHT = HEIGHT - HIDDEN_TOP - CUT
GAME_CHECK = 50         # Milliseconds between looks at the running game.
PREVIEW_TIME = 4000     # Milliseconds for each screenshot.
CONTROLLER_CHECK = 2000 # Milliseconds between looks for a controller,
FILES_CHECK = 2000      # and for the player's game files while some are missing.

# For the Windows calls in room().
SPI_GETWORKAREA = 0x30
SM_CYCAPTION, SM_CYFRAME, SM_CXPADDEDBORDER = 4, 33, 92
PROCESS_SYSTEM_DPI_AWARE = 1
MB_ICONERROR = 0x10


def room():
    """Where a window's inside can go: (left, top, width, height).

    That is the screen without the taskbar, less the height of a title bar."""
    user32 = ctypes.windll.user32
    area = ctypes.wintypes.RECT()
    user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(area), 0)
    title_bar = sum(user32.GetSystemMetrics(part)
                    for part in (SM_CYCAPTION, SM_CYFRAME, SM_CXPADDEDBORDER))
    return area.left, area.top, area.right - area.left, area.bottom - area.top - title_bar


def fit_screen():
    """Allow for small screens and for Windows' display scaling.  Call this before Launcher()."""
    # jzIntv inherits this.  It gives the game real pixels, so scaling can't shrink or blur it.
    os.environ["__COMPAT_LAYER"] = "HIGHDPIAWARE"
    _, _, _, height = room()
    if height < HEIGHT:
        tb.DEFAULT_OPTIONS["display"] = "Fullscreen"    # Only until the player chooses.
    if height < LOW_HEIGHT:
        # Even the low window is too tall once it is scaled up.  In real pixels it is smaller,
        # but all of it fits.
        ctypes.windll.shcore.SetProcessDpiAwareness(PROCESS_SYSTEM_DPI_AWARE)


class Launcher(tk.Tk):
    def __init__(self, note="Ready."):
        """note is the first status line."""
        super().__init__()
        self.title("TRON Deadly Discs")
        self.resizable(False, False)
        self.paths, selected = tb.load_settings()
        options = tb.load_options()
        self.fonts = style.Fonts()
        style.style_lists(self, self.fonts)
        self.checks = style.DiscChecks(self.fonts)
        self.iconphoto(True, self.checks.on)
        self.mod_vars = {name: tk.BooleanVar(value=name in selected) for name in tb.MOD_NAMES}
        self.hd_art = tk.BooleanVar(value=options["hd_art"] == "1")
        self.screenshots = {}           # {HD or not: [images]}
        self.shown = 0
        self.controller = False
        self.game = None                # The jzIntv that Play started,
        self.starting = threading.Lock()        # one at a time.
        self.status = tk.StringVar()

        left, top, width, height = room()
        low = height < HEIGHT
        self.cut = CUT if low else 0    # Everything under the moving picture is this much higher.
        self.box = tk.Canvas(self, width=WIDTH, height=HEIGHT - self.cut, bg=RED,
                             highlightthickness=0)
        self.box.place(x=0, y=-HIDDEN_TOP if low else 0)
        size = LOW_HEIGHT if low else HEIGHT
        self.geometry(f"{WIDTH}x{size}+{left + max(width - WIDTH, 0) // 2}"
                      f"+{top + max(height - size, 0) // 2}")
        self.draw_box()
        self.scene = Scene(self.box, self.fonts, self.mod_vars["MOD_COLORS"].get,
                           self.mod_vars["MOD_RECOG_OPEN_GAP"].get, low)
        self.box.create_window(22, 58, window=self.scene, anchor="nw")
        self.pages, self.tabs = {}, {}
        for name, build in (("PLAY", self.build_play), ("MODS", self.build_mods),
                            ("SETTINGS", lambda page: self.build_settings(page, options))):
            page = tk.Frame(self.box, bg=NAVY)
            build(page)
            self.pages[name] = page
            self.add_tab(name)
        self.build_buttons(note)
        self.show_page("PLAY")
        self.refresh_files()
        self.poll_controller()
        self.next_screenshot()
        self.look_for_files()
        self.after(100, self.focus_force)       # Or the controller does nothing until a tap.
        self.pad = pad.PadControls(self, {
            "start": self.play.invoke, "back": lambda: self.turn_page(0),
            "previous": lambda: self.turn_page(-1), "next": lambda: self.turn_page(1),
        })

    # --- The box ---

    def draw_box(self):
        """The red box with striped lines round its picture."""
        left, top, right, bottom = PANEL
        bottom -= self.cut
        for index, color in enumerate((*STRIPES, NAVY)):        # Each inside the one before.
            inset = 2 * index
            style.rounded(self.box, left + inset, top + inset, right - inset, bottom - inset,
                          18 - inset, color)
        self.box.create_text(24, 25, text="TRON DEADLY DISCS", font=self.fonts.heading, fill=WHITE,
                             anchor="w")
        self.box.create_text(WIDTH - 24, 25, text="FOR INTELLIVISION, 1981", font=self.fonts.small,
                             fill=WHITE, anchor="e")

    def add_tab(self, name):
        tab = tk.Button(self.box, text=name, font=self.fonts.label, relief="flat", bd=0, padx=20,
                        pady=2, bg=NAVY, fg=MUTED, activebackground=NAVY, activeforeground=YELLOW,
                        cursor="hand2", command=lambda: self.show_page(name))
        tab.bind("<FocusIn>", lambda event: tab.config(bg=TEAL))
        tab.bind("<FocusOut>", lambda event: tab.config(bg=NAVY))
        self.box.create_window(30 + 130 * len(self.tabs), 230 - self.cut, window=tab,
                               anchor="nw", width=120, height=26)
        self.tabs[name] = tab

    def show_page(self, name):
        self.page = name
        self.box.delete("page")
        self.box.create_window(30, PAGE_TOP - self.cut, window=self.pages[name], anchor="nw",
                               tags="page", width=WIDTH - 60, height=HEIGHT - 76 - PAGE_TOP)
        for other, tab in self.tabs.items():
            tab.config(fg=YELLOW if other == name else MUTED)
        x = 30 + 130 * list(self.tabs).index(name)
        for index, color in enumerate(STRIPES):
            y = 257 + 2 * index - self.cut
            self.box.create_line(x, y, x + 120, y, fill=color, width=2, tags="page")

    def turn_page(self, step):
        """With the controller: the page beside this one, or the first one for 0.

        It stays on the tabs if it was there, and otherwise goes to the page's first control."""
        on_tabs = self.focus_lastfor() in self.tabs.values()
        names = list(self.pages)
        name = names[(names.index(self.page) + step) % len(names) if step else 0]
        self.show_page(name)
        self.update_idletasks()
        if on_tabs:
            self.tabs[name].focus_set()
        elif name == "PLAY":
            self.play.focus_set()
        else:
            self.pad.on_page()[0].focus_set()

    def build_buttons(self, note):
        """Play, the status, and what is switched on, along the red strip."""
        bottom = HEIGHT - self.cut
        self.box.create_text(24, bottom - 45, text="", font=self.fonts.label, fill=WHITE,
                             anchor="w", width=WIDTH - 250, tags="status")
        self.box.create_text(24, bottom - 20, text="", font=self.fonts.small, fill=WHITE,
                             anchor="w", tags="summary")
        for chosen in (*self.mod_vars.values(), self.hd_art):
            chosen.trace_add("write", lambda *_: self.update_summary())
        self.status.trace_add("write", lambda *_: self.box.itemconfig(
            "status", text=self.status.get()))
        self.status.set(note)
        self.play = play = outlined_button(
            self.box, "PLAY", lambda: self.work(self.do_play), self.fonts, color=WHITE,
            size=self.fonts.play)
        self.box.create_window(WIDTH - 24, bottom - 33, window=play.master, anchor="e", width=170,
                               height=50)
        self.leave = outlined_button(self.box, "EXIT", self.destroy, self.fonts,
                                     size=self.fonts.label)
        self.box.create_window(WIDTH - 30, 228 - self.cut, window=self.leave.master, anchor="ne",
                               width=90, height=30)
        play.focus_set()

    # --- Pages ---

    def build_play(self, page):
        """A screenshot in the chosen look, beside the look buttons and the box art.

        Until the player's game files are there, the welcome covers the screenshot."""
        screen = tk.Frame(page, bg=TEAL)
        screen.place(x=0, y=0, width=PREVIEW[0] + 4, height=PREVIEW[1] + 4)
        self.preview = tk.Label(screen, bg=DEEP, fg=MUTED, font=self.fonts.body)
        self.preview.place(x=2, y=2, width=PREVIEW[0], height=PREVIEW[1])

        self.build_welcome(screen)

        side = tk.Frame(page, bg=NAVY)
        side.place(x=664, y=0, width=256, height=410)
        looks = tk.Frame(side, bg=NAVY)
        looks.pack(fill="x")
        self.look_buttons = {}
        for hd, words in ((False, "1981"), (True, "NEON")):
            button = outlined_button(looks, words, lambda hd=hd: self.choose_look(hd), self.fonts,
                                     size=self.fonts.label)
            button.master.pack(side="left", fill="x", expand=True, padx=(0, 0 if hd else 8))
            self.look_buttons[hd] = button
        self.box_art = self.load_box_art()
        if self.box_art:
            tk.Label(side, image=self.box_art, bg=NAVY, bd=0).pack(anchor="w", pady=(10, 0))

    def build_welcome(self, screen):
        """What a new player sees first; update_welcome() fills in the words and shows it."""
        self.welcome = tk.Frame(screen, bg=DEEP)
        text(self.welcome, "ALMOST READY", ORANGE, font=self.fonts.title).pack(pady=(60, 6))
        self.welcome_text = text(self.welcome, font=self.fonts.body)
        self.welcome_text.pack(pady=6)
        folder = game_files.drop_folder()
        if folder:
            button = outlined_button(self.welcome, "OPEN THE FOLDER", lambda: os.startfile(folder),
                                     self.fonts, size=self.fonts.label)
            button.master.pack(pady=14)

    @staticmethod
    def load_box_art():
        """art/boxart.png at half size, or None."""
        try:
            return tk.PhotoImage(file=BOX_ART).subsample(2) if BOX_ART.is_file() else None
        except tk.TclError:
            return None                 # Not a picture Tk can read; it is only decoration.

    def build_mods(self, page):
        """Every mod with its description and credit, and the presets."""
        mods = {mod.symbol: mod for mod in tb.MODS}
        for index, groups in enumerate(MOD_COLUMNS):
            column = tk.Frame(page, bg=NAVY)
            column.place(x=462 * index, y=0, width=456, height=416)
            for heading, symbols in groups:
                text(column, heading, ORANGE, font=self.fonts.heading).pack(anchor="w", pady=(4, 0))
                for symbol in symbols:
                    self.add_mod(column, mods[symbol])
        presets = tk.Frame(page, bg=NAVY)
        presets.place(x=0, y=368)
        for words, mods in (("ORIGINAL GAME", []), ("HACK.CFG PRESET", tb.HACK_PRESET)):
            outlined_button(presets, words, lambda mods=mods: self.preset(mods),
                            self.fonts).master.pack(side="left", padx=(0, 10))
        text(page, CREDITS, MUTED, font=self.fonts.small).place(x=2, y=322)

    def add_mod(self, column, mod):
        """A mod's check box, with the credit tag beside it and the description under it."""
        row = tk.Frame(column, bg=NAVY)
        row.pack(anchor="w")
        self.checks.add(row, mod.label, self.mod_vars[mod.symbol]).pack(side="left")
        if mod.symbol in CREDIT_TAGS:
            tag = text(row, CREDIT_TAGS[mod.symbol], YELLOW, font=self.fonts.small)
            tag.pack(side="left", padx=(8, 0))
        description = text(column, mod.description, MUTED, font=self.fonts.small)
        description.pack(anchor="w", padx=(28, 0), pady=(0, 2))

    def build_settings(self, page, options):
        """Display and controller on the left, files on the right."""
        left = tk.Frame(page, bg=NAVY)
        left.place(x=0, y=0, width=420, height=416)
        text(left, "DISPLAY", ORANGE, font=self.fonts.heading).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(4, 4))
        self.display = self.add_choice(left, 1, "Screen", tb.DISPLAYS, options["display"])
        self.smoothing = self.add_choice(left, 2, "Smoothing", tb.SMOOTHING, options["smoothing"])
        about = text(left, color=MUTED, font=self.fonts.small, wraplength=280)
        about.grid(row=3, column=1, sticky="w")

        def describe(*_):
            about.config(text=SMOOTHING_ABOUT.get(self.smoothing.get(), ""))
        self.smoothing.trace_add("write", describe)
        describe()
        self.emulator = self.add_choice(left, 4, "Emulator", tb.EMULATORS, options["emulator"])
        text(left, "NEON always uses its own jzIntv.", MUTED, font=self.fonts.small).grid(
            row=5, column=1, sticky="w")

        text(left, "CONTROLLER", ORANGE, font=self.fonts.heading).grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(18, 2))
        self.right_stick = tk.BooleanVar(value=options["right_stick"] == "1")
        self.checks.add(left, "Right stick throws the disc", self.right_stick).grid(
            row=7, column=0, columnspan=2, sticky="w")
        text(left, CONTROLLER_HELP, MUTED, font=self.fonts.small).grid(
            row=8, column=0, columnspan=2, sticky="w", padx=(28, 0))
        self.build_files(page)

    def add_choice(self, parent, row, label, choices, current):
        """A labelled drop-down list; returns its variable."""
        text(parent, label, font=self.fonts.body).grid(row=row, column=0, sticky="w", pady=3)
        chosen = tk.StringVar(value=current)
        ttk.Combobox(parent, textvariable=chosen, values=list(choices), state="readonly", width=26,
                     style="Box.TCombobox", font=self.fonts.body).grid(
            row=row, column=1, sticky="w", padx=(14, 0), pady=3)
        return chosen

    def build_files(self, page):
        """The files the launcher needs, each with a found / problem line."""
        right = tk.Frame(page, bg=NAVY)
        right.place(x=450, y=0, width=470, height=416)
        right.columnconfigure(0, weight=1)
        text(right, "FILES", ORANGE, font=self.fonts.heading).grid(row=0, column=0, sticky="w",
                                                                   pady=(4, 4))
        self.file_status = {}
        for index, (key, label, kind) in enumerate(FILES):
            row = 2 * index + 1         # The name, with its status in the row below.
            text(right, label, font=self.fonts.body).grid(row=row, column=0, sticky="w")
            browse = outlined_button(right, "Browse",
                                     lambda key=key, kind=kind: self.browse(key, kind),
                                     self.fonts, size=self.fonts.small)
            browse.master.grid(row=row, column=1, rowspan=2, sticky="e", pady=4)
            status = text(right, font=self.fonts.small)
            status.grid(row=row + 1, column=0, sticky="w", pady=(0, 8))
            self.file_status[key] = status
        outlined_button(right, "VERIFY THE MODS", lambda: self.work(self.do_verify),
                        self.fonts).master.grid(row=12, column=0, sticky="w", pady=(10, 0))

    # --- The player's game files ---

    def look_for_files(self):
        """Look in the drop folder again and again, until the game can be played."""
        if self.ready:
            return
        if game_files.drop_folder():
            self.refresh_files()        # Collects what is there now.
            if self.ready:
                self.status.set("All your game files are here. Press PLAY.")
        self.after(FILES_CHECK, self.look_for_files)

    def update_welcome(self):
        """Collect new game files, then list the missing ones, or show the picture if none is."""
        missing = game_files.collect(self.paths) if game_files.drop_folder() else []
        if not missing:
            self.welcome.place_forget()
            return
        lines = [f'Put your own copies of these into the folder "{game_files.DROP_FOLDER_NAME}":',
                 "",
                 *(f"     {description}" for description in missing),
                 "",
                 "Any file name will do, and zips are fine too.",
                 "They are found by themselves; nothing else to set up."]
        self.welcome_text.config(text="\n".join(lines))
        self.welcome.place(x=2, y=2, width=PREVIEW[0], height=PREVIEW[1])

    # --- The look and its screenshots ---

    def choose_look(self, hd):
        """Switch between the original picture and the HD art, if its files are there."""
        if hd and not self.hd_ready:
            self.status.set("NEON is a separate download: see the README for where it goes.")
            return
        self.hd_art.set(hd)
        self.update_look()

    def update_look(self):
        for hd, button in self.look_buttons.items():
            button.master.config(bg=YELLOW if hd == self.hd_art.get() else TEAL)
        self.show_screenshot()
        self.load_screenshots()

    def load_screenshots(self):
        """Get the chosen look's screenshots, in the background since they may have to be made."""
        hd = self.hd_art.get()
        if hd in self.screenshots or self.problems["jzintv_test"] or not self.ready:
            return
        self.screenshots[hd] = None     # Asked for.
        paths = dict(self.paths)

        def fetch():
            try:
                files = previews.previews(paths, paths["hd_pack"] if hd else None)
            except Exception as error:  # Only pictures: say so, and let the game be played.
                self.after(0, self.status.set, f"No screenshots: {error}")
                files = []
            self.after(0, self.keep_screenshots, hd, files)
        threading.Thread(target=fetch, daemon=True).start()

    def keep_screenshots(self, hd, files):
        images = [tk.PhotoImage(file=path) for path in files]
        self.screenshots[hd] = [image if image.width() >= PREVIEW[0] else image.zoom(2)
                                for image in images]
        self.show_screenshot()

    def show_screenshot(self):
        images = self.screenshots.get(self.hd_art.get())
        being_made = self.hd_art.get() in self.screenshots and images is None
        if images:
            self.preview.config(image=images[self.shown % len(images)])
        elif being_made:
            self.preview.config(image="", text="Taking screenshots of your game...")
        else:
            self.preview.config(image="", text="No screenshots.\nThey need the NEON download.")

    def next_screenshot(self):
        self.shown += 1
        self.show_screenshot()
        self.after(PREVIEW_TIME, self.next_screenshot)

    # --- Choices ---

    def preset(self, mods):
        """Select exactly these mods."""
        for symbol, chosen in self.mod_vars.items():
            chosen.set(symbol in mods)

    def selected(self):
        return [symbol for symbol, chosen in self.mod_vars.items() if chosen.get()]

    def update_summary(self):
        """Say in one line what Play will start, and how to get about."""
        mods = count_mods(self.selected()) + " on"
        picture = "NEON picture" if self.hd_art.get() else "1981 picture"
        controls = ("D-pad: move    A: pick    LB RB: page    Start: play" if self.controller else
                    "No controller (the keyboard works)")
        self.box.itemconfig("summary", text="    ".join((mods, picture, controls)))

    def options(self):
        """What is chosen now, as tron_build.py saves it."""
        return {
            "display": self.display.get(),
            "smoothing": self.smoothing.get(),
            "right_stick": "1" if self.right_stick.get() else "0",
            "emulator": self.emulator.get(),
            "hd_art": "1" if self.hd_art.get() else "0",
        }

    def poll_controller(self):
        """Keep showing whether a controller is connected."""
        self.controller = right_stick.controller_connected()
        self.update_summary()
        self.after(CONTROLLER_CHECK, self.poll_controller)

    def browse(self, key, kind):
        """Ask for a file or folder and save the choice."""
        current = Path(self.paths[key])
        if kind == "folder":
            chosen = filedialog.askdirectory(
                parent=self, initialdir=current if current.is_dir() else None)
        else:
            chosen = filedialog.askopenfilename(
                parent=self, initialdir=current.parent if current.parent.is_dir() else None,
                filetypes=[FILE_TYPES[kind], ("All files", "*.*")])
        if chosen:
            self.paths[key] = str(Path(chosen))
            tb.save_settings(self.paths, self.selected())
            self.screenshots.clear()
            self.refresh_files()

    def refresh_files(self):
        """Check every file again; Play and Verify wait until the needed ones are there."""
        self.update_welcome()           # First, because it can add files and change the paths.
        self.problems = tb.check_paths(self.paths)
        for key, label in self.file_status.items():
            problem = self.problems[key]
            if key in OPTIONAL_FILES and problem == "not set":
                label.config(text="Not set", fg=MUTED)
            else:
                label.config(text=f"Problem: {problem}" if problem else shorten(self.paths[key]),
                             fg=PINK if problem else GREEN)
        self.ready = not any(problem for key, problem in self.problems.items()
                             if key not in OPTIONAL_FILES)
        self.hd_ready = not self.problems["jzintv_test"] and not self.problems["hd_pack"]
        if not self.hd_ready:
            self.hd_art.set(False)
        if not self.ready:
            self.status.set("Add your game files to play." if game_files.drop_folder() else
                            NOT_READY)
        self.scene.load(None if self.problems["retail_rom"]
                        else Path(self.paths["retail_rom"]).read_bytes())
        self.update_look()

    # --- Actions ---

    def work(self, action):
        """Run an action without freezing the window; what it returns becomes the status line."""
        self.status.set("Working...")
        threading.Thread(target=self.guard, args=(action,), daemon=True).start()

    def guard(self, action):
        try:
            message = action()
        except Exception as error:      # A wrong file or a failed build: say so in the window.
            message = f"Error: {error}"
        self.after(0, self.status.set, message)

    def do_play(self):
        if not self.ready:
            return NOT_READY
        mods = self.selected()
        options = self.options()
        with self.starting:
            if self.game and self.game.poll() is None:
                return "The game is already running."
            tb.assemble(mods, paths=self.paths)
            tb.save_settings(self.paths, mods)
            tb.save_options(options)
            self.game = tb.run(self.paths, options=options, frameless=True)
            full = tb.DISPLAYS[options["display"]] is None
            self.after(0, self.watch_game, self.game, full)
        return f"Running with {count_mods(mods)}."

    def watch_game(self, game, full, window=None, button=None):
        """Full screen gets a close button.  Afterwards the launcher is the active window again."""
        if game.poll() is not None:
            if button:
                button.destroy()
            self.status.set("Ready.")
            self.deiconify()
            self.lift()
            self.focus_force()
            return
        if full and window is None:
            window = game_window.find(game.pid)
            if window:
                game_window.fill_screen(window, tb.desktop_size())
                button = game_window.CloseButton(self, self.fonts, "or VIEW",
                                                 lambda: game_window.close(window))
                button.appear()
        self.after(GAME_CHECK, self.watch_game, game, full, window, button)

    def do_verify(self):
        if not self.ready:
            return NOT_READY
        lines = []
        ok = tb.verify(lines.append)
        if ok:
            return f"All {len(lines)} checks passed."
        return "CHECK FAILED. " + " | ".join(line for line in lines if "FAIL" in line)


def count_mods(mods):
    """How many mods, in words: "No mods", "1 mod", "2 mods" and so on."""
    if not mods:
        return "No mods"
    return "1 mod" if len(mods) == 1 else f"{len(mods)} mods"


def shorten(path, limit=58):
    """The end of a long path, which is the part that tells files apart."""
    return path if len(path) <= limit else "..." + path[3 - limit:]


if __name__ == "__main__":
    try:
        fit_screen()
        Launcher().mainloop()
    except Exception as error:          # There is no console to show it in.
        ctypes.windll.user32.MessageBoxW(None, f"{type(error).__name__}: {error}",
                                         "TRON Deadly Discs", MB_ICONERROR)
        raise

"""The TRON Deadly Discs launcher window: pick mods, display and controller,
check the files it needs, then Play.  Choices are saved to tron_settings.ini;
tron_build.py does the building and starts jzIntv."""
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

import right_stick
import tron_build as tb

MOD_GROUPS = [  # (heading, MOD_* symbols)
    ("Look", ["MOD_COLORS", "MOD_RECOG_NO_SHIELD", "MOD_RECOG_BIG_EYE", "MOD_DEREZZED"]),
    ("Scoring", ["MOD_START_SCORE", "MOD_POINT_TIER", "MOD_TOP_TIER", "MOD_CROSS_SCORE"]),
    ("Gameplay", ["MOD_TRON_SPEED", "MOD_WALL_SLIDE", "MOD_RECOG_OPEN_GAP"]),
    ("Variant", ["MOD_TRONBIN_BRANCH"]),
]
SMOOTHING_ABOUT = {
    "Off (sharp pixels)": "Square pixels, the original look.",
    "Scale2x": "Rounds off jagged diagonal edges; keeps the colours flat.",
    "Scale3x": "Like Scale2x with a finer result. Best at 3x or larger.",
}
FILES = [  # (settings key, label, folder or file)
    ("jzintv", "jzIntv (bin folder)", "folder"),
    ("bios", "Intellivision BIOS", "folder"),
    ("retail_rom", "TRON cartridge ROM", "file"),
    ("jzintv_test", "Test jzIntv build (optional, bin folder)", "folder"),
]
OPTIONAL_FILES = {"jzintv_test"}


NOT_READY = "Fix the files marked in red first (Browse... to point at them)."
CONTROLLER_HELP = (
    "Xbox-style controller: left stick moves, right stick or D-pad throws, A blocks.\n"
    "Keyboard: arrow keys move, number keys 1-9 throw.\n"
    "Quit Steam first (or turn off Steam Input for Xbox controllers).")
INDENT = (10, 0)        # Left and right padding, for anything that belongs to the line above it.


class Launcher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("TRON Deadly Discs")
        self.resizable(False, False)
        self.paths, selected = tb.load_settings()
        options = tb.load_options()

        body = ttk.Frame(self, padding=12)
        body.grid(sticky="nsew")
        self.build_mods(body, selected)
        self.build_options(body, options)
        self.build_files(body)
        self.build_buttons(body)

    def build_mods(self, body, selected):
        """The mods in groups, each with a grey description beside it, and the presets."""
        box = ttk.LabelFrame(body, text="Mods", padding=8)
        box.grid(row=0, column=0, sticky="ew")
        about = {symbol: (label, description) for symbol, label, description, _ in tb.MODS}
        self.mod_vars = {}
        row = 0
        for heading, symbols in MOD_GROUPS:
            ttk.Label(box, text=heading, font=("Segoe UI", 9, "bold")).grid(
                row=row, column=0, columnspan=2, sticky="w", pady=(6 if row else 0, 0))
            row += 1
            for symbol in symbols:
                label, description = about[symbol]
                chosen = tk.BooleanVar(value=symbol in selected)
                self.mod_vars[symbol] = chosen
                ttk.Checkbutton(box, text=label, variable=chosen).grid(
                    row=row, column=0, sticky="w", padx=INDENT)
                ttk.Label(box, text=description, foreground="gray").grid(
                    row=row, column=1, sticky="w", padx=INDENT)
                row += 1
        presets = ttk.Frame(box)
        presets.grid(row=row, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Button(presets, text="Retail (no mods)", command=lambda: self.preset([])).grid(
            row=0, column=0)
        ttk.Button(presets, text="Hack.cfg preset",
                   command=lambda: self.preset(tb.HACK_PRESET)).grid(row=0, column=1, padx=6)

    def build_options(self, body, options):
        """Display, controller and emulator."""
        box = ttk.LabelFrame(body, text="Display and controller", padding=8)
        box.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self.display = self.add_choice(box, 0, "Screen", tb.DISPLAYS, options["display"])
        self.smoothing = self.add_choice(box, 1, "Pixel smoothing", tb.SMOOTHING,
                                         options["smoothing"])
        self.smoothing_about = ttk.Label(box, foreground="gray")
        self.smoothing_about.grid(row=2, column=1, sticky="w", padx=INDENT)
        self.smoothing.trace_add("write", lambda *_: self.update_smoothing_about())
        self.update_smoothing_about()

        self.right_stick = tk.BooleanVar(value=options["right_stick"] == "1")
        ttk.Checkbutton(box, text="Right stick throws the disc", variable=self.right_stick).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(box, foreground="gray", justify="left", text=CONTROLLER_HELP).grid(
            row=4, column=0, columnspan=2, sticky="w", padx=(20, 0))
        self.pad_status = ttk.Label(box)
        self.pad_status.grid(row=5, column=0, columnspan=2, sticky="w", padx=(20, 0), pady=(4, 0))
        self.poll_controller()

        self.emulator = self.add_choice(box, 6, "Emulator", tb.EMULATORS, options["emulator"],
                                        label_pady=(8, 0), list_pady=(8, 0))
        ttk.Label(box, foreground="gray",
                  text="Test build: the jzIntv in the Files box's test folder.").grid(
            row=7, column=1, sticky="w", padx=INDENT)

    @staticmethod
    def add_choice(box, row, label, choices, current, label_pady=0, list_pady=2):
        """A labelled drop-down list; returns its variable."""
        ttk.Label(box, text=label).grid(row=row, column=0, sticky="w", pady=label_pady)
        chosen = tk.StringVar(value=current)
        ttk.Combobox(box, textvariable=chosen, values=list(choices), state="readonly",
                     width=26).grid(row=row, column=1, sticky="w", padx=INDENT, pady=list_pady)
        return chosen

    def build_files(self, body):
        """The files the launcher needs, each with a found / problem line."""
        box = ttk.LabelFrame(body, text="Files", padding=8)
        box.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.file_status = {}
        for i, (key, label, kind) in enumerate(FILES):
            ttk.Label(box, text=label).grid(row=2 * i, column=0, sticky="w")
            ttk.Button(box, text="Browse...",
                       command=lambda key=key, kind=kind: self.browse(key, kind)).grid(
                row=2 * i, column=1, sticky="e", padx=INDENT)
            status = ttk.Label(box, wraplength=470)
            status.grid(row=2 * i + 1, column=0, columnspan=2, sticky="w", padx=INDENT,
                        pady=(0, 4))
            self.file_status[key] = status
        box.columnconfigure(0, weight=1)
        self.refresh_files()

    def build_buttons(self, body):
        """Verify, Play (also on Enter) and the status line."""
        bar = ttk.Frame(body)
        bar.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        bar.columnconfigure(0, weight=1)
        ttk.Button(bar, text="Verify", command=lambda: self.work(self.do_verify)).grid(
            row=0, column=1, padx=(0, 6))
        play = ttk.Button(bar, text="Play", command=lambda: self.work(self.do_play))
        play.grid(row=0, column=2)
        play.focus_set()
        self.bind("<Return>", lambda event: play.invoke())

        self.status = tk.StringVar(value="Ready.")
        ttk.Label(body, textvariable=self.status, wraplength=520).grid(
            row=4, column=0, sticky="w", pady=(8, 0))

    def preset(self, mods):
        """Select exactly these mods."""
        for symbol, chosen in self.mod_vars.items():
            chosen.set(symbol in mods)

    def selected(self):
        return [symbol for symbol, chosen in self.mod_vars.items() if chosen.get()]

    def options(self):
        return {"display": self.display.get(), "smoothing": self.smoothing.get(),
                "right_stick": "1" if self.right_stick.get() else "0",
                "emulator": self.emulator.get()}

    def update_smoothing_about(self):
        self.smoothing_about.config(text=SMOOTHING_ABOUT.get(self.smoothing.get(), ""))

    def poll_controller(self):
        """Show whether a controller is connected, every two seconds."""
        if right_stick.controller_connected():
            self.pad_status.config(text="Controller: connected", foreground="green")
        else:
            self.pad_status.config(text="Controller: none found (the keyboard works either way)",
                                   foreground="gray")
        self.after(2000, self.poll_controller)

    def browse(self, key, kind):
        """Ask for a file or folder and save the choice."""
        current = Path(self.paths[key])
        if kind == "folder":
            chosen = filedialog.askdirectory(
                parent=self, initialdir=current if current.is_dir() else None)
        else:
            chosen = filedialog.askopenfilename(
                parent=self, initialdir=current.parent if current.parent.is_dir() else None,
                filetypes=[("Intellivision ROM", "*.bin *.int *.rom"), ("All files", "*.*")])
        if chosen:
            self.paths[key] = str(Path(chosen))
            tb.save_settings(self.paths, self.selected())
            self.refresh_files()

    def refresh_files(self):
        """Check every file again; Play and Verify wait until the needed ones are there."""
        problems = tb.check_paths(self.paths)
        for key, label in self.file_status.items():
            problem = problems[key]
            if key in OPTIONAL_FILES and problem == "not set":
                label.config(text="Optional, not set", foreground="gray")
                continue
            result = f"Problem: {problem}" if problem else "OK"
            label.config(text=f"{result}  {self.paths[key]}",
                         foreground="red" if problem else "green")
        self.ready = not any(problem for key, problem in problems.items()
                             if key not in OPTIONAL_FILES)

    def work(self, action):
        """Run an action without freezing the window; what it returns becomes the status line."""
        self.status.set("Working...")
        threading.Thread(target=self.guard, args=(action,), daemon=True).start()

    def guard(self, action):
        try:
            message = action()
        except Exception as e:  # show assembler/path errors in the window
            message = f"Error: {e}"
        self.after(0, self.status.set, message)

    def do_play(self):
        if not self.ready:
            return NOT_READY
        mods = self.selected()
        options = self.options()
        tb.assemble(mods, paths=self.paths)
        tb.save_settings(self.paths, mods)
        tb.save_options(options)
        tb.run(self.paths, options=options)
        return f"Running with {len(mods)} mod(s). build\\tron_mod.bin is the built ROM."

    def do_verify(self):
        if not self.ready:
            return NOT_READY
        lines = []
        ok = tb.verify(lines.append)
        return ("All checks passed. " if ok else "CHECK FAILED. ") + " | ".join(lines)


if __name__ == "__main__":
    Launcher().mainloop()

"""Build, verify and run TRON Deadly Discs with the chosen mods.

    py tools/tron_build.py verify                 check the source against known ROMs
    py tools/tron_build.py build [--mods a,b] [--run]
    py tools/tron_build.py run                    run the last build

Each mod is a MOD_* switch in src/mods.asm.  A build writes build/options.asm, which sets every
switch to 0 or 1, and then assembles src/tron.asm with as1600.  The file locations, the chosen mods
and the launcher's options are kept in tron_settings.ini, beside this repo's README.
"""
import argparse
import configparser
import ctypes
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
BUILD = ROOT / "build"
SETTINGS = ROOT / "tron_settings.ini"
HACK_CFG = ROOT / "Tron Deadly Discs (Hack).cfg"

# The SHA-1 of each file this project knows.
RETAIL_SHA1 = "a84392c29a69a7bff5f1b521a0e836622405180a"    # The cartridge; CRC32 CA447BBD.
TRONBIN_SHA1 = "06e17a0dfe69e18999df061253416d3909b50bde"   # The variant tron.bin; CRC32 FF8C6079.
EXEC_SHA1 = "5a65b922b562cb1f57dab51b73151283f0e20c7a"      # The Intellivision's Executive ROM.
GROM_SHA1 = "f9608bb4ad1cfe3640d02844c7ad8e0bcd974917"      # The Intellivision's Graphics ROM.

ROM_START = 0x5000      # The cartridge's first address.
WORD_BYTES = 2          # Each address holds one word: two bytes in the file, high byte first.


# --- The mods ---

class Mod(NamedTuple):
    symbol: str         # Its switch in src/mods.asm.
    label: str
    description: str
    in_hack_cfg: bool   # Whether Hack.cfg has it switched on.


MODS = [
    Mod("MOD_COLORS", "Recolor",
        "Tron lilac, his disc blue, Warriors red, enemy discs black", True),
    Mod("MOD_START_SCORE", "Start with big score",
        "Guards appear at once (score display still shows 0)", True),
    Mod("MOD_POINT_TIER", "First point tier 10,000",
        "First point-value tier raised from 5 to 1000", True),
    Mod("MOD_TOP_TIER", "Jump to top point tier", "Off in Hack.cfg", False),
    Mod("MOD_CROSS_SCORE", "Cross score words",
        "Score races into 9 figures (off in Hack.cfg)", False),
    Mod("MOD_RECOG_NO_SHIELD", "Recognizer: no shield",
        "Removes the shield graphic over the eye", True),
    Mod("MOD_RECOG_BIG_EYE", "Recognizer: bigger eye", "Eye is easier to hit", True),
    Mod("MOD_DEREZZED", "DEREZZED!", "Game-over text reads DEREZZED!", True),
    Mod("MOD_TRON_SPEED", "Tron 25% faster",
        "Speed is also his energy, so he's tougher; a hit slows his disc too", False),
    Mod("MOD_RECOG_OPEN_GAP", "Recognizer: open gap",
        "Nothing blocks a disc level with the eye; it still has to be white", False),
    Mod("MOD_WALL_SLIDE", "Slide along side walls",
        "Up and down keep working when Tron touches a side wall", False),
    Mod("MOD_TRONBIN_BRANCH", "tron.bin branch",
        "Hit test at $56EB as in the variant ROM tron.bin", False),
]
MOD_NAMES = [mod.symbol for mod in MODS]
HACK_PRESET = [mod.symbol for mod in MODS if mod.in_hack_cfg]
# Hack.cfg also has these two, commented out.
HACK_CFG_MODS = HACK_PRESET + ["MOD_TOP_TIER", "MOD_CROSS_SCORE"]

# What three of this project's own mods may change, for verify: {address: new word}, and for the
# wall slide the (first, last) address of each block of code it replaces.
TRON_SPEED_WORDS = {0x5107: 0x13, 0x5108: 0x13, 0x5453: 0x13, 0x545B: 0x19, 0x5461: 0x1F}
OPEN_GAP_WORDS = {0x531F: 0, 0x5328: 0}
WALL_SLIDE_BLOCKS = ((0x556A, 0x558A), (0x5ED7, 0x5EE3))


# --- Settings: where the files are, and what was chosen ---

# Everything inside this folder.  [paths] in tron_settings.ini can point anywhere else.
DEFAULT_PATHS = {
    "jzintv": str(ROOT / "jzintv" / "bin"),
    "bios": str(ROOT / "bios"),
    "retail_rom": str(ROOT / "TRON-Deadly-Discs_Intellivision_EN"
                      / "TRON - Deadly Discs (1981)(Mattel).bin"),
    "tronbin_rom": str(ROOT / "tron.bin"),
    "jzintv_test": "",      # Optional: the folder of a jzIntv that can draw HD art.
    "hd_pack": "",          # Optional: the HD art, a .jzhd file.
}
# The folder "neon" from the download fills in the two optional ones, if it is here.
NEON = ROOT / "neon"
NEON_EMULATOR = NEON / "jzintv.exe"
NEON_PACK = NEON / "pack.jzhd"

# Window sizes: label -> jzIntv's size.  The game itself draws 320 x 200.
# Fullscreen has none, because it takes the desktop's, so the monitor doesn't change modes.
DISPLAYS = {
    "Window 2x (640 x 400)": "640x400",
    "Window 3x (960 x 600)": "960x600",
    "Window 4x (1280 x 800)": "1280x800",
    "Fullscreen": None,
}
# Pixel smoothing: label -> jzIntv's --prescale number.
SMOOTHING = {"Off (sharp pixels)": 0, "Scale2x": 1, "Scale3x": 2}
# Which jzIntv plays: label -> the [paths] key of its folder.  The assembler and disassembler
# always come from the "jzintv" folder.
EMULATORS = {"Stock jzIntv": "jzintv", "Test build": "jzintv_test"}

DEFAULT_OPTIONS = {
    "display": "Window 3x (960 x 600)",
    "smoothing": "Off (sharp pixels)",
    "right_stick": "1",
    "emulator": "Stock jzIntv",
    "hd_art": "0",
}
OPTION_CHOICES = {"display": DISPLAYS, "smoothing": SMOOTHING, "emulator": EMULATORS}


def read_settings():
    """tron_settings.ini as a ConfigParser, which is empty if there is no file yet."""
    settings = configparser.ConfigParser()
    settings.optionxform = str          # Keep the capitals of MOD_* names.
    settings.read(SETTINGS)
    return settings


def write_settings(settings):
    with open(SETTINGS, "w") as file:
        settings.write(file)


def default_paths():
    """Where each file is if nothing else was chosen."""
    paths = dict(DEFAULT_PATHS)
    if NEON_EMULATOR.is_file():
        paths["jzintv_test"] = str(NEON)
    if NEON_PACK.is_file():
        paths["hd_pack"] = str(NEON_PACK)
    return paths


def load_settings():
    """The saved (paths, mods): {name: path} and a list of MOD_* symbols."""
    settings = read_settings()
    paths = default_paths()
    if settings.has_section("paths"):
        paths.update({name: path for name, path in settings["paths"].items() if path})
    if not settings.has_section("mods"):
        return paths, HACK_PRESET
    chosen = settings["mods"]
    return paths, [symbol for symbol in MOD_NAMES if chosen.getboolean(symbol, fallback=False)]


def save_settings(paths, mods):
    """Save the paths and mods, and leave the options as they are."""
    settings = read_settings()
    # Paths in their usual place are left out, so that this whole folder can be moved.
    usual = default_paths()
    settings["paths"] = {name: path for name, path in paths.items() if path != usual.get(name)}
    settings["mods"] = {symbol: "1" if symbol in mods else "0" for symbol in MOD_NAMES}
    write_settings(settings)


def load_options():
    """The saved options, with the default for any that is missing or no longer a choice."""
    settings = read_settings()
    options = dict(DEFAULT_OPTIONS)
    if settings.has_section("options"):
        options.update(settings["options"])
    for name, choices in OPTION_CHOICES.items():
        if options[name] not in choices:
            options[name] = DEFAULT_OPTIONS[name]
    return options


def save_options(options):
    """Save the options, and leave the paths and mods as they are."""
    settings = read_settings()
    settings["options"] = options
    write_settings(settings)


# --- Checking the files ---

def sha1(data):
    return hashlib.sha1(data).hexdigest()


def file_sha1(path):
    """A file's SHA-1, or None if there is no such file."""
    return sha1(path.read_bytes()) if path.is_file() else None


def jzintv_problem(folder):
    programs = ("jzintv.exe", "as1600.exe", "dis1600.exe")
    missing = [name for name in programs if not (folder / name).is_file()]
    return "missing " + ", ".join(missing) if missing else ""


def bios_problem(folder):
    problems = []
    for name, expected in (("exec.bin", EXEC_SHA1), ("grom.bin", GROM_SHA1)):
        found = file_sha1(folder / name)
        if found is None:
            problems.append(f"no {name}")
        elif found != expected:
            problems.append(f"{name} is not the standard dump")
    return "; ".join(problems)


def retail_rom_problem(path):
    found = file_sha1(path)
    if found is None:
        return "file not found"
    return "" if found == RETAIL_SHA1 else "not the retail ROM (CRC32 CA447BBD)"


def optional_file_problem(chosen, file, problem):
    """Like the checks above; "not set" only matters once NEON or the test build is used."""
    if not chosen:
        return "not set"
    return "" if file.is_file() else problem


def check_paths(paths):
    """{name of the path: what is wrong with it}, with "" for the ones that are fine."""
    emulator, pack = paths.get("jzintv_test", ""), paths.get("hd_pack", "")
    return {
        "jzintv": jzintv_problem(Path(paths["jzintv"])),
        "bios": bios_problem(Path(paths["bios"])),
        "retail_rom": retail_rom_problem(Path(paths["retail_rom"])),
        "jzintv_test": optional_file_problem(emulator, Path(emulator) / "jzintv.exe",
                                             "missing jzintv.exe"),
        "hd_pack": optional_file_problem(pack, Path(pack), "no such file"),
    }


# --- Building ---

def write_mod_switches(mods):
    """Write build/options.asm, which mods.asm includes."""
    unknown = set(mods) - set(MOD_NAMES)
    if unknown:
        raise ValueError("unknown mods: " + ", ".join(sorted(unknown)))
    BUILD.mkdir(exist_ok=True)
    switches = [f"{symbol:<20} EQU     {int(symbol in mods)}\n" for symbol in MOD_NAMES]
    (BUILD / "options.asm").write_text("".join(switches))


def assemble(mods, stem="tron_mod", paths=None):
    """Build the ROM with these MOD_* switches on, as build/<stem>.bin; returns its bytes."""
    paths = paths or load_settings()[0]
    source = SRC / "tron.asm"
    if not source.exists():
        import disasm       # Here, because disasm imports this module.
        disasm.main()       # Makes tron.asm from the player's own ROM.
    write_mod_switches(mods)

    rom, listing = BUILD / f"{stem}.bin", BUILD / f"{stem}.lst"
    command = [str(Path(paths["jzintv"]) / "as1600.exe"), "-o", str(rom), "-l", str(listing),
               "-i", str(SRC), "-i", str(BUILD), str(source)]
    finished = subprocess.run(command, capture_output=True, text=True,
                              creationflags=subprocess.CREATE_NO_WINDOW)
    # Its own counts are checked too: even a warning is treated as a failure.
    log = finished.stdout + finished.stderr
    errors = re.search(r"ERRORS DETECTED\s+(\d+)", log)
    warnings = re.search(r"WARNINGS\s+(\d+)", log)
    clean = errors and errors[1] == "0" and warnings and warnings[1] == "0"
    if finished.returncode or not clean:
        raise RuntimeError(f"as1600 failed (see {listing}):\n{log}")
    return rom.read_bytes()


# --- Verifying ---

def hack_cfg_patches(include_commented):
    """The 'p address value' lines of Hack.cfg's [macro] section, as {address: word}."""
    patches = {}
    for line in HACK_CFG.read_text().splitlines():
        patch = re.match(r"(;?)p ([0-9a-fA-F]+) ([0-9a-fA-F]+)", line)
        if patch and (include_commented or not patch[1]):
            patches[int(patch[2], 16)] = int(patch[3], 16)
    return patches


def apply_patches(rom, patches):
    """The ROM with each {address: word} put in."""
    patched = bytearray(rom)
    for address, word in patches.items():
        start = (address - ROM_START) * WORD_BYTES
        patched[start:start + WORD_BYTES] = word.to_bytes(WORD_BYTES, "big")
    return bytes(patched)


def changed_addresses(before, after):
    """Every address whose word differs between two ROMs of the same size."""
    return [ROM_START + start // WORD_BYTES for start in range(0, len(before), WORD_BYTES)
            if before[start:start + WORD_BYTES] != after[start:start + WORD_BYTES]]


def expected_roms(retail, tronbin_path):
    """(what is checked, mods, the exact ROM they must give) for each ROM that is known.

    The checks against tron.bin and Hack.cfg are left out if those optional files aren't here."""
    checks = [("no mods == retail ROM", [], retail)]
    if file_sha1(tronbin_path) == TRONBIN_SHA1:
        checks.append(("tron.bin branch == tron.bin", ["MOD_TRONBIN_BRANCH"],
                       tronbin_path.read_bytes()))
    if HACK_CFG.exists():
        checks.append(("Hack.cfg preset == retail + Hack.cfg", HACK_PRESET,
                       apply_patches(retail, hack_cfg_patches(include_commented=False))))
        checks.append(("preset + commented lines == retail + all Hack.cfg lines", HACK_CFG_MODS,
                       apply_patches(retail, hack_cfg_patches(include_commented=True))))
    checks.append(("Tron speed == retail + its 5 words", ["MOD_TRON_SPEED"],
                   apply_patches(retail, TRON_SPEED_WORDS)))
    checks.append(("open gap == retail + its 2 words", ["MOD_RECOG_OPEN_GAP"],
                   apply_patches(retail, OPEN_GAP_WORDS)))
    return checks


def wall_slide_stays_in_place(retail):
    """Whether the wall slide changes nothing outside its two blocks of code."""
    rom = assemble(["MOD_WALL_SLIDE"], "verify")
    return len(rom) == len(retail) and all(
        any(first <= address <= last for first, last in WALL_SLIDE_BLOCKS)
        for address in changed_addresses(retail, rom))


def verify(log=print):
    """Check that the source gives the known ROMs and that every mod assembles.

    Passes a PASS or FAIL line to log for each check, and returns whether all passed."""
    paths = load_settings()[0]
    retail = Path(paths["retail_rom"]).read_bytes()
    if sha1(retail) != RETAIL_SHA1:
        raise RuntimeError(f"retail ROM hash mismatch: {paths['retail_rom']}")

    results = []

    def record(passed, name):
        results.append(passed)
        log(f"{'PASS' if passed else 'FAIL'}  {name}")

    for name, mods, expected in expected_roms(retail, Path(paths["tronbin_rom"])):
        record(assemble(mods, "verify") == expected, name)
    record(wall_slide_stays_in_place(retail), "wall slide changes only its two code blocks")
    for symbol in MOD_NAMES:
        assemble([symbol], "verify")        # Raises an error if it doesn't assemble.
    record(True, f"each of the {len(MOD_NAMES)} mods assembles on its own")
    return all(results)


# --- Playing ---

# jzIntv's controller flags for every run; tron.kbd says what each input does.
#   Axes, as SDL numbers an Xbox controller's: 0 and 1 are the left stick, 2 the left trigger,
#   3 and 4 the right stick, 5 the right trigger.
#   noac turns off autocentering.  On Windows it drifts while a stick is held, and then a released
#   stick still reads as pushed.
#   js0b claims the right stick only so that tron.kbd can unbind it: jzIntv doesn't release a
#   direction when the stick slides into the next one, which jams the keypad.  right_stick.py
#   presses the throw keys instead.
CONTROLLER_ARGS = ["--js0a=noac",
                   "--js0b=xaxis=3,yaxis=4,noac",
                   f"--kbdhackfile={Path(__file__).with_name('tron.kbd')}"]

DESKTOPHORZRES, DESKTOPVERTRES = 118, 117       # For the Windows call GetDeviceCaps.


def desktop_size():
    """The desktop's (width, height) in real pixels, whatever Windows' display scaling."""
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    screen = user32.GetDC(None)
    try:
        return (gdi32.GetDeviceCaps(screen, DESKTOPHORZRES),
                gdi32.GetDeviceCaps(screen, DESKTOPVERTRES))
    finally:
        user32.ReleaseDC(None, screen)


def jzintv_args(options=None, frameless=False):
    """jzIntv's flags for the display, the smoothing and the controller.

    frameless is for full screen: it asks for a window as big as the desktop, which
    game_window.fill_screen() then takes the frame off."""
    options = options or load_options()
    size = DISPLAYS[options["display"]]
    full_screen = size is None
    if full_screen:
        width, height = desktop_size()
        size = f"{width}x{height}"
    own_full_screen = full_screen and not frameless
    return [f"-z{size}",
            "-f1" if own_full_screen else "-f0",
            f"--prescale={SMOOTHING[options['smoothing']]}",
            *CONTROLLER_ARGS]


def start_right_stick(jzintv):
    """Run right_stick.py beside a jzIntv process; it ends when jzIntv does."""
    script = Path(__file__).with_name("right_stick.py")
    return subprocess.Popen([sys.executable, str(script), str(jzintv.pid)],
                            creationflags=subprocess.CREATE_NO_WINDOW)


def run(paths=None, rom=None, options=None, frameless=False):
    """Start the game, with the right-stick helper if that is on; returns jzIntv's process."""
    paths = paths or load_settings()[0]
    options = options or load_options()
    rom = rom or BUILD / "tron_mod.bin"

    hd_art = options["hd_art"] == "1"
    emulator = "jzintv_test" if hd_art else EMULATORS[options["emulator"]]
    problems = check_paths(paths)
    for name in (emulator, "hd_pack") if hd_art else (emulator,):
        if problems[name]:
            chosen = paths.get(name) or "nothing chosen"
            raise RuntimeError(f"{name}: {problems[name]} ({chosen})")

    bios = Path(paths["bios"])
    command = [str(Path(paths[emulator]) / "jzintv.exe"), *jzintv_args(options, frameless),
               "-e", str(bios / "exec.bin"), "-g", str(bios / "grom.bin"), str(rom)]
    environment = {**os.environ, "JZINTV_HD_PACK": paths["hd_pack"]} if hd_art else None
    # The launcher has no console for jzIntv to print to, so don't let jzIntv open one.
    flags = subprocess.CREATE_NO_WINDOW if sys.stdout is None else 0
    jzintv = subprocess.Popen(command, cwd=BUILD, env=environment, creationflags=flags)
    if options["right_stick"] == "1":
        start_right_stick(jzintv)
    return jzintv


# --- From a shell ---

def mods_from_argument(text):
    """The MOD_* symbols for --mods: 'hack', 'none' or names with commas between them."""
    presets = {"hack": HACK_PRESET, "none": []}
    if text.lower() in presets:
        return presets[text.lower()]
    return [name.strip() for name in text.split(",")]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["verify", "build", "run"])
    parser.add_argument("--mods", help="comma-separated MOD_* names, 'hack', or 'none' "
                        "(default: last selection in tron_settings.ini)")
    parser.add_argument("--run", action="store_true", help="start jzIntv after building")
    args = parser.parse_args()
    play = args.action == "run" or args.run

    paths, mods = load_settings()
    problems = check_paths(paths)
    needed = ["jzintv", "retail_rom"] + (["bios"] if play else [])
    not_ready = [f"{name}: {problems[name]} ({paths[name]})" for name in needed if problems[name]]
    if not_ready:
        sys.exit("Files not ready (set them in the launcher or tron_settings.ini [paths]):\n  "
                 + "\n  ".join(not_ready))

    if args.action == "verify":
        sys.exit(0 if verify() else 1)
    if args.action == "build":
        if args.mods:
            mods = mods_from_argument(args.mods)
        assemble(mods, paths=paths)
        save_settings(paths, mods)
        print("built build/tron_mod.bin with:", ", ".join(mods) or "no mods")
    if play:
        run(paths)


if __name__ == "__main__":
    main()

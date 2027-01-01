"""Make a folder that plays TRON on another Windows PC, such as a handheld, with nothing to install.

    py -3 tools/make_portable.py <folder> [--pack <pack.jzhd>] [--python <embeddable Python zip>]

It holds the emulator, the BIOS, a ROM with the mods last saved by the launcher, the controls and a
small Python for the right stick.  --pack adds HD art and needs the launcher's test build.  The
folder holds game files, so keep it private.  An existing folder is only replaced if this script
made it.
"""
import argparse
import hashlib
import shutil
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tron_build as tb  # noqa: E402

TOOLS = Path(__file__).resolve().parent
# From python.org/ftp/python/3.11.9.
PYTHON_ZIP = tb.ROOT.parent / "tools" / "downloads" / "python" / "python-3.11.9-embed-amd64.zip"
PYTHON_SHA256 = "009d6bf7e3b2ddca3d784fa09f90fe54336d5b60f0e0f305c37f400bf83cfd3b"
MARK = "made by make_portable.txt"

START = """@echo off
start "" "%~dp0game\\python\\pythonw.exe" "%~dp0game\\portable_play.py"
"""
README = """TRON Deadly Discs, portable copy.

Copy this whole folder to the other PC, then double-click "Play TRON.bat".
Left stick moves, right stick or D-pad throws, A blocks.
The View button (to the left of the screen on a ROG Ally) quits.
On a ROG Ally, set the control mode to Gamepad in Armoury Crate.
Quit Steam first, or turn off Steam Input.

Mods in this copy: {mods}

This folder holds the game and the Intellivision BIOS: do not share it publicly.
"""


def file_problem(path, sha256):
    """What is wrong with a downloaded file, or "" if it is the expected one."""
    if not path.is_file():
        return f"not found: {path}"
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha256:
        return f"{path.name} is not the expected file (SHA-256 mismatch)"
    return ""


def make(folder, pack, python_zip):
    """Check everything that is needed, then fill the folder."""
    paths, mods = tb.load_settings()
    emulator = "jzintv_test" if pack else "jzintv"
    problems = tb.check_paths(paths)
    errors = [f"{key}: {problems[key]}" for key in ("bios", "retail_rom", "jzintv", emulator)
              if problems[key]]
    if pack and not pack.is_file():
        errors.append(f"pack not found: {pack}")
    python_problem = file_problem(python_zip, PYTHON_SHA256)
    if python_problem:
        errors.append(python_problem)
    if folder.exists() and not (folder / MARK).is_file():
        errors.append(f"{folder} already exists and was not made by this script")
    if errors:
        sys.exit("ERROR:\n  " + "\n  ".join(errors))

    rom = tb.assemble(mods, "portable", paths=paths)
    if folder.exists():
        shutil.rmtree(folder)
    game = folder / "game"
    game.mkdir(parents=True)
    (folder / MARK).write_text("make_portable.py replaces this folder when run again.\n")
    shutil.copy(Path(paths[emulator]) / "jzintv.exe", game)
    for name in ("exec.bin", "grom.bin"):
        shutil.copy(Path(paths["bios"]) / name, game)
    (game / "tron.bin").write_bytes(rom)
    shutil.copy(tb.BUILD / "portable.cfg", game / "tron.cfg")   # Where the ROM goes in memory.
    for name in ("portable_play.py", "right_stick.py", "tron.kbd"):
        shutil.copy(TOOLS / name, game)
    if pack:
        shutil.copy(pack, game / "pack.jzhd")
    with zipfile.ZipFile(python_zip) as archive:
        archive.extractall(game / "python")
    (folder / "Play TRON.bat").write_text(START)
    (folder / "README.txt").write_text(README.format(mods=", ".join(mods) or "none"))
    size = sum(path.stat().st_size for path in folder.rglob("*") if path.is_file())
    print(f"{folder}: {size / 1e6:.0f} MB, mods: {', '.join(mods) or 'none'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--pack", type=Path, help="a compiled art pack (pack.jzhd)")
    parser.add_argument("--python", type=Path, default=PYTHON_ZIP, help="the embeddable Python zip")
    args = parser.parse_args()
    make(args.folder.resolve(), args.pack, args.python)


if __name__ == "__main__":
    main()

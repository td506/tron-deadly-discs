"""Make the master folder for playing on a handheld PC with the launcher and all the mods.

    py -3 tools/make_handheld.py <folder> [--pack <pack.jzhd>]

Put the folder on a shared folder at home.  On the handheld, open it and run "Install TRON.bat"
once; after that the desktop shortcut starts the launcher and fetches whatever changed here
(handheld.py).  It starts with the mods and look last saved by the launcher on this PC.

It holds the game, the BIOS, the emulators and a small Python with Tk, so keep it private.  An
existing folder is only replaced if this script made it.
"""
import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tron_build as tb  # noqa: E402
from make_portable import PYTHON_SHA256, PYTHON_ZIP, file_problem  # noqa: E402

TOOLS = Path(__file__).resolve().parent
TK_MSI = PYTHON_ZIP.with_name("python-3.11.9-amd64-tcltk.msi")  # python.org/ftp/python/3.11.9/amd64
TK_SHA256 = "c8845743fb77abec0f01faa823bf3300e2113ef344758fc36360fee3dd71a8a8"
MARK = "made by make_handheld.txt"
# What the launcher needs from tools/ and src/, for this folder and for make_package.py's download.
LAUNCHER_FILES = ("tron_launcher.py", "launcher_style.py", "launcher_scene.py", "tron_build.py",
                  "game_files.py", "right_stick.py", "previews.py", "disasm.py", "pad.py",
                  "game_window.py", "tron.kbd")
SOURCE_FILES = ("mods.asm", "labels.txt", "coverage.txt")

INSTALL = """@echo off
set "TRON=%LOCALAPPDATA%\\TRON Deadly Discs"
echo Copying TRON Deadly Discs to this PC...
robocopy "%~dp0app" "%TRON%" /E /R:2 /W:2 /NFL /NDL /NJH /NJS /NP
if errorlevel 8 goto failed
start "" "%TRON%\\python\\pythonw.exe" "%TRON%\\tools\\handheld.py" --install "%~dp0."
exit /b 0
:failed
echo.
echo It could not be copied. Close TRON if it is open, then run this again.
pause
exit /b 1
"""
README = """TRON Deadly Discs for a handheld PC.

Run "Install TRON.bat" once. It copies the game to this PC, puts a TRON icon on the desktop and
opens the launcher. The icon fetches anything new from this folder each time it starts, and plays
without it when this folder can't be reached.

In the launcher: LB and RB change page, the D-pad or left stick moves, A picks, Start plays.
In the game: left stick moves, right stick or D-pad throws, A blocks, View quits.
The handheld's controls must be in gamepad mode. Quit Steam first, or turn off Steam Input.

To remove it, delete the icon and %LOCALAPPDATA%\\TRON Deadly Discs.

This folder holds the game and the Intellivision BIOS: do not share it publicly.
"""


def add_python(folder):
    """Put a small Python in the folder: the embeddable one plus Tk, which it comes without."""
    with zipfile.ZipFile(PYTHON_ZIP) as archive:
        archive.extractall(folder)
    with tempfile.TemporaryDirectory(dir=tb.BUILD) as work:
        # /a only unpacks the files; nothing is installed on this PC.
        subprocess.run(f'msiexec /a "{TK_MSI}" /qn TARGETDIR="{work}"', check=True)
        unpacked = Path(work)
        for path in (unpacked / "DLLs").iterdir():
            if path.suffix in (".pyd", ".dll"):
                shutil.copy(path, folder)
        shutil.copytree(unpacked / "Lib" / "tkinter", folder / "Lib" / "tkinter",
                        ignore=shutil.ignore_patterns("test", "__pycache__"))
        shutil.copytree(unpacked / "tcl", folder / "tcl",
                        ignore=shutil.ignore_patterns("demos", "*.lib", "*.sh", "tix*", "nmake"))
    search_path = folder / "python311._pth"     # Lists the only places this Python looks in.
    search_path.write_text("Lib\n" + search_path.read_text())


def icon():
    """The launcher's lit disc as a .ico: one 256-pixel PNG."""
    cyan, navy, pink, white = (127, 224, 238), (28, 20, 70), (255, 47, 110), (255, 255, 255)
    rings = (122, cyan), (97, navy), (74, pink), (31, white)        # (radius, color).
    rows = b""
    for y in range(256):
        rows += b"\0"                   # Each row of a PNG starts with its filter: none.
        for x in range(256):
            distance = ((x - 127.5) ** 2 + (y - 127.5) ** 2) ** 0.5
            inside = [color for radius, color in rings if distance <= radius]
            rows += bytes((*inside[-1], 255)) if inside else bytes(4)

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 256, 256, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))
    return struct.pack("<HHHBBBBHHII", 0, 1, 1, 0, 0, 0, 0, 1, 32, len(png), 22) + png


def make(folder, pack):
    """Check everything that is needed, then fill the folder."""
    paths, mods = tb.load_settings()
    options = tb.load_options()
    problems = tb.check_paths(paths)
    errors = [f"{key}: {problems[key]}" for key in ("bios", "retail_rom", "jzintv", "jzintv_test")
              if problems[key]]
    errors += filter(None, (file_problem(PYTHON_ZIP, PYTHON_SHA256),
                            file_problem(TK_MSI, TK_SHA256)))
    if pack and not pack.is_file():
        errors.append(f"pack not found: {pack}")
    if folder.exists() and not (folder / MARK).is_file():
        errors.append(f"{folder} already exists and was not made by this script")
    if errors:
        sys.exit("ERROR:\n  " + "\n  ".join(errors))

    tb.assemble(mods, "handheld", paths=paths)          # Also makes src/tron.asm if need be.
    if folder.exists():
        shutil.rmtree(folder)
    app = folder / "app"
    rom = Path(tb.DEFAULT_PATHS["retail_rom"]).relative_to(tb.ROOT)
    for name in ("tools", "src", "bios", "art", "jzintv/bin", "jzintv-hd/bin", rom.parent):
        (app / name).mkdir(parents=True)
    (folder / MARK).write_text("make_handheld.py replaces this folder when run again.\n")
    for name in (*LAUNCHER_FILES, "handheld.py"):
        shutil.copy(TOOLS / name, app / "tools")
    for name in (*SOURCE_FILES, "tron.asm"):
        shutil.copy(tb.SRC / name, app / "src")
    for name in ("exec.bin", "grom.bin"):
        shutil.copy(Path(paths["bios"]) / name, app / "bios")
    shutil.copy(paths["retail_rom"], app / rom)
    for name in ("jzintv.exe", "as1600.exe", "dis1600.exe", "SDL2.dll"):
        shutil.copy(Path(paths["jzintv"]) / name, app / "jzintv" / "bin")
    shutil.copy(Path(paths["jzintv_test"]) / "jzintv.exe", app / "jzintv-hd" / "bin")
    if pack:
        shutil.copy(pack, app / "art" / "pack.jzhd")
    if (tb.ROOT / "art" / "boxart.png").is_file():
        shutil.copy(tb.ROOT / "art" / "boxart.png", app / "art")
    add_python(app / "python")
    (app / "tron.ico").write_bytes(icon())
    options = {**options, "display": "Fullscreen", "hd_art": "1" if pack else "0"}
    first_settings = {"mods": mods, "options": options}
    (app / "first_settings.json").write_text(json.dumps(first_settings, indent=1))

    (folder / "README.txt").write_text(README)
    (folder / "Install TRON.bat").write_bytes(INSTALL.replace("\n", "\r\n").encode("ascii"))
    files = {path.relative_to(app).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
             for path in sorted(app.rglob("*")) if path.is_file()}
    (folder / "files.json").write_text(json.dumps(files, indent=1))
    size = sum(path.stat().st_size for path in folder.rglob("*") if path.is_file())
    print(f"{folder}: {len(files)} files, {size / 1e6:.0f} MB, mods: {', '.join(mods) or 'none'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--pack", type=Path, help="a compiled art pack (pack.jzhd)")
    args = parser.parse_args()
    make(args.folder.resolve(), args.pack)


if __name__ == "__main__":
    main()

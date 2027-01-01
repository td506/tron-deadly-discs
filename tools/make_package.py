"""Make the download for new players: unzip it, add your own game files, play.

    py -3 tools/make_package.py <folder>      an empty or new folder

The folder gets three files: the download, the source of the changed jzIntv in it (the GPL asks
for that), and the SHA-256 of both.

The download holds the launcher, a small Python with Tk, jzIntv and the NEON art.  Only the files
named here go in, and check_no_game_files() looks through the result, so that none of your own game
files can slip in.  NEON and the source come from jzintv-hd's tools/make_release.py.
"""
import hashlib
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tron_build as tb  # noqa: E402
from game_files import DROP_FOLDER_NAME, GAME_FILES  # noqa: E402
from make_handheld import (LAUNCHER_FILES, SOURCE_FILES, TK_MSI, TK_SHA256,  # noqa: E402
                           add_python)
from make_portable import PYTHON_SHA256, PYTHON_ZIP, file_problem  # noqa: E402

GAME_FOLDER_NAME = "TRON Deadly Discs"          # What the download unpacks to.
DOWNLOAD_NAME = "TRON-Deadly-Discs-Windows.zip"
MAKE_NEON_RELEASE = tb.ROOT.parent / "jzintv-hd" / "tools" / "make_release.py"
NEON_NAME, NEON_SOURCE_NAME = "TRON-NEON-Windows.zip", "TRON-NEON-Source.zip"   # What it makes.

ASSEMBLER_SHA256 = {    # From jzIntv 20200712, the win32 SDL2 build.
    "as1600.exe": "1fc7a30e9ff6c6dc5350fc435e04fc5d83ec654d3a9033b482104d7f6c38c4e8",
    "dis1600.exe": "f993780b501e95122460e44aec35d57d92b0b5466fb64cecf6d6e3969bd4551a",
}

START = """@echo off
if not exist "%~dp0app\\python\\pythonw.exe" goto zipped
start "" "%~dp0app\\python\\pythonw.exe" "%~dp0app\\tools\\tron_launcher.py"
exit /b
:zipped
echo Unpack the whole zip into a folder first, then start Play TRON.bat from there.
pause
"""

README = f"""TRON Deadly Discs, modernized (unofficial)

1. Put your own copies of these three files into the folder "{DROP_FOLDER_NAME}".
   Any file name will do, and zips are fine too.
     - the Intellivision Executive ROM (often exec.bin)
     - the Intellivision Graphics ROM (often grom.bin)
     - the TRON Deadly Discs cartridge (Mattel, 1981)
2. Double-click "Play TRON.bat" and press PLAY.

If Windows says it protected your PC, choose More info, then Run anyway.

Xbox controller: left stick moves, right stick or D-pad throws, A blocks,
View quits.
Keyboard: arrow keys move, number keys throw, 5 blocks.
Quit Steam first, or turn off Steam Input for Xbox controllers.

No game and no BIOS files are included. To remove everything, delete this folder.
Help, source and licenses: https://github.com/td506/tron-deadly-discs
"""

FIRST_OPTIONS = {
    "smoothing": "Off (sharp pixels)",
    "right_stick": "1",
    "emulator": "Stock jzIntv",
    "hd_art": "1",
}


def first_settings():
    """The tron_settings.ini a new player starts with: NEON, and no mods.

    The display is left out, so that the launcher can choose one that fits the screen."""
    mods = [f"{symbol} = 0" for symbol in tb.MOD_NAMES]
    options = [f"{name} = {value}" for name, value in FIRST_OPTIONS.items()]
    return "\n".join(["[mods]", *mods, "", "[options]", *options, ""])


def add_launcher(app):
    """The launcher's scripts, what it builds the mods from, and its first settings."""
    for name in ("tools", "src"):
        (app / name).mkdir(parents=True)
    for name in LAUNCHER_FILES:
        shutil.copy(tb.ROOT / "tools" / name, app / "tools")
    for name in SOURCE_FILES:
        shutil.copy(tb.SRC / name, app / "src")
    shutil.copy(tb.ROOT / "LICENSE", app)
    (app / "tron_settings.ini").write_text(first_settings())


def add_jzintv(app, neon_zip):
    """NEON's jzIntv and art, and the assembler and disassembler from the released jzIntv."""
    with zipfile.ZipFile(neon_zip) as archive:
        archive.extractall(app)                 # As app/neon.
    programs = app / "jzintv" / "bin"
    programs.mkdir(parents=True)
    released = Path(tb.load_settings()[0]["jzintv"])
    for name, sha256 in ASSEMBLER_SHA256.items():
        problem = file_problem(released / name, sha256)
        if problem:
            sys.exit(f"ERROR: {problem}")
        shutil.copy(released / name, programs)
    # Without an art pack NEON's jzIntv plays just like the released one, so it serves as both.
    shutil.copy(app / "neon" / "jzintv.exe", programs)
    shutil.copy(app / "neon" / "COPYING.txt", app / "jzintv")


def add_launcher_python(python):
    """A small Python that also looks in the launcher's tools folder for modules."""
    add_python(python)
    shutil.rmtree(python / "tcl" / "tcl8.6" / "tzdata")     # 600 files of time zones, not needed.
    with (python / "python311._pth").open("a") as search_path:
        search_path.write("\n..\\tools\n")


def fill(game_folder, neon_zip):
    """Put everything that the download unpacks to in a folder."""
    app = game_folder / "app"
    add_launcher(app)
    add_jzintv(app, neon_zip)
    add_launcher_python(app / "python")

    drop_folder = game_folder / DROP_FOLDER_NAME
    drop_folder.mkdir()
    (drop_folder / "Put your three game files here.txt").write_text(README)
    (game_folder / "READ ME FIRST.txt").write_text(README)
    (game_folder / "Play TRON.bat").write_bytes(START.replace("\n", "\r\n").encode("ascii"))


def check_no_game_files(folder):
    """Stop if a game or BIOS file is in there under any name, or the game's disassembly."""
    forbidden = {*GAME_FILES, tb.TRONBIN_SHA1}
    for path in folder.rglob("*"):
        if path.name == "tron.asm" or tb.file_sha1(path) in forbidden:
            sys.exit(f"ERROR: {path} is a game file")


def zip_folder(folder, destination):
    """Zip a folder, with its own name at the top."""
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(folder.rglob("*")):
            archive.write(path, path.relative_to(folder.parent))


def write_checksums(folder):
    """Write SHA256SUMS.txt for the zips in a folder, and print their sizes."""
    lines = []
    for path in sorted(folder.glob("*.zip")):
        lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
        print(f"{path.stat().st_size:>12,}  {path.name}")
    (folder / "SHA256SUMS.txt").write_bytes("".join(lines).encode())


def main(folder):
    """Check everything that is needed, then make the three files."""
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    errors = [*filter(None, (file_problem(PYTHON_ZIP, PYTHON_SHA256),
                             file_problem(TK_MSI, TK_SHA256)))]
    if any(folder.iterdir()):
        errors.append(f"{folder} is not empty")
    if errors:
        sys.exit("ERROR:\n  " + "\n  ".join(errors))

    tb.BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tb.BUILD) as work:
        neon, game_folder = Path(work) / "neon", Path(work) / GAME_FOLDER_NAME
        subprocess.run([sys.executable, str(MAKE_NEON_RELEASE), str(neon)], check=True,
                       stdout=subprocess.DEVNULL)
        fill(game_folder, neon / NEON_NAME)
        check_no_game_files(game_folder)
        zip_folder(game_folder, folder / DOWNLOAD_NAME)
        shutil.copy(neon / NEON_SOURCE_NAME, folder)
    write_checksums(folder)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

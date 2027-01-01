"""Make the download for new players: unzip it, add your own game files, play.

    py -3 tools/make_package.py <folder>      an empty or new folder

It holds the launcher, a small Python with Tk, jzIntv and the NEON art, and no game or BIOS file:
everything in it is listed here or checked, so nothing of yours can slip in.  The NEON part comes
from jzintv-hd's tools/make_release.py, which also makes the source zip that goes beside this
download (jzIntv is GPL).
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
from make_handheld import TK_MSI, TK_SHA256, add_python, check  # noqa: E402
from make_portable import PYTHON_SHA256, PYTHON_ZIP  # noqa: E402

TOP = "TRON Deadly Discs"
NAME = "TRON-Deadly-Discs-Windows.zip"
NEON_RELEASE = tb.ROOT.parent / "jzintv-hd" / "tools" / "make_release.py"
SCRIPTS = ("tron_launcher.py", "launcher_style.py", "launcher_scene.py", "tron_build.py",
           "right_stick.py", "previews.py", "disasm.py", "pad.py", "game_window.py", "tron.kbd")
SOURCES = ("mods.asm", "labels.txt", "coverage.txt")
JZINTV_SHA256 = {       # From jzIntv 20200712, win32-sdl2.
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

1. Put your own copies of these three files into the folder "{tb.DROP_NAME}".
   Any file name will do, and zips are fine too.
     - the Intellivision Executive ROM (often exec.bin)
     - the Intellivision Graphics ROM (often grom.bin)
     - the TRON Deadly Discs cartridge (Mattel, 1981)
2. Double-click "Play TRON.bat" and press PLAY.

If Windows says it protected your PC, choose More info, then Run anyway.

Xbox controller: left stick moves, right stick or D-pad throws, A blocks.
Keyboard: arrow keys move, number keys throw, 5 blocks.
Quit Steam first, or turn off Steam Input for Xbox controllers.

No game and no BIOS files are included. To remove everything, delete this folder.
Help, source and licenses: https://github.com/td506/tron-deadly-discs
"""
SETTINGS = """[mods]
MODS

[options]
display = Window 3x (960 x 600)
smoothing = Off (sharp pixels)
right_stick = 1
emulator = Stock jzIntv
hd_art = 1
"""


def fill(top, neon_zip):
    """Put the download's files in a folder."""
    app = top / "app"
    for name in ("tools", "src", "jzintv/bin"):
        (app / name).mkdir(parents=True)
    for name in SCRIPTS:
        shutil.copy(tb.ROOT / "tools" / name, app / "tools")
    for name in SOURCES:
        shutil.copy(tb.SRC / name, app / "src")
    shutil.copy(tb.ROOT / "LICENSE", app)
    with zipfile.ZipFile(neon_zip) as archive:
        archive.extractall(app)
    jzintv = Path(tb.load_settings()[0]["jzintv"])
    for name, sha256 in JZINTV_SHA256.items():
        problem = check(jzintv / name, sha256)
        if problem:
            sys.exit(f"ERROR: {problem}")
        shutil.copy(jzintv / name, app / "jzintv" / "bin")
    # The changed jzIntv plays exactly like the released one without an art pack, so it is both.
    shutil.copy(app / "neon" / "jzintv.exe", app / "jzintv" / "bin")
    shutil.copy(app / "neon" / "COPYING.txt", app / "jzintv")
    add_python(app / "python")
    shutil.rmtree(app / "python" / "tcl" / "tcl8.6" / "tzdata")     # 600 files of time zones.
    with (app / "python" / "python311._pth").open("a") as search:
        search.write("\n..\\tools\n")          # This Python doesn't look beside the script.
    mods = "\n".join(f"{name} = 0" for name in tb.MOD_NAMES)
    (app / "tron_settings.ini").write_text(SETTINGS.replace("MODS\n", mods + "\n"))
    (top / tb.DROP_NAME).mkdir()
    (top / tb.DROP_NAME / "Put your three game files here.txt").write_text(README)
    (top / "READ ME FIRST.txt").write_text(README)
    (top / "Play TRON.bat").write_bytes(START.replace("\n", "\r\n").encode("ascii"))


def check_clean(top):
    """Stop if one of the game's files is in there, whatever its name."""
    for path in top.rglob("*"):
        if path.is_file():
            found = tb.sha1(path.read_bytes())
            if found in tb.GAME_FILES or found == tb.TRONBIN_SHA1 or path.name == "tron.asm":
                sys.exit(f"ERROR: {path} is a game file")


def main(folder):
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    problems = [p for p in (check(PYTHON_ZIP, PYTHON_SHA256), check(TK_MSI, TK_SHA256)) if p]
    if any(folder.iterdir()):
        problems.append(f"{folder} is not empty")
    if problems:
        sys.exit("ERROR:\n  " + "\n  ".join(problems))
    tb.BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tb.BUILD) as work:
        neon, top = Path(work) / "neon", Path(work) / TOP
        subprocess.run([sys.executable, str(NEON_RELEASE), str(neon)], check=True,
                       stdout=subprocess.DEVNULL)
        fill(top, neon / "TRON-NEON-Windows.zip")
        check_clean(top)
        with zipfile.ZipFile(folder / NAME, "w", zipfile.ZIP_DEFLATED) as out:
            for path in sorted(top.rglob("*")):
                out.write(path, path.relative_to(top.parent))
        shutil.copy(neon / "TRON-NEON-Source.zip", folder)
    files = sorted(folder.glob("*.zip"))
    sums = "".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
                   for path in files)
    (folder / "SHA256SUMS.txt").write_bytes(sums.encode())
    for path in files:
        print(f"{path.stat().st_size:>12,}  {path.name}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

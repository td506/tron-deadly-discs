"""Start TRON from a folder made by make_portable.py, full screen, and drive the right stick.

Every path is relative to this file, so the folder works anywhere.
"""
import ctypes
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import right_stick  # noqa: E402

NEEDED = ("jzintv.exe", "exec.bin", "grom.bin", "tron.bin", "tron.kbd")
PACK = HERE / "pack.jzhd"       # Optional HD art.

DESKTOPHORZRES, DESKTOPVERTRES = 118, 117       # For the Windows call GetDeviceCaps.
MB_ICONERROR = 0x10


def desktop_size():
    """The desktop's (width, height) in real pixels, whatever Windows' display scaling."""
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    screen = user32.GetDC(None)
    try:
        return (gdi32.GetDeviceCaps(screen, DESKTOPHORZRES),
                gdi32.GetDeviceCaps(screen, DESKTOPVERTRES))
    finally:
        user32.ReleaseDC(None, screen)


def play():
    """Start the game and press its throw keys until it ends."""
    missing = [name for name in NEEDED if not (HERE / name).is_file()]
    if missing:
        raise RuntimeError(f"missing from {HERE}: {', '.join(missing)}")
    # Scaled displays, common on handhelds, must not shrink or blur the picture.
    environment = {**os.environ, "__COMPAT_LAYER": "HIGHDPIAWARE"}
    if PACK.is_file():
        environment["JZINTV_HD_PACK"] = str(PACK)
    width, height = desktop_size()
    command = [str(HERE / "jzintv.exe"), f"-z{width}x{height}", "-f1", "--prescale=0",
               "--js0a=noac", "--js0b=xaxis=3,yaxis=4,noac",    # Explained in tron_build.py.
               f"--kbdhackfile={HERE / 'tron.kbd'}",
               "-e", str(HERE / "exec.bin"), "-g", str(HERE / "grom.bin"), str(HERE / "tron.bin")]
    with open(HERE / "last_run.log", "wb") as log:
        game = subprocess.Popen(command, cwd=HERE, env=environment, stdout=log,
                                stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    right_stick.main(game.pid)      # Until the game ends.


if __name__ == "__main__":
    try:
        play()
    except Exception as error:
        ctypes.windll.user32.MessageBoxW(None, str(error), "TRON Deadly Discs", MB_ICONERROR)
        sys.exit(1)

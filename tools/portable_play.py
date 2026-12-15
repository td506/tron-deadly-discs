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


def desktop_size():
    """Physical desktop resolution, whatever the Windows scaling setting."""
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    dc = user32.GetDC(None)
    try:
        return gdi32.GetDeviceCaps(dc, 118), gdi32.GetDeviceCaps(dc, 117)  # DESKTOPHORZRES/VERTRES
    finally:
        user32.ReleaseDC(None, dc)


def play():
    missing = [name for name in NEEDED if not (HERE / name).is_file()]
    if missing:
        raise RuntimeError(f"missing from {HERE}: {', '.join(missing)}")
    # Scaled displays, common on handhelds, must not shrink or blur the picture.
    env = {**os.environ, "__COMPAT_LAYER": "HIGHDPIAWARE"}
    if PACK.is_file():
        env["JZINTV_HD_PACK"] = str(PACK)
    args = [str(HERE / "jzintv.exe"), "-z%dx%d" % desktop_size(), "-f1", "--prescale=0",
            "--js0a=noac", "--js0b=xaxis=3,yaxis=4,noac",
            f"--kbdhackfile={HERE / 'tron.kbd'}",
            "-e", str(HERE / "exec.bin"), "-g", str(HERE / "grom.bin"), str(HERE / "tron.bin")]
    with open(HERE / "last_run.log", "wb") as log:
        game = subprocess.Popen(args, cwd=HERE, env=env, stdout=log, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    right_stick.main(game.pid)      # Until the game ends.


if __name__ == "__main__":
    try:
        play()
    except Exception as error:
        ctypes.windll.user32.MessageBoxW(None, str(error), "TRON Deadly Discs", 0x10)
        sys.exit(1)

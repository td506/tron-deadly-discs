"""Screenshots for the launcher, taken from the player's own game.

The jzIntv that comes with NEON plays a short scripted game without a window, once as it is and once
with the HD art.  The pictures stay in build/, which git ignores.
"""
import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import tron_build as tb

FOLDER = tb.BUILD / "previews"
SIZE = 640, 400         # The HD pictures.  The original ones are half that, to be shown doubled.
EVERY = 60              # Frames between screenshots,
WANTED = (2, 11, 13, 22, 26, 30)        # and which of them the launcher shows, counted from 0.

# The frame at which each key goes down (+) or up (-): past the title, through the menu, then some
# running and throwing.
KEYS = """300 +UP
308 -UP
330 +1
338 -1
360 +LSHIFT
368 -LSHIFT
390 +RSHIFT
398 -RSHIFT
520 +RIGHT
570 -RIGHT
600 +6
606 -6
700 +DOWN
740 -DOWN
820 +4
826 -4
900 +LEFT
960 -LEFT
1100 +9
1106 -9
1200 +UP
1240 -UP
1400 +1
1406 -1
1500 +RIGHT
1560 -RIGHT
1700 +3
1706 -3
"""
INSTRUCTIONS = 1875 * EVERY             # About as many as the game runs in that many frames.


def stamp(paths, pack):
    """Changes when the emulator, ROM or pack does, so that old pictures are not reused."""
    files = [Path(paths["jzintv_test"]) / "jzintv.exe", Path(paths["retail_rom"])]
    files += [Path(pack)] if pack else []
    facts = [(str(path), path.stat().st_size, path.stat().st_mtime_ns) for path in files]
    return hashlib.sha256(repr((facts, KEYS, SIZE, EVERY)).encode()).hexdigest()[:12]


def previews(paths, pack=None):
    """Paths of the pictures, made first if need be.  A pack gives the same scenes in HD."""
    name = "hd" if pack else "original"
    folder = FOLDER / f"{name}_{stamp(paths, pack)}"
    if not folder.is_dir():
        for old in FOLDER.glob(f"{name}_*"):
            shutil.rmtree(old)
        work = FOLDER / f"new_{name}"
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        play(paths, pack, work)
        pictures = sorted(work.glob("shot*"))
        for path in work.iterdir():
            if path not in pictures or pictures.index(path) not in WANTED:
                path.unlink()
        work.rename(folder)
    return sorted(folder.glob("shot*"))


def play(paths, pack, work):
    """Play the scripted game, saving a screenshot every so often as work/shot*."""
    (work / "keys.txt").write_text(KEYS)
    environment = {name: value for name, value in os.environ.items()
                   if not name.startswith("JZINTV_HD_")}
    environment.update({"SDL_VIDEODRIVER": "dummy",         # No window.
                        "JZINTV_HD_INPUT": str(work / "keys.txt")})
    step = f"r {INSTRUCTIONS}\n"        # The debugger's command to run on.
    if pack:
        environment.update({"JZINTV_HD_PACK": str(pack),
                            "JZINTV_HD_SHOT": str(work / "shot"),
                            "JZINTV_HD_SHOT_EVERY": str(EVERY)})
    else:
        step += "vs\n"                  # And to save a screenshot, as shot0000.gif and so on.
    (work / "run.dbg").write_text(step * (max(WANTED) + 2) + "q\n")
    bios = Path(paths["bios"])
    width, height = SIZE
    command = [str(Path(paths["jzintv_test"]) / "jzintv.exe"), f"-z{width}x{height}",
               "-a0", "-r0",            # No sound, and as fast as it can.
               "-d", f"--script={work / 'run.dbg'}",
               "-e", str(bios / "exec.bin"), "-g", str(bios / "grom.bin"),
               str(paths["retail_rom"])]
    finished = subprocess.run(command, cwd=work, env=environment, capture_output=True, text=True,
                              timeout=120, creationflags=subprocess.CREATE_NO_WINDOW)
    if not any(work.glob("shot*")):
        log = finished.stdout + finished.stderr
        raise RuntimeError("no screenshots were saved:\n" + log[-500:])

"""Measure Tron's running speed on retail and with MOD_TRON_SPEED, from RAM.

Both run under the same scripted input.  Needs jzintv_test in the launcher's settings: a jzintv-hd
build, which plays timed input and opens no window.

    py -3 tools/measure_speed.py
"""
import argparse
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tron_build

SAMPLE = 500            # Debugger instructions between samples: several per frame.
SAMPLES = 18000         # About 5000 frames: past the end of both games so far.
START = ["300 +UP", "308 -UP", "330 +1", "338 -1",
         "360 +LSHIFT", "368 -LSHIFT", "390 +RSHIFT", "398 -RSHIFT"]

# The game's table of moving objects: 8 records of 8 words.
BASE, RECORD_WORDS = 0x031D, 8
OBJECTS = 8
TRON, TRON_DISC, FIRST_ENEMY = 0, 1, 2
IN_USE, X, Y, VELOCITY, SPEED = 0, 2, 3, 4, 7       # Words of a record.  X and Y hold 1/256 pixels.

MIN_RUN = 8             # Frames a steady run must last to count.
CYCLES_PER_FRAME = 14934


def input_script():
    """Start a game, then run back and forth, stopping between legs."""
    lines = list(START)
    frame = 520
    for key in ("RIGHT", "LEFT", "DOWN", "UP") * 6:
        lines += [f"{frame} +{key}", f"{frame + 45} -{key}"]
        frame += 60
    return "\n".join(lines) + "\n"


def run(rom, work, jzintv, paths):
    """Play a ROM with the scripted input; returns the log with a memory dump per sample."""
    (work / "input.txt").write_text(input_script())
    (work / "probe.dbg").write_text(
        f"r {SAMPLE}\nm {BASE:04X} {RECORD_WORDS * OBJECTS:X}\n" * SAMPLES + "q\n")
    bios = Path(paths["bios"])
    try:
        played = subprocess.run([str(jzintv), "-z0", "-a0", "-r0", "-d",
                                 f"--script={work / 'probe.dbg'}",
                                 "-e", str(bios / "exec.bin"), "-g", str(bios / "grom.bin"),
                                 str(rom)],
                                cwd=work, capture_output=True, text=True, timeout=600,
                                env={**os.environ, "SDL_VIDEODRIVER": "dummy",
                                     "JZINTV_HD_INPUT": str(work / "input.txt")})
    except subprocess.TimeoutExpired:
        sys.exit(f"ERROR: {rom.name} did not finish in 10 minutes")
    log = played.stdout + played.stderr
    (work / "run.log").write_text(log)
    if "Exited on user request" not in log:
        sys.exit(f"ERROR: {rom.name} did not finish; see {work / 'run.log'}")
    return log


def parse(log):
    """Every memory dump in the log, as a list of {address: word, "cycle": CPU cycle}."""
    dumps, current, cycle = [], None, 0
    for line in log.splitlines():
        if line.startswith("> m "):
            current = {"cycle": cycle}
            dumps.append(current)
            continue
        found = re.search(r"\s(\d+)$", line)
        if found and not line.startswith(">") and "#" not in line:
            cycle, current = int(found[1]), None
            continue
        found = re.match(r"([0-9A-Fa-f]{4}):([^#]*)#", line)
        if found and current is not None:
            for i, text in enumerate(found[2].split()):
                current[int(found[1], 16) + i] = int(text.rstrip("*"), 16)
    last_word = BASE + RECORD_WORDS * OBJECTS - 1
    return [dump for dump in dumps if last_word in dump]        # Only complete ones.


def word(dump, obj, field):
    return dump[BASE + RECORD_WORDS * obj + field]


def signed(value):
    return value - 0x10000 if value & 0x8000 else value


def frame_of(dump):
    return dump["cycle"] / CYCLES_PER_FRAME


def running_speeds(tron):
    """{(low byte of the speed word, axis): [pixels per frame of each steady run]}.

    A steady run is a stretch of samples where Tron's velocity word stays the same."""
    rates = {}
    start = 0
    for i in range(1, len(tron) + 1):
        first = tron[start]
        if i < len(tron) and word(tron[i], TRON, VELOCITY) == word(first, TRON, VELOCITY):
            continue
        last = tron[i - 1]
        frames = frame_of(last) - frame_of(first)
        if word(first, TRON, VELOCITY) and frames >= MIN_RUN:
            dx, dy = (signed((word(last, TRON, field) - word(first, TRON, field)) & 0xFFFF) / 256
                      for field in (X, Y))
            axis = "x" if abs(dx) > abs(dy) else "y"
            speed = word(first, TRON, SPEED) & 0xFF
            rates.setdefault((speed, axis), []).append((abs(dx) + abs(dy)) / frames)
        start = i
    return rates


def report(name, dumps):
    """Print one run and return what the comparison needs.  Tron never appearing is an error."""
    print(f"--- {name}")
    tron = [dump for dump in dumps if word(dump, TRON, IN_USE)]
    if not tron:
        sys.exit(f"ERROR: {name}: Tron never appeared; "
                 "the input script may have missed the title screen")

    # Speed word over time.  The run ends when Tron's record is cleared.
    print("Tron's speed word by frame:")
    last = None
    for dump in tron:
        speed = word(dump, TRON, SPEED)
        if speed != last:
            last = speed
            print(f"  {frame_of(dump):6.0f}  {speed:04X}  (low byte {speed & 0xFF})")
    alive = tron[-1] is dumps[-1]
    print(f"  {frame_of(tron[-1]):6.0f}  "
          + ("end of the run, Tron still alive" if alive else "last sample with Tron alive"))
    disc_speeds = sorted({word(dump, TRON_DISC, SPEED) for dump in tron})
    print("Tron's disc speed words:", " ".join(f"{speed:04X}" for speed in disc_speeds))

    rates = running_speeds(tron)
    medians = {key: statistics.median(runs) for key, runs in rates.items()}
    for (speed, axis), rate in sorted(medians.items()):
        print(f"low byte {speed:3}, along {axis}: {rate:6.3f} pixels per frame "
              f"({len(rates[speed, axis])} runs)")
    enemies = [sorted({word(dump, enemy, SPEED) for dump in dumps})
               for enemy in range(FIRST_ENEMY, OBJECTS)]
    return {"rates": medians, "full": max(word(dump, TRON, SPEED) & 0xFF for dump in tron),
            "enemies": enemies}


def compare(retail, mod):
    """Speed-up at full speed along each axis; different enemy speed words are an error."""
    print("--- comparison")
    for axis in "xy":
        before, after = (game["rates"].get((game["full"], axis)) for game in (retail, mod))
        if not before or not after:
            sys.exit(f"ERROR: no full-speed run along {axis} in both sessions")
        print(f"along {axis}: {after / before - 1:+.0%}")
    if retail["enemies"] != mod["enemies"]:
        sys.exit(f"ERROR: enemy speed words differ: {retail['enemies']} against {mod['enemies']}")
    print("enemy speed words: the same in both runs")


def main():
    argparse.ArgumentParser(description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    paths = tron_build.load_settings()[0]
    problems = tron_build.check_paths(paths)
    needed = ("jzintv", "bios", "retail_rom", "jzintv_test")
    missing = [f"{key}: {problems[key]}" for key in needed if problems[key]]
    if missing:
        sys.exit("ERROR: files not ready:\n  " + "\n  ".join(missing))
    jzintv = Path(paths["jzintv_test"]) / "jzintv.exe"

    if tron_build.sha1(tron_build.assemble([], "measure_retail")) != tron_build.RETAIL_SHA1:
        sys.exit("ERROR: a build with no mods is not the retail ROM")
    tron_build.assemble(["MOD_TRON_SPEED"], "measure_speed")

    results = []
    for name in ("retail", "speed"):
        work = Path(tempfile.mkdtemp(prefix=f"tron_speed_{name}_"))
        rom = (tron_build.BUILD / f"measure_{name}.bin").resolve()
        dumps = parse(run(rom, work, jzintv, paths))
        if not dumps:
            sys.exit(f"ERROR: no memory dumps in {work / 'run.log'}")
        results.append(report(name, dumps))
        shutil.rmtree(work)
    compare(*results)


if __name__ == "__main__":
    main()

"""Measure Tron's running speed on retail and with MOD_TRON_SPEED, from RAM, under the same scripted input.

Needs jzintv_test in the launcher's settings: a jzintv-hd build, which plays timed input and opens no window.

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
START = ["300 +UP", "308 -UP", "330 +1", "338 -1", "360 +LSHIFT", "368 -LSHIFT", "390 +RSHIFT", "398 -RSHIFT"]
BASE, RECORD_WORDS = 0x031D, 8
OBJECTS = 8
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
    (work / "input.txt").write_text(input_script())
    (work / "probe.dbg").write_text(
        f"r {SAMPLE}\nm {BASE:04X} {RECORD_WORDS * OBJECTS:X}\n" * SAMPLES + "q\n")
    bios = Path(paths["bios"])
    try:
        r = subprocess.run([str(jzintv), "-z0", "-a0", "-r0", "-d", f"--script={work / 'probe.dbg'}",
                            "-e", str(bios / "exec.bin"), "-g", str(bios / "grom.bin"), str(rom)],
                           cwd=work, capture_output=True, text=True, timeout=600,
                           env={**os.environ, "SDL_VIDEODRIVER": "dummy", "JZINTV_HD_INPUT": str(work / "input.txt")})
    except subprocess.TimeoutExpired:
        sys.exit(f"ERROR: {rom.name} did not finish in 10 minutes")
    log = r.stdout + r.stderr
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
    return [d for d in dumps if BASE + RECORD_WORDS * OBJECTS - 1 in d]


def word(dump, obj, field):
    return dump[BASE + RECORD_WORDS * obj + field]


def signed(value):
    return value - 0x10000 if value & 0x8000 else value


def report(name, dumps):
    """Print one run and return what the comparison needs.  A run where Tron never moved is an error."""
    print(f"--- {name}")
    tron = [d for d in dumps if word(d, 0, 0)]
    if not tron:
        sys.exit(f"ERROR: {name}: Tron never appeared; the input script may have missed the title screen")

    # Speed word over time.  The run ends when Tron's record is cleared.
    print("Tron's speed word by frame:")
    last = None
    for d in tron:
        if word(d, 0, 7) != last:
            last = word(d, 0, 7)
            print(f"  {d['cycle'] / CYCLES_PER_FRAME:6.0f}  {last:04X}  (low byte {last & 0xFF})")
    end = tron[-1]["cycle"] / CYCLES_PER_FRAME
    print(f"  {end:6.0f}  last sample with Tron alive" if tron[-1] is not dumps[-1] else
          f"  {end:6.0f}  end of the run, Tron still alive")
    print("Tron's disc speed words:", " ".join(f"{s:04X}" for s in sorted({word(d, 1, 7) for d in tron})))

    # Pixels per frame over stretches where Tron's velocity word holds steady.  X and Y hold pixels in the high byte.
    rates = {}
    start = 0
    for i in range(1, len(tron) + 1):
        if i == len(tron) or word(tron[i], 0, 4) != word(tron[start], 0, 4):
            first, last = tron[start], tron[i - 1]
            frames = (last["cycle"] - first["cycle"]) / CYCLES_PER_FRAME
            if word(first, 0, 4) and frames >= 8:
                dx = signed((word(last, 0, 2) - word(first, 0, 2)) & 0xFFFF) / 256
                dy = signed((word(last, 0, 3) - word(first, 0, 3)) & 0xFFFF) / 256
                axis = "x" if abs(dx) > abs(dy) else "y"
                rates.setdefault((word(first, 0, 7) & 0xFF, axis), []).append((abs(dx) + abs(dy)) / frames)
            start = i
    medians = {k: statistics.median(v) for k, v in rates.items()}
    for (speed, axis), rate in sorted(medians.items()):
        print(f"low byte {speed:3}, along {axis}: {rate:6.3f} pixels per frame ({len(rates[speed, axis])} runs)")
    return {"rates": medians, "full": max(word(d, 0, 7) & 0xFF for d in tron),
            "enemies": [sorted({word(d, obj, 7) for d in dumps}) for obj in range(2, OBJECTS)]}


def compare(retail, mod):
    """Speed-up at full speed along each axis; different enemy speed words are an error."""
    print("--- comparison")
    for axis in "xy":
        before, after = (r["rates"].get((r["full"], axis)) for r in (retail, mod))
        if not before or not after:
            sys.exit(f"ERROR: no full-speed run along {axis} in both sessions")
        print(f"along {axis}: {after / before - 1:+.0%}")
    if retail["enemies"] != mod["enemies"]:
        sys.exit(f"ERROR: enemy speed words differ: {retail['enemies']} against {mod['enemies']}")
    print("enemy speed words: the same in both runs")


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    paths = tron_build.load_settings()[0]
    problems = tron_build.check_paths(paths)
    needed = ("jzintv", "bios", "retail_rom", "jzintv_test")
    missing = [f"{k}: {problems[k]}" for k in needed if problems[k]]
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

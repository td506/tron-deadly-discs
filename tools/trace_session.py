"""Play retail TRON under jzIntv's memory-attribute logger to map code vs data.

    py tools/trace_session.py          play; close the window when done
    py tools/trace_session.py --merge  only merge an existing build/trace/dump.atr

For each address jzIntv records whether it was fetched as code or read as data.  Its debugger saves
that map about every 5 seconds, so the window can be closed at any time.  Afterwards the cartridge's
part ($5000-$5FFF) is merged into src/coverage.txt, which tools/disasm.py uses as hints.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tron_build as tb  # noqa: E402

TRACE = tb.BUILD / "trace"
COVERAGE = tb.SRC / "coverage.txt"
INSTRUCTIONS = 500000   # Between saves of the map: about 5 seconds of play.
SAVES = 120             # So a session can last about 10 minutes.
KINDS = ("code", "data", "dbdata")
CARTRIDGE = range(0x5000, 0x6000)


def read_coverage(path):
    """{cartridge address: its kinds} from jzIntv's dump.atr or from coverage.txt.

    Both have lines of a kind, a first and a last address."""
    coverage = {}
    for line in Path(path).read_text().splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] in KINDS:
            first, last = int(parts[1], 16), int(parts[2], 16)
            for address in range(max(first, CARTRIDGE[0]), min(last, CARTRIDGE[-1]) + 1):
                coverage.setdefault(address, set()).add(parts[0])
    return coverage


def stretches(addresses):
    """(first, last) of each unbroken run in a sorted list of addresses."""
    found = []
    for address in addresses:
        if found and address == found[-1][1] + 1:
            found[-1] = found[-1][0], address
        else:
            found.append((address, address))
    return found


def write_coverage(coverage):
    lines = ["# Cartridge addresses seen by jzIntv's attribute logger during play.",
             "# Merged by tools/trace_session.py; read by tools/disasm.py."]
    for kind in KINDS:
        addresses = sorted(address for address, kinds in coverage.items() if kind in kinds)
        lines += [f"{kind:<6} {first:04X} {last:04X}" for first, last in stretches(addresses)]
    COVERAGE.write_text("\n".join(lines) + "\n")


def count_code(coverage):
    return sum("code" in kinds for kinds in coverage.values())


def merge():
    """Add the last session's map to src/coverage.txt."""
    dump = TRACE / "dump.atr"
    if not dump.exists():
        sys.exit("no build/trace/dump.atr to merge")
    coverage = read_coverage(COVERAGE) if COVERAGE.exists() else {}
    before = count_code(coverage)
    for address, kinds in read_coverage(dump).items():
        coverage.setdefault(address, set()).update(kinds)
    write_coverage(coverage)
    after = count_code(coverage)
    print(f"coverage: {after} code words (+{after - before}), {len(coverage)} words touched")


def play():
    """Play until the window is closed, then merge what jzIntv recorded."""
    paths = tb.load_settings()[0]
    TRACE.mkdir(parents=True, exist_ok=True)
    (TRACE / "dump.atr").unlink(missing_ok=True)
    script = TRACE / "trace.txt"
    script.write_text("a\n" + f"r {INSTRUCTIONS}\nd\n" * SAVES + "q\n")
    bios = Path(paths["bios"])
    command = [str(Path(paths["jzintv"]) / "jzintv.exe"), "-d", f"--script={script.name}",
               *tb.jzintv_args(), "-e", str(bios / "exec.bin"), "-g", str(bios / "grom.bin"),
               paths["retail_rom"]]
    jzintv = subprocess.Popen(command, cwd=TRACE, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tb.start_right_stick(jzintv)
    jzintv.wait()
    merge()


if __name__ == "__main__":
    if "--merge" in sys.argv:
        merge()
    else:
        play()

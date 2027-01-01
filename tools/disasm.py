"""Regenerate src/tron.asm from the retail ROM, dis1600 and src/labels.txt.

    py tools/disasm.py           write src/tron.asm and check it rebuilds retail

dis1600 does the code/data tracing; labels.txt adds entry points, data
ranges, names for code addresses and RAM, and comments.  dis1600 refers to
RAM and EXEC routines by name without defining them, so their EQUs are
recovered here from the instruction words dis1600 prints in its comments.

labels.txt lines (fields are whitespace separated, '#' starts a comment line):
    entry  5ABC                      dis1600 entry point (-e)
    data   5ABC-5ADF                 dis1600 data range (-d)
    code   5ABC  Name  [text]        label a ROM address; text goes on that line
    ram    015E  Name  [text]        name a RAM/IO address; text in the EQU block
    ext    1629  Name  [text]        name an EXEC (BIOS) routine dis1600 left unnamed
    note   5ABC  text                comment line(s) placed above that address

Unnamed branch labels (L_xxxx) inside a named routine become Routine_xxxx.
src/coverage.txt (tools/trace_session.py) adds every executed run start as
a dis1600 entry point.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tron_build as tb  # noqa: E402

LABELS = tb.SRC / "labels.txt"
COVERAGE = tb.SRC / "coverage.txt"
OUT = tb.SRC / "tron.asm"
ADDR_COMMENT = re.compile(r";\s*([0-9A-F]{4})\b")
LABEL_DEF = re.compile(r"^([.A-Za-z_][\w.]*):\s*$")
SYMBOL = re.compile(r"(?<![\w.$])(L_[0-9A-F]{4}|G_[0-9A-F]{4}|X_\w+|\.[A-Z][\w.]*\w)")


def read_labels():
    """labels.txt and the coverage file as {line kind: its entries}; see the top of this file."""
    hints = {"entry": [], "data": [], "code": {}, "ram": {}, "ext": {}, "note": {}}
    for n, line in enumerate(LABELS.read_text().splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        kind, rest = (line.split(None, 1) + [""])[:2]
        if kind == "entry":
            hints["entry"].append(int(rest.split()[0], 16))
        elif kind == "data":
            first, last = rest.split()[0].split("-")
            hints["data"].append((int(first, 16), int(last, 16)))
        elif kind in ("code", "ram", "ext"):
            addr, name, text = (rest.split(None, 2) + ["", ""])[:3]
            hints[kind][int(addr, 16)] = (name, text.strip())
        elif kind == "note":
            addr, text = (rest.split(None, 1) + [""])[:2]
            hints["note"].setdefault(int(addr, 16), []).append(text.rstrip())
        else:
            sys.exit(f"labels.txt:{n}: unknown line kind '{kind}'")
    if COVERAGE.exists():
        for line in COVERAGE.read_text().splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[0] == "code":
                hints["entry"].append(int(parts[1], 16))
    names = [name for kind in ("code", "ram", "ext") for name, _ in hints[kind].values()]
    dupes = {name for name in names if names.count(name) > 1}
    if dupes:
        sys.exit("labels.txt: duplicate names: " + ", ".join(sorted(dupes)))
    return hints


def run_dis1600(hints, paths):
    """dis1600's output lines for the retail ROM."""
    flags = [f"-e0x{entry:04X}" for entry in hints["entry"]]
    flags += [f"-d0x{first:04X}-0x{last:04X}" for first, last in hints["data"]]
    with tempfile.TemporaryDirectory() as tmp:
        rom = Path(tmp) / "tron.bin"
        rom.write_bytes(Path(paths["retail_rom"]).read_bytes())
        source = Path(tmp) / "out.asm"
        command = [str(Path(paths["jzintv"]) / "dis1600.exe"), "-f", *flags, str(rom), str(source)]
        finished = subprocess.run(command, capture_output=True, text=True)
        if not source.exists():
            sys.exit("dis1600 failed:\n" + finished.stdout + finished.stderr)
        return source.read_text().splitlines()


def jump_target(words):
    """Where a jump (J, JSR and the like) goes, from its three words.

    The second word has the address's high 6 bits, and the third its low 10."""
    _, high, low = words
    return (high & 0xFC) << 8 | low & 0x3FF


def resolve_symbols(lines):
    """Map every dis1600 symbol to its address: (defined in file, external)."""
    local, external = {}, {}
    pending = []
    for line in lines:
        label = LABEL_DEF.match(line)
        if label:
            pending.append(label[1])
            continue
        addr = ADDR_COMMENT.search(line)
        if addr and pending and not line.lstrip().startswith(";"):
            for name in pending:
                local[name] = int(addr[1], 16)
            pending = []
        for symbol in SYMBOL.findall(line.split(";")[0]):
            if symbol in local or symbol in external:
                continue
            if symbol.startswith(("G_", "L_")):
                external[symbol] = int(symbol[2:], 16)
            elif addr:
                words = [int(word, 16) for word in line.split(";", 1)[1].split()[1:4]
                         if re.fullmatch(r"[0-9A-F]{4}", word)]
                if len(words) == 3 and words[0] == 0x0004:
                    external[symbol] = jump_target(words)
                elif len(words) >= 2:      # direct-mode operand (MVI/MVO/ADD...)
                    external[symbol] = words[1]
    for name in local:
        external.pop(name, None)
    return local, external


def choose_names(hints, local, external):
    """{dis1600's symbol: the name to write for it}, from labels.txt."""
    names = {}
    for symbol, addr in local.items():
        if addr in hints["code"]:
            names[symbol] = hints["code"][addr][0]
    for symbol, addr in external.items():
        if symbol.startswith("G_") and addr in hints["ram"]:
            names[symbol] = hints["ram"][addr][0]
        elif not symbol.startswith(("G_", "L_")) and addr in hints["ext"]:
            names[symbol] = hints["ext"][addr][0]
    # Unnamed branch labels take the name of the routine they sit in.
    for symbol, addr in local.items():
        routine = routine_start(hints["code"], addr)
        if symbol not in names and symbol.startswith("L_") and routine is not None:
            names[symbol] = f"{hints['code'][routine][0]}_{addr:04X}"
    return names


def routine_start(code, addr):
    """The last address named in labels.txt up to this one, or None."""
    return max((start for start in code if start <= addr), default=None)


class LineWriter:
    """Puts names into dis1600's lines.

    Feed it every line in order: how an instruction reads can depend on the one before it."""

    def __init__(self, hints, names):
        self.code, self.ram = hints["code"], hints["ram"]
        self.names = names
        self.after_sdbd = False     # SDBD makes the next immediate a full 16-bit word.
        self.copied_pc = None       # What a MOVR R7 just before put in its register.

    def immediate_name(self, opcode, value):
        """The name for an immediate that is an address, or None."""
        if self.after_sdbd and value in self.code:
            return self.code[value][0]
        if opcode in ("MVII", "CMPI") and value in self.ram:
            return self.ram[value][0]
        return None

    def target_note(self, offset):
        """A comment saying where adding an offset to the copied PC points."""
        target = self.copied_pc + offset
        routine = routine_start(self.code, target)
        if routine is None:
            return ""
        past = target - routine
        return f"  -> {self.code[routine][0]}" + (f"+{past}" if past else "")

    def rewrite(self, line):
        """Rename symbols, name address-like immediates, realign comments."""
        code, semicolon, comment = line.partition(";")
        code = SYMBOL.sub(lambda found: self.names.get(found[1], found[1]), code)
        words = code.split()
        opcode = words[0] if words else None
        immediate = re.search(r"#\$([0-9A-F]{4})", code)
        if immediate and opcode:
            value = int(immediate[1], 16)
            name = self.immediate_name(opcode, value)
            if name:
                code = code.replace(immediate[0], "#" + name)
            if opcode == "ADDI" and self.copied_pc is not None:
                comment += self.target_note(value)

        self.copied_pc = None
        if words[:2] == ["MOVR", "R7,"] and semicolon:
            addr = ADDR_COMMENT.search(semicolon + comment)
            self.copied_pc = int(addr[1], 16) + 1 if addr else None
        self.after_sdbd = opcode == "SDBD"

        if not semicolon:
            return code
        if code.strip():
            code = f"{code.rstrip():<47} "
        return code + semicolon + comment


def split_data_lines(lines, hints):
    """Start a new DECLE line at every address labels.txt names or comments on."""
    out = []
    for line in lines:
        data = re.match(r"(\s+DECLE\s+)([^;]+);\s*([0-9A-F]{4})\b(.*)", line)
        words = [word.strip() for word in data[2].split(",") if word.strip()] if data else []
        start = int(data[3], 16) if data else 0
        cuts = [i for i in range(1, len(words))
                if start + i in hints["code"] or start + i in hints["note"]]
        if not cuts:
            out.append(line)
            continue
        for first, end in zip([0] + cuts, cuts + [len(words)]):
            out.append(f"{data[1]}{', '.join(words[first:end]):<32}; {start + first:04X}")
    return out


def equ_line(name, addr, text=""):
    return f"{name:<20} EQU     ${addr:04X}" + (f"   ; {text}" if text else "")


def header_lines(hints, names, external):
    """The top of tron.asm: what it is, then the addresses outside the ROM."""
    out = [
        ";; TRON Deadly Discs (Mattel, 1981) - retail CRC32 CA447BBD",
        ";; GENERATED by tools/disasm.py from dis1600 + src/labels.txt.",
        ";; Edit labels.txt (names, comments, code/data hints) and regenerate;",
        ";; put gameplay changes in mods.asm.",
        "",
        ";; ---- EXEC (BIOS) routines ----",
    ]
    for symbol, addr in sorted(external.items(), key=lambda item: item[1]):
        if not symbol.startswith(("G_", "L_")):
            _, text = hints["ext"].get(addr, ("", ""))
            out.append(equ_line(names.get(symbol, symbol), addr, text))
    out += ["", ";; ---- RAM ----"]
    ram = {addr: (names.get(symbol, symbol), "") for symbol, addr in external.items()
           if symbol.startswith("G_")}
    ram.update(hints["ram"])
    out += [equ_line(name, addr, text) for addr, (name, text) in sorted(ram.items())]
    # Branches to places that dis1600 gave no line of their own.
    out += [equ_line(symbol, addr) for symbol, addr in sorted(external.items())
            if symbol.startswith("L_")]
    return out + [""]


def body_lines(lines, hints, names, local):
    """The code and data with names, notes and comments; returns (lines, addresses labelled)."""
    writer = LineWriter(hints, names)
    labelled = set(local.values())
    notes = hints["note"]
    out, waiting = [], []       # Labels wait for the line that has their address.
    for line in lines:
        if LABEL_DEF.match(line):
            waiting.append(line)
            continue
        found = ADDR_COMMENT.search(line)
        if found and not line.lstrip().startswith(";"):
            addr = int(found[1], 16)
            out += [f";; {text}" if text else ";;" for text in notes.pop(addr, [])]
            symbols = [label[:-1].strip() for label in waiting]
            # Two symbols can share a name; write it once.
            out += dict.fromkeys(f"{names.get(symbol, symbol)}:" for symbol in symbols)
            waiting = []
            if addr in hints["code"]:
                name, text = hints["code"][addr]
                if addr not in labelled:
                    out.append(f"{name}:")
                    labelled.add(addr)
                if text:
                    line = f"{line}  {text}"
        elif waiting and line.strip():
            out += waiting
            waiting = []
        out.append(writer.rewrite(line))
    return out, labelled


def generate():
    """Write src/tron.asm, and warn about anything in labels.txt that found no place."""
    hints = read_labels()
    lines = run_dis1600(hints, tb.load_settings()[0])
    local, external = resolve_symbols(lines)
    names = choose_names(hints, local, external)

    # Drop dis1600's cross-reference at the end, and the line above its heading.
    trailer = next((i for i, line in enumerate(lines) if "Branch cross-reference" in line), None)
    if trailer is not None:
        lines = lines[:trailer - 1]
    body, labelled = body_lines(split_data_lines(lines, hints), hints, names, local)
    out = header_lines(hints, names, external) + body + ["", '        INCLUDE "mods.asm"', ""]
    OUT.write_text("\n".join(out))

    for addr in hints["code"]:
        if addr not in labelled:
            print(f"warning: code label at ${addr:04X} is not on an instruction/data start")
    for addr in hints["note"]:
        print(f"warning: note at ${addr:04X} not placed")


def main():
    """Write src/tron.asm and make sure that it gives the retail ROM again."""
    generate()
    retail = Path(tb.load_settings()[0]["retail_rom"]).read_bytes()
    built = tb.assemble([], "verify")
    if built != retail:
        first = [hex(address) for address in tb.changed_addresses(retail, built)[:10]]
        sys.exit(f"src/tron.asm does NOT rebuild retail; first differences at {first}")
    print("src/tron.asm regenerated; rebuilds retail byte-for-byte")


if __name__ == "__main__":
    main()

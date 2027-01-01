"""Start the launcher on a handheld PC, after fetching anything new from the master copy.

make_handheld.py makes the master folder, which sits on a shared folder at home.  "Install TRON.bat"
there copies it to this PC and runs this with --install, which remembers where the master is and
makes the desktop shortcut.  Away from home the copy on this PC is used as it is.  The choices made
here (tron_settings.ini) are never replaced.
"""
import argparse
import ctypes
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "tools"))
LIST = "files.json"                     # {path in app/: SHA-256}
SOURCE = HERE / "source.txt"            # Where the master folder is.
NEW, OLD = HERE / "update_new", HERE / "update_old"
ANSWER_TIME = 1.5                       # Seconds to wait for the computer with the master.
FILE_SHARING_PORT = 445
ANY_PROCESS = -1                        # For the Windows call AllowSetForegroundWindow.
MB_ICONERROR = 0x10


def reachable(source):
    """Whether the computer holding a \\\\computer\\share path answers; a plain path just exists."""
    if not str(source).startswith("\\\\"):
        return source.is_dir()
    try:
        computer = str(source).split("\\")[2]
        socket.create_connection((computer, FILE_SHARING_PORT), ANSWER_TIME).close()
        return True
    except OSError:
        return False


def read_list(path):
    """The {path: SHA-256} in a files.json; a path that leads outside the folder is an error."""
    files = json.loads(path.read_text(encoding="utf-8"))
    for name in files:
        parts = PurePosixPath(name)
        if parts.is_absolute() or ".." in parts.parts or ":" in name or "\\" in name:
            raise ValueError(f"unexpected path in {path}: {name}")
    return files


def update(source):
    """Fetch what changed, check it, then put it in place.  Returns a line for the launcher."""
    shutil.rmtree(OLD, ignore_errors=True)      # Left from last time: those files were in use.
    if not reachable(source):
        return "Playing the copy on this device (home copy not reachable)."
    wanted, have = read_list(source / LIST), read_list(HERE / LIST)
    if wanted == have:
        return "Up to date."
    changed = [name for name in wanted if wanted[name] != have.get(name)]
    shutil.rmtree(NEW, ignore_errors=True)
    for name in changed:
        target = NEW / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / "app" / name, target)
        if hashlib.sha256(target.read_bytes()).hexdigest() != wanted[name]:
            raise RuntimeError(f"{name} did not match its checksum")
    for name in changed + [name for name in have if name not in wanted]:
        if (HERE / name).exists():      # Moved aside, since a file in use can't be overwritten.
            (OLD / name).parent.mkdir(parents=True, exist_ok=True)
            os.replace(HERE / name, OLD / name)
        if name in wanted:
            (HERE / name).parent.mkdir(parents=True, exist_ok=True)
            os.replace(NEW / name, HERE / name)
    shutil.rmtree(NEW, ignore_errors=True)
    (HERE / LIST).write_text(json.dumps(wanted, indent=1), encoding="utf-8")    # Last: all is in.
    return f"Updated from the home copy ({len(changed)} files)."


def install(source):
    """Remember the master and make the shortcut (in TRON_DESKTOP if that is set, for testing)."""
    shutil.copyfile(source / LIST, HERE / LIST)
    SOURCE.write_text(str(source), encoding="utf-8")
    script = """$folder = if ($env:TRON_DESKTOP) { $env:TRON_DESKTOP }
        else { [Environment]::GetFolderPath('Desktop') }
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut("$folder\\TRON Deadly Discs.lnk")
        $link.TargetPath = "$env:TRON_HOME\\python\\pythonw.exe"
        $link.Arguments = '"' + "$env:TRON_HOME\\tools\\handheld.py" + '"'
        $link.WorkingDirectory = $env:TRON_HOME
        $link.IconLocation = "$env:TRON_HOME\\tron.ico"
        $link.Save()"""
    done = subprocess.run(["powershell", "-NoProfile", "-Command",
                           "$ErrorActionPreference = 'Stop'\n" + script],
                          env={**os.environ, "TRON_HOME": str(HERE)},
                          capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if done.returncode:
        raise RuntimeError("the desktop shortcut could not be made:\n" + done.stderr)


def first_settings(tb):
    """Start with the mods and look chosen on the PC that made the copy."""
    if tb.SETTINGS.exists():
        return
    first = json.loads((HERE / "first_settings.json").read_text(encoding="utf-8"))
    paths = {**tb.DEFAULT_PATHS, "jzintv_test": str(HERE / "jzintv-hd" / "bin")}
    if (HERE / "art" / "pack.jzhd").is_file():
        paths["hd_pack"] = str(HERE / "art" / "pack.jzhd")
    tb.save_settings(paths, first["mods"])
    tb.save_options(first["options"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--install", type=Path, metavar="MASTER")
    ap.add_argument("--updated", metavar="NOTE", help="just updated: start without looking again")
    args = ap.parse_args()
    if args.install:
        install(args.install)
        note = "Installed. From now on, start TRON from the desktop."
    elif args.updated:
        note = args.updated
    else:
        try:
            note = update(Path(SOURCE.read_text(encoding="utf-8")))
            if note.startswith("Updated"):      # This file may be new too, so start afresh.
                ctypes.windll.user32.AllowSetForegroundWindow(ANY_PROCESS)  # So it is active.
                subprocess.Popen([sys.executable, __file__, "--updated", note], cwd=HERE)
                return
        except Exception as error:      # The copy here still plays; say why it is not newer.
            note = f"Not updated: {error}"

    import tron_build as tb
    first_settings(tb)
    import tron_launcher
    tron_launcher.fit_screen()
    tron_launcher.Launcher(note=note).mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        ctypes.windll.user32.MessageBoxW(None, f"{type(error).__name__}: {error}",
                                         "TRON Deadly Discs", MB_ICONERROR)
        sys.exit(1)

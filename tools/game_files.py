"""Find the player's own game files, whatever they are called.

The download has a folder "Your game files" for them.  Each file there, and in any zip there, is
known by its SHA-1, and is copied to where the launcher looks for it.
"""
import zipfile
from pathlib import Path
from typing import NamedTuple

import tron_build as tb

DROP_FOLDER_NAME = "Your game files"
LARGEST_SIZE = 8192                     # In bytes: the cartridge and the Executive ROM.


class GameFile(NamedTuple):
    description: str
    path_name: str                      # The path in the launcher's settings that it is part of.
    destination: Path


BIOS_FOLDER = Path(tb.DEFAULT_PATHS["bios"])
GAME_FILES = {                          # By SHA-1.
    tb.EXEC_SHA1: GameFile("the Executive ROM (exec.bin)", "bios", BIOS_FOLDER / "exec.bin"),
    tb.GROM_SHA1: GameFile("the Graphics ROM (grom.bin)", "bios", BIOS_FOLDER / "grom.bin"),
    tb.RETAIL_SHA1: GameFile("the TRON Deadly Discs cartridge", "retail_rom",
                             Path(tb.DEFAULT_PATHS["retail_rom"])),
}


def drop_folder():
    """The folder for the player's files, or None if there isn't one.

    In the download it is beside Play TRON.bat, one level above the launcher's own folder."""
    for parent in (tb.ROOT.parent, tb.ROOT):
        folder = parent / DROP_FOLDER_NAME
        if folder.is_dir():
            return folder
    return None


def could_be_game_file(size):
    return 0 < size <= LARGEST_SIZE


def candidates(folder):
    """The contents of every file, in the folder or in a zip there, that is small enough."""
    for path in sorted(folder.rglob("*")):
        try:
            if path.suffix.lower() == ".zip":
                with zipfile.ZipFile(path) as archive:
                    for entry in archive.infolist():
                        if could_be_game_file(entry.file_size):
                            yield archive.read(entry)
            elif path.is_file() and could_be_game_file(path.stat().st_size):
                yield path.read_bytes()
        except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError):
            continue        # It is still being copied, or is a zip with a password.


def missing_files(path_names):
    """The SHA-1 of each file these paths need that is not at its destination yet."""
    return [sha1 for sha1, file in GAME_FILES.items()
            if file.path_name in path_names and tb.file_sha1(file.destination) != sha1]


def collect(paths):
    """Copy in the files that are still needed; returns descriptions of those not found.

    Only a path with a problem is touched.  Once its files are in place, paths points to them."""
    problems = tb.check_paths(paths)
    needed = {file.path_name for file in GAME_FILES.values() if problems[file.path_name]}
    folder = drop_folder()
    if needed and folder:
        for data in candidates(folder):
            sha1 = tb.sha1(data)
            if sha1 in missing_files(needed):
                destination = GAME_FILES[sha1].destination
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)

    for path_name in needed:
        if not missing_files({path_name}):
            paths[path_name] = tb.DEFAULT_PATHS[path_name]
    return [GAME_FILES[sha1].description for sha1 in missing_files(needed)]

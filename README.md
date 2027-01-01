# TRON Deadly Discs, modernized (unofficial)

*TRON Deadly Discs* for the Intellivision (Mattel, 1981), made easy to play today: one launcher window with Xbox controller support, a new NEON look and optional mods. With no mods ticked, the game is byte for byte the original.

**No game and no BIOS files are included.** You need your own copies for the setup.

| | |
|---|---|
| ![The launcher's Play page, red like the 1981 box, with NEON chosen](docs/pictures/launcher-play.png)<br>The launcher, styled after the 1981 box | ![The launcher's Mods page, a list of twelve mods with three ticked](docs/pictures/launcher-mods.png)<br>Every mod is a checkbox |
| ![Tron and three Warriors in the grey arena](docs/pictures/game-1981.png)<br>1981: the original picture | ![The same moment with glowing figures on a dark blue grid](docs/pictures/game-neon.png)<br>NEON: the same moment in HD art |
| ![The arena with a lilac Tron and red Warriors](docs/pictures/mod-recolor.png)<br>The Recolor mod | ![The word DEREZZED! across the arena](docs/pictures/mod-derezzed.png)<br>The DEREZZED! mod, in place of GAME OVER |

*The game pictures come from scripted games, run without a window.*

## Features

- **Modern controls.** The left stick moves and the right stick throws the disc. The original needs a 12-button keypad for that.
- **NEON.** The whole arena redrawn with glowing figures and discs that leave a trail. The game underneath is the same, and one press changes back to 1981.
- **Your kind of picture.** A window at 2x, 3x or 4x, or full screen, with sharp or smoothed pixels.
- **Twelve optional mods.** Tron 25% faster, sliding along the side walls, an easier Recognizer, new colors, scoring changes and more.
- **The launcher works with a controller too**, and its window fits a handheld PC.
- **A labelled disassembly**, generated from your own ROM. Every mod is written as source on top of it, so you can add your own.

## How to use it

1. Download `TRON-Deadly-Discs-Windows.zip` from [Releases](https://github.com/td506/tron-deadly-discs/releases/latest) and unpack it anywhere. There is nothing to install.
2. Put your own copies of the three files below into the folder `Your game files`. Any file name will do, and zips are fine too.
3. Double-click `Play TRON.bat`. Choose **1981** or **NEON**, tick the mods you like, and press **Play**.

| Your file | SHA-1 |
|---|---|
| The Intellivision Executive ROM, often `exec.bin` | `5a65b922b562cb1f57dab51b73151283f0e20c7a` |
| The Intellivision Graphics ROM, often `grom.bin` | `f9608bb4ad1cfe3640d02844c7ad8e0bcd974917` |
| The *TRON Deadly Discs* cartridge, 8192 bytes | `a84392c29a69a7bff5f1b521a0e836622405180a` |

The launcher knows the files by their contents and says which are still missing. If Windows says it protected your PC, choose **More info**, then **Run anyway**: the download is not signed.

## Controls

| Xbox controller | Keyboard | TRON |
|---|---|---|
| Left stick | Arrow keys | Move |
| Right stick or D-pad | Number keys 1-9, except 5 | Throw the disc, in 8 directions |
| A | 5 | Block |
| View | | Quit the game |

In the launcher: LB and RB change the page, the D-pad or left stick moves, A picks and Start plays.

## Good to know

- **Windows only** so far.
- **Quit Steam first**, or turn off *Settings > Controller > Enable Steam Input for Xbox controllers*. Steam Input turns the controller into a keyboard and mouse, which leaves keys stuck in the game.
- NEON is unofficial fan art. The download has a version of jzIntv, the Intellivision emulator, that can draw it.
- The last levels have not been checked in NEON. Anything without NEON art shows the original picture, in NEON's colors.
- Tron's speed is also his energy, so **Tron 25% faster** makes him tougher too.
- A picture of your own saved as `app/art/boxart.png` (about 500 x 693) is shown as the box art.
- Everything stays in the one folder, your choices too. To remove it, delete the folder.

Want to change something, or see how the game works inside? [How it works](docs/HOW-IT-WORKS.md) has how to run it from this repository, the source layout, the checks and notes on the game's code. What is not confirmed yet is in [Open questions](docs/OPEN.md).

## Credits

The mods marked "Hack.cfg" in `src/mods.asm` (recolors, big starting score,
first point tier, Recognizer without shield / bigger eye, DEREZZED!) recreate the
`[macro]` patches in "Tron Deadly Discs (Hack).cfg", a jzIntv config found online
with no author named. `MOD_TRONBIN_BRANCH` recreates `tron.bin`, a variant ROM also
found online with no author named. The launcher's Mods page marks each of these. If
either is yours, open an issue and it will be credited here.

## License

The tools, labels, mods and docs in this repository are MIT licensed (see
`LICENSE`). That covers this project's own work only: TRON Deadly Discs, the
Intellivision EXEC/GROM and jzIntv belong to their respective owners, and none
of them are included in this repository. The download has a changed jzIntv, under jzIntv's own license
(GPL version 2), with its source beside it, and Python, under its own license.

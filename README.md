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

1. Install [Python 3](https://www.python.org/downloads/) for Windows, with the installer's default options.
2. Download this repository (**Code > Download ZIP**) and unpack it.
3. Download [jzIntv](http://spatula-city.org/~im14u2c/intv/), the Intellivision emulator: release 20200712, the **win32 SDL2** build (`jzintv-20200712-win32-sdl2.zip`). Unpack it into a folder named `jzintv`, so that `jzintv/bin/jzintv.exe` is there.
4. Add your own game files (the table below).
5. Double-click `launch_tron.bat`. The **Settings** page shows whether each file was found and is the right one. Use **Browse** if yours are somewhere else.
6. For NEON, download `TRON-NEON-Windows.zip` from [Releases](https://github.com/td506/tron-deadly-discs/releases/latest) and unpack it into the same folder, so that `neon` is beside `launch_tron.bat`. Start the launcher again and choose **NEON**.
7. Choose your mods and press **Play**.

| Your file | Where the launcher looks | SHA-1 |
|---|---|---|
| `exec.bin` | `bios/` | `5a65b922b562cb1f57dab51b73151283f0e20c7a` |
| `grom.bin` | `bios/` | `f9608bb4ad1cfe3640d02844c7ad8e0bcd974917` |
| The cartridge, 8192 bytes | `TRON-Deadly-Discs_Intellivision_EN/TRON - Deadly Discs (1981)(Mattel).bin` | `a84392c29a69a7bff5f1b521a0e836622405180a` |

## Controls

| Xbox controller | Keyboard | TRON |
|---|---|---|
| Left stick | Arrow keys | Move |
| Right stick or D-pad | Number keys 1-9, except 5 | Throw the disc, in 8 directions |
| A | 5 | Block |

In the launcher: LB and RB change the page, the D-pad or left stick moves, A picks and Start plays.

## Good to know

- **Windows only** so far.
- **Quit Steam first**, or turn off *Settings > Controller > Enable Steam Input for Xbox controllers*. Steam Input turns the controller into a keyboard and mouse, which leaves keys stuck in the game.
- Use the SDL2 build of jzIntv. The SDL1 build numbers the controller's sticks differently and does not work with these settings.
- NEON is unofficial fan art, and brings its own version of jzIntv that can draw it. The launcher's screenshots need it too. Without it, everything else works.
- The last levels have not been checked in NEON. Anything without NEON art shows the original picture, in NEON's colors.
- Tron's speed is also his energy, so **Tron 25% faster** makes him tougher too.
- A picture of your own saved as `art/boxart.png` (about 500 x 693) is shown as the box art.
- Your choices are saved in `tron_settings.ini`, beside this README.

Want to change something, or see how the game works inside? [How it works](docs/HOW-IT-WORKS.md) has the source layout, the checks and notes on the game's code. What is not confirmed yet is in [Open questions](docs/OPEN.md).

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
of them are included in this repository. The NEON download has a changed jzIntv, under jzIntv's own
license (GPL version 2), with its source beside it.

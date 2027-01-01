# How it works

For anyone who wants to change the mods or the launcher, or read the game's code. To play, the [README](../README.md) is enough.

Retail ROM: 4K words at `$5000-$5FFF`, CRC32 `CA447BBD`.

## Run it from this repository

Players don't need this: the download on the Releases page has everything.

1. Install Python 3 for Windows.
2. Unpack [jzIntv](http://spatula-city.org/~im14u2c/intv/) 20200712, the **win32 SDL2** build, into `jzintv/`. It has the
   SDK-1600 tools (`as1600`, `dis1600`) too. The SDL1 build numbers the controller's sticks differently and does not
   work with these settings.
3. For NEON, copy the folder `app/neon` from the download to here.
4. Start `launch_tron.bat` and point the **Settings** page at your files, or make a folder `Your game files` here and put
   them in it.

`py tools/make_package.py <folder>` makes the download. It needs the jzintv-hd source (on the Releases page) beside this
folder, built, with its NEON pack, and the two Python files it names. It stops if a game file got in.

## From a shell

```
py tools/tron_build.py verify
py tools/tron_build.py build --mods hack --run      # or none, or MOD_A,MOD_B
```

The built ROM is `build/tron_mod.bin` + `.cfg`. A shell `run` uses the display
and controller options last saved by the launcher.

## The controller

- `tools/tron.kbd` binds every controller input explicitly.
- jzIntv's stick events don't release the previous direction. Harmless for
  movement, but keypad keys pile up, and 1+9 held together pauses the game. So the
  right stick is read through XInput by `tools/right_stick.py`, which sends one
  number key per flick.
- Stick autocentering is off (`CONTROLLER_ARGS` in `tools/tron_build.py`): on
  Windows it leaves a released stick reading as pushed.

## Layout

| Path | |
|---|---|
| `src/tron.asm` | Labelled disassembly, **generated** from your ROM (not in the repo); rebuilds it byte for byte |
| `src/labels.txt` | Names, comments and code/data hints that `tron.asm` is generated from |
| `src/coverage.txt` | Addresses jzIntv saw executed/read during play (code/data evidence) |
| `src/mods.asm` | One `IF MOD_x` block per mod, ORG'd over retail words |
| `tools/disasm.py` | dis1600 + labels.txt -> `src/tron.asm`, then checks it rebuilds retail |
| `tools/trace_session.py` | Play under jzIntv's attribute logger; merges into coverage.txt |
| `launch_tron.bat` | Opens the launcher (checks Python is installed) |
| `tools/tron_build.py` | Assemble, verify, run; display/controller options; file checks |
| `tools/game_files.py` | Finds the player's game files in `Your game files`, whatever they are called |
| `tools/tron_launcher.py` | The launcher window, with `launcher_style.py` (colors, controls) and `launcher_scene.py` (the moving picture) |
| `tools/previews.py` | Takes the launcher's screenshots, into `build/` |
| `tools/right_stick.py` | Right stick -> throw keys (see The controller) |
| `tools/tron.kbd` | jzIntv controller bindings |
| `tools/make_package.py` | Makes the download for players, without any game files |
| `tools/make_portable.py` | Makes a folder that plays on another Windows PC with nothing installed (holds game files: keep it private) |
| `tools/portable_play.py` | What that folder starts |
| `tools/make_handheld.py` | Makes a folder for a home share that installs the launcher itself on a handheld PC (holds game files: keep it private) |
| `tools/handheld.py` | Starts that copy of the launcher after fetching anything new from the share |
| `tools/game_window.py` | The full-screen game's window and its close button |
| `tools/pad.py` | Controller buttons in the launcher: LB/RB page, D-pad or left stick move, A pick, Start play; arrow keys and Enter do the same |
| `neon/` | NEON, if you added it: jzIntv that draws art packs, and the art (not in the repo; its source is on the Releases page) |
| `docs/pictures/` | The README's pictures |
| `docs/OPEN.md` | Assumptions not yet confirmed, and how to settle each |
| `tron.bin`, `Tron Deadly Discs (Hack).cfg` | Optional third-party files `verify` also checks against, if present; not included |

Editing the disassembly: change `src/labels.txt`, run `py tools/disasm.py`. Gameplay
changes go in `mods.asm`, not `tron.asm`.

A `tron.bin` found online (CRC32 `FF8C6079`) differs from retail in one word: the
branch at `$56EB` in `HitTest`. `MOD_TRONBIN_BRANCH` reproduces it.

## Verified

- no mods == retail ROM
- `MOD_TRONBIN_BRANCH` == `tron.bin`
- Hack.cfg preset == retail + the active `[macro]` patches in Hack.cfg
- preset + `MOD_TOP_TIER` + `MOD_CROSS_SCORE` == retail + every Hack.cfg line

## Notes

The game runs under the Mattel EXEC (BIOS). The EXEC owns the main loop, moves
objects and detects collisions, and calls the cartridge through:

- the header (`CartHeader`): title hook, `Start`, graphics and GRAM init lists;
- `TimerTable`: periodic tasks (`Tick1`, `Tick5`, `Tick25`, `EnemyAI` every 60, two every 200);
- `CtrlDispatch` (`$035D` -> `CtrlTable`): `OnDisc`, `OnKey`;
- object descriptors (`Type*`): per-object handlers and collision tables.

Object records: 8 words at `$031D + 8n` (`ObjN_Flags/Type/X/Y/Vel/State/Timer/Speed`).
Objects pair up as figure + disc: 0 Tron, 1 Tron's disc, 2/4/6 enemies, 3/5/7 their
discs. During the Recognizer, objects 2-7 are its parts (eye = obj 4, shield = obj 5).
`MotionMask` (`$011A`) has a bit per object the EXEC is allowed to move.

Colour bytes (e.g. `Init_Tron`): colour = bits 0-2, +8 if bit 4 is set.
Score = `ScoreHi`*10000 + `ScoreLo`; `Level` (0-14) indexes `PointsByLevel` and
`LevelThresholds`.

Names whose comment ends in `?` are inferred from the code, not yet confirmed in play.
EXEC routine names (`X_VEL_DIR`, `X_MOTION_ON`, ...) come from disassembling
`exec.bin`; note dis1600's own `X_SET_BIT`/`X_CLR_BIT` names are swapped.

## Plan

1. ~~Label the source.~~ Done; refine the `?` names with play traces.
2. ~~Launcher with controller, display and mod options.~~ Done.
3. ~~`MOD_TRON_SPEED`.~~ Done, measured with `tools/measure_speed.py` and played. Tron's speed is also his energy,
   so he's tougher too.
4. Test the `$56EB` variant in play to see what it changes.
5. Map gameplay in detail: disc physics, enemy kinds and AI, waves, Recognizer.
6. New mods on top of that map.

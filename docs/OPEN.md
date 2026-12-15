# Open questions

## MOD_RECOG_OPEN_GAP in play

Run on 2026-12-15 with a disc launched from memory at a white eye, with Tron protected in a throwaway ROM. On retail, 192
straight throws from the left or right at six heights, over the whole flap and eye cycle, never killed it: the two moving
pixels of the shield picture broke the disc first. With them gone every throw from those sides at the gap's height
(within half a pixel) did. Angled and vertical throws sometimes killed it, equally with and without the flaps.

- **Claim:** this makes the Recognizer reasonable to kill in real play.
- **Evidence:** launched discs only, with the Recognizer held still. Not played.
- **Cheapest way to settle:** leave a door open until the eye turns white, then throw from the side.

## MOD_WALL_SLIDE in play

Run on 2026-12-15 with scripted input and hits disabled: retail ignores up and down at the left wall and stops Tron going
up the right one; with the mod he moves along both. Side doors still let him through, as on retail.

- **Played** by the user on 2026-12-15: "looked fine".
- **Claim:** blocking, being hit and the Recognizer still work next to a wall.
- **Evidence:** nothing went wrong in that play; those cases were not checked one by one.
- **Also seen, on retail too:** holding a direction into an open side door sends Tron round and round through the
  opposite door (likely the "stick stuck in a loop" from play; not confirmed). After a hit he stands still until the
  stick changes direction.
- **Cheapest way to settle:** note anything odd beside a wall in normal play.

## MOD_TRON_SPEED in play

Settled in wave 1 by `tools/measure_speed.py` (retail and mod, same scripted input), whose output shows all of this:
the low byte of `Obj0_Speed` ($0324) is both Tron's speed and his energy. 19 ran about 25% faster than 15, and speed
follows the byte (14 ran at about 0.29 pixels per frame, 15 at 0.31, 19 at 0.39). A hit took 5 off, and 5 came back about 244 frames later.
Enemy speed words were the same in both runs. Retail's last hit was from 5, the mod's from 4; the runs took their hits
at different times, with recoveries between. The user played it on 2026-11-04, liked it and kept the extra toughness.

Derived from `HitTron`, not observed: with 5-point hits in a row and no recovery, Tron dies on the 3rd hit on retail
and the 4th with the mod.

- **Claim:** levels 8 and up behave the same way, at 20 -> 25 and 25 -> 31. 5-point hits would then take one and two
  more to kill him.
- **Evidence:** read from `SetTronSpeedByLevel` only; the script doesn't get past the first wave, and enemy speeds were
  compared only there. `HitTron` also scales damage by flags (x4, x2, /4), not seen yet, and the gain differs: at level
  14, x2 hits gain one and x4 hits none; at levels 8-13 an x4 hit kills on retail and not with the mod.
- **Recovery:** when Tron's timer runs out, `Tron_HandlerB` restores full speed at once if `EnemiesLeft` is non-zero,
  and otherwise `SyncSpeedBytes` adds 5. Which path each observed recovery took is not checked. On the +5 path, a /4
  hit could overshoot full, on retail too.
- **Tron's disc:** each hit also takes the damage off his disc's speed (`Obj1_Speed`, $2D at full), so the extra hits
  can leave the disc slower than retail allows; the tool prints how low it went. Whether that's noticeable wasn't
  looked at in play.
- **Affects:** game balance at later levels.
- **Cheapest way to settle:** play to level 8 and level 14 with the mod on, watching $0324 and $032C in the debugger.

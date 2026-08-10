# Original DMG verification procedure

The committed ROM is prepared for physical testing, but all current headline
timing is from PyBoy 2.7.0 in DMG mode. Do not label physical timing as verified
until this procedure is completed on an original DMG.

## Equipment

- an original Nintendo DMG-01 in stable condition;
- an MBC5-compatible flash cartridge that accepts a 128 KiB ROM image;
- cartridge writer software that does not patch the ROM silently;
- a camera capable of recording the LCD at 60 fps or faster (optional audit).

## Image verification

Flash `gb/dmgformer.gb`. Before flashing, verify:

```text
SHA-256 ACD2DAE431CFB35057571B7DC3B815FE68DD7A884F6F9FDE2CA2464A85CDB218
size    131072 bytes
```

The diagnostics identifiers are:

```text
BUILD P5-1-20260712
FP    P51D24A1
MODEL D24F32-I6
```

## Test

1. Boot the cartridge and confirm the action menu appears without graphical corruption.
2. Select LOOK eight times without changing state. The expected action seeds are
   `40, 5681, 9415, 48428, 45246, 10856, 18562, 60576`; the uninterrupted run
   must contain all four valid cellar/room narration variants.
3. Confirm narration appears token by token, remains visually dominant, and no
   attention strip or high-frequency animation appears in normal gameplay.
4. Press START to open inspection. Confirm BUILD/FP, persistent PRNG state,
   candidate scores, selected token, and attention checksum are visible.
5. Reset, test LISTEN and OPEN DOOR, and record their worst counters. PyBoy's
   recorded maximum is 119 frames.
6. In inspection, press SELECT to cycle the tower/crypt held-out states; return
   with START and verify LOOK names the selected room across multiple seeds.
7. Exercise every action, reset behavior, and both endings before declaring the
   cartridge playable.
8. If using video, correlate LCD token appearance with the committed PyBoy trace
   and retain the unedited recording plus cartridge/writer versions.

Report the console revision, flash cartridge, writer firmware, power source,
room temperature, per-token counters, and whether video timing includes LCD
pixel response. A single successful boot is not a physical timing validation.

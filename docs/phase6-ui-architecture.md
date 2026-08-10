# Phase 6 interaction and rendering architecture

## Selected 20×17 gameplay layout

The console backend reserves the last physical tile row from gameplay to avoid
scrolling. The stable gameplay map is therefore 20 columns by 17 rows:

```text
      THE CELLAR
--------------------
narration line 1
narration line 2
narration line 3
narration line 4
narration line 5
--------------------
L:-  K:+  D:-  O:Z
       ACTIONS
> LOOK      LISTEN
  LAMP      KEY
  OPEN      NORTH
  TOUCH     WAKE OWL

    A:GO  B:NEW
    START: PROOF
```

The title, status, action grid, and controls are stable regions. Narration owns
five rows and is the visual focus. Action labels have an eight-tile maximum, so
the two ten-tile columns cannot overlap or clip.

Three layouts were evaluated against the initial text, every action label,
one-to-three-line responses, the longest selected production response plus the
eight-token renderer bound, inventory,
room, ending, and proof states:

1. The Phase 5.1 three-item carousel left most of the display unused and made
   lateral intent impossible.
2. A top action grid with narration below made newly generated text move below
   the player's thumb focus and made long responses compete with controls.
3. The selected narration-first grid keeps text stable above a spatial menu,
   fits all eight actions simultaneously, and leaves one deliberate separator
   between content and controls.

Production captures are under `benchmarks/phase6/screenshots/`.

## State machine

```mermaid
stateDiagram-v2
    [*] --> BOOT
    BOOT --> ROOM_VIEW: initialize scene
    ROOM_VIEW --> ACTION_SELECT: first dirty flush
    ACTION_SELECT --> ACTION_SELECT: D-pad / two cursor tiles
    ACTION_SELECT --> GENERATING: A / action accepted
    NARRATION_COMPLETE --> GENERATING: A / next action
    GENERATING --> GENERATING: TOKEN_SELECTED / append token
    GENERATING --> NARRATION_COMPLETE: generation finished
    GENERATING --> ENDING: ending outcome finished
    ACTION_SELECT --> PROOF_MENU: START
    NARRATION_COMPLETE --> PROOF_MENU: START
    PROOF_MENU --> ROOM_VIEW: START or B
    PROOF_MENU --> PROOF_MENU: SELECT / next challenge
    ACTION_SELECT --> ACTION_SELECT: B / new game
    NARRATION_COMPLETE --> ACTION_SELECT: B / new game
    ENDING --> ACTION_SELECT: A / new game
```

| State | Valid input | Mutable regions | Inference |
|---|---|---|---|
| `BOOT` | none | none | no |
| `ROOM_VIEW` | none; synchronous entry | complete scene | no |
| `ACTION_SELECT` | D-pad, A, B, START | cursor; reset regions | no |
| `GENERATING` | controller input is debounced until token boundary/return | narration, title/status, generation line | yes |
| `NARRATION_COMPLETE` | D-pad, A, B, START | cursor or next generation | no |
| `PROOF_MENU` | START/B return; SELECT challenge | proof page | no |
| `ENDING` | A | ending/gameplay scene | no |

Main dispatches inputs from `ui_runtime.state`; it no longer derives screen
flow from a hidden inspection flag. Up/down move by one grid row (±2 action
indices), and left/right move between columns (±1). Navigation clamps at the
edge and does not wrap.

## Dirty tile renderer

`ui_shadow[340]` owns the intended gameplay map. A 43-byte bitmap tracks cells
whose character differs from the shadow's previous value. `flush_dirty()`:

1. waits for one VBlank;
2. scans each row for contiguous dirty runs;
3. issues one `gotoxy` per run;
4. writes only changed characters; and
5. clears only the flushed bits.

The storage is bounded, static, deterministic, and independent of inference
memory. `cls()` is used only for boot, entering proof, and returning from proof.
Exported counters record total writes, last cursor/token/state writes, and full
redraws. Production-ROM tests compare those counters with the actual BGM tile
map. Cursor movement is exactly two writes; the first token in the acceptance
response is three writes.

## Incremental narration and blocking behavior

`ui_generation_started` clears only the old narration and changes the status
line. Each `ui_token_selected` call appends one token at the retained row and
column. Wrapping occurs before a whole word, punctuation does not receive a
leading space, and text beyond the five-row bound is safely ignored with an
overflow flag. Previously rendered lines are never reconstructed.

Inference remains intentionally synchronous on DMG hardware. The stable
`GENERATING...` scene is rendered before model work; no fake delay or repeated
paint occurs. Input is accepted again immediately after the generation state
transition and `waitpadup` prevents one press from triggering two actions.

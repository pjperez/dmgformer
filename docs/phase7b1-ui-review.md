# Phase 7B.1 player-facing UI review

The ROM boots to a monochrome eclipse/stair logo, `MOON BELOW`, and `PRESS START`. Normal play shows only an audible threat warning or lamp state. SELECT opens named items, condition, and discovered clues. Exact Warden distance, route flags, numeric corruption, model data, and prompt tokens remain hidden outside ML proof mode.

Three title compositions are captured in `benchmarks/phase7b1/title-layouts/`. The selected eclipse-over-descending-stairs layout has the strongest silhouette and preserves the clearest negative space around `PRESS START`.

Cursor movement remains dirty-tile-only; full redraws are limited to screen transitions. Proof mode is available from START or title SELECT.

# Phase 6 performance preservation

Phase 6 leaves the selected Phase 4 compute path intact:

- exact projected K/V cache;
- fixed-shape 24/32-element LR35902 dot kernels;
- six-bit sign-magnitude bank-local compute layout;
- fused fixed projections and output-head masking;
- quarter-square multiplication and unsigned-probability × int16 attention
  kernel; and
- compiler/backend dispatch outside MAC loops.

The workspace refactor uses compile-time field aliases in the hot C file. Dirty
rendering and UI state calls occur outside inference kernels. The production
configuration also omits the old generic ranking routine because Phase 5's
banked sampler is authoritative; native/reference builds retain it.

The multiplication evidence remains in `docs/phase4-performance.md`,
`docs/lr35902-kernels.md`, and `benchmarks/phase4/multiplication.*`. Six-bit
shift/add, table, quarter-square, and specialized kernels were already measured
end-to-end. Phase 6 introduced no new magnitude representation, so rerunning
rejected experiments had no new hypothesis.

Measured Phase 6 results and ROM/WRAM/bank-0 headroom are generated in
`benchmarks/phase6/results.json`, `results.csv`, and `report.md`. Inference and
rendering are separate columns; UI VBlank/tile costs are never counted as pure
inference. The acceptance build fails at two seconds for either average or
worst pure token inference.


# Moon Below — balance report

## Automated evidence

- 10000 deterministic policy episodes
- 2817 guided and 7027 exploratory state classes
- Zero nonterminal softlocks and zero action-budget errors
- All 14 rooms, all six endings, and all ten curated routes covered
- Guided ending distribution: `{"FLED_AT_DAWN": 1204, "NEW_WARDEN": 535, "OPEN_SKY": 1085, "SEALED_MERCY": 1049, "STARLESS_MORNING": 498, "TAKEN_BELOW": 629}`
- Exploratory ending distribution: `{"FLED_AT_DAWN": 464, "NEW_WARDEN": 45, "OPEN_SKY": 70, "SEALED_MERCY": 62, "STARLESS_MORNING": 10, "TAKEN_BELOW": 4349}`
- Average committed actions: 28.38 guided / 12.33 exploratory
- Maximum committed actions: 73

## Timing interpretation

The production-ROM route sweep measured only cartridge action/generation wait,
not human reading or decision time. Optimized routes span
1.5–12.5 minutes of machine time.
The intended 15–30 minute first-blind-play target therefore remains **not
validated**. It is plausible only after human exploration/decision time is
included, and must not be reported as achieved from automation alone.

The exploratory policy dies often (`TAKEN_BELOW` is
4349 / 5000),
which demonstrates route pressure but is not a human fairness measurement.

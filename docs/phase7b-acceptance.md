# Moon Below — Phase 7B acceptance

Automated release status: **PASS** for ROM, engine, model, masks, UI, memory,
latency, audit, and curated route gates. This does not claim a blind human
playtest or physical-DMG timing run.

## Production artifact

- ROM: `gb/dmgformer.gb` (131072 bytes, 8 banks)
- ROM SHA-256: `0C9A6314E730161E65953ED5AE17A0A59F701AAA021F151765B5149A5375ABB8`
- Model: `d24-f32-v232` / `1050EC7326D18924`
- Vocabulary: 232 tokens
- Dataset: 15000 valid + 3000 rejected contradictions
- World: 14 rooms, 10 curated routes, six endings

## Exact gates

- Python/native full-logit and attention parity: 98 contexts
- Python/C deterministic engine parity: 2,664 transition vectors
- Production-ROM dawn route: 10 controller actions, 16-byte state + nine-token prompt + integer mask/sampling parity
- Production-ROM route sweep: 10 sessions; every ending presented; no state/menu mismatch
- Integer validation semantic consistency: 99.87%
- Integer test semantic consistency: 100.00%
- Held-out route / ending validity: 100.00% / 100.00%
- Contradiction / malformed rates: 0.00% / 0.00%
- Sentence-table audit: PASS; zero complete reference narrations or suspicious table symbols

## Performance and memory

- Pure inference: 1.740 s/token average, 1.875 worst
- UI/transition overhead: 1.073 s/action average
- Bank 0: 1736 bytes free (mandatory 1 KiB PASS; preferred 2 KiB warning)
- Static WRAM: 4457 bytes; minimum stack/headroom: 3735 bytes
- Largest switchable bank: 16384 / 16384 bytes
- Semantic head: 3.35 rows/token average, 12 maximum (98.56% reduction)

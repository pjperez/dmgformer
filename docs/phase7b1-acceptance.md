# Phase 7B.1 release acceptance

- Result: **PASS**
- ROM: `CE856151EC9A9F9A8C9EB2F82871FB6FA445DBCFABB07531A050DE41E44CED46`
- Model: `E4757CDAC4FD154C` (96 epochs)
- Average inference: 1.784 s/token
- Worst inference: 1.892 s/token
- UI/transition overhead: 1.780 s/action
- Bank 0 headroom: 1671 bytes
- Static WRAM: 4487 bytes
- Minimum stack headroom: 3705 bytes

## Gates

- PASS — `ml_behavior_audit`
- PASS — `production_rom_flow`
- PASS — `phase7_rom_parity`
- PASS — `sentence_table_audit`
- PASS — `no_complete_runtime_sentences`
- PASS — `no_sentence_table_symbols`
- PASS — `no_cryptic_status_labels`
- PASS — `all_required_screenshots`
- PASS — `screenshot_pixel_integrity`
- PASS — `same_state_variation_in_rom`
- PASS — `changed_state_conditioning_in_rom`
- PASS — `generated_introduction_in_rom`
- PASS — `generated_ending_in_rom`
- PASS — `bank0_hard_gate`
- PASS — `static_wram_gate`

## Visible generated evidence

- Intro: old observatory rises above the eclipse .
- Intro: under the observatory you wake .
- Intro: the warden follows your sound .
- Intro: before morning open or bind moon gate .
- Same-state proof: soft sound remains under the cellar .
- Same-state proof: in the cellar your breath answers water .
- Changed-state proof: iron steps answer in the cellar .
- Ending: you leave the warden below the gate .
- Ending: the warden remains with the old iron .
- Ending: the eclipse falls as morning rises .

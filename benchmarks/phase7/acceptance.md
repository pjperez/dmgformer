# Moon Below production-ROM acceptance

- Result: PASS
- Route: `dawn_forced` (10 real A-button actions)
- Ending: `FLED_AT_DAWN`
- Average inference: 1.784 s/token
- Worst inference: 1.892 s/token
- Bank 0 headroom: 1671 bytes
- ROM SHA-256: `CE856151EC9A9F9A8C9EB2F82871FB6FA445DBCFABB07531A050DE41E44CED46`

## Narration

- **TAKE_LAMP** — the lamp remains in your hand .
- **TOGGLE_LAMP** — pale flame wakes in the lamp .
- **ENTER_PUMP** — soft sound moves into the pump .
- **ENTER_STAIR** — your shadow moves into the stair .
- **ENTER_HALL** — your shadow moves into the hall .
- **ENTER_COURT** — soft sound moves into the court .
- **ENTER_ROOST** — your pale flame beyond the owl .
- **ENTER_DOME** — dark shadow moves into the dome .
- **FORCE_ORRERY** — iron breaks as the shaft opens .
- **LEAVE_DAWN** — you leave the warden below the gate .

## Gates

- PASS — complete_real_input_route
- PASS — expected_ending
- PASS — state_and_prompt_parity
- PASS — integer_sampling_parity
- PASS — all_route_surfaces_valid
- PASS — zero_known_contradictions
- PASS — zero_malformed_outputs
- PASS — dirty_rendering
- PASS — bank0_minimum
- PASS — every_switchable_bank_fits
- PASS — average_latency_preferred
- PASS — worst_latency_hard_ceiling

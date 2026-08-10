# Moon Below — Adventure Dataset Plan

Phase 7B must generate the narration dataset from legal deterministic transitions. It must not start from a bag of atmospheric sentences and later attempt to infer which states they fit.

## Source of truth

Inputs:

- `adventure/phase7a-world.json` for stable world identifiers, room graph, objects, predicates, and ending IDs;
- the Phase 7B deterministic transition engine for executable pre-state → action → outcome → post-state truth;
- `docs/narration-schema.md` for prompt slots, output length, vocabulary, and semantic rules;
- a separate authoring file of paraphrase families that is never compiled into the ROM.

Generation order:

```text
enumerate reachable pre-states
→ ask the engine for available actions
→ execute each action deterministically
→ classify the resolved transition
→ derive the nine prompt tokens
→ select only semantically compatible paraphrase families
→ instantiate several concise valid targets
→ attach validity, split, route, and coverage metadata
→ run contradiction and reachability validators
```

No narration target may create an item, route, clue, relationship, threat state, or ending not present in the engine transition.

## Record format

Each JSONL record contains:

```json
{
  "example_id": "fork_open|state_0042|surface_03",
  "split": "validation",
  "route_group": "silver_route_07",
  "state_group": "ossuary|lit|near|tainted|echo|fork",
  "paraphrase_family": "door_opens_by_three_notes",
  "pre_state": {"room": "ossuary", "corruption": 1},
  "action": "use_fork_known_pattern",
  "outcome": "reliquary_opened",
  "post_state": {"room": "ossuary", "reliquary_open": true},
  "prompt": [
    "<ROOM_OSSUARY>",
    "<LIGHT_LIT>",
    "<THREAT_NEAR>",
    "<COND_TAINTED>",
    "<ITEM_FORK>",
    "<OBJ_SILVER_DOOR_OPEN>",
    "<ACTION_USE>",
    "<OUTCOME_RELIQUARY_OPENED>",
    "<MOOD_DISCOVERY>"
  ],
  "narration": ["three", "notes", "open", "the", "silver", "door", "."],
  "semantic_valid": true,
  "allowed_facts": ["door_open", "fork_used", "three_notes"],
  "forbidden_facts": ["door_closed", "wrong_room", "capture", "ending"],
  "length": 7
}
```

Full state is retained in dataset metadata for validators even though only nine prompt tokens reach the model. Split identifiers are assigned before surface realization.

## Transition-class estimate

Initial planning estimate: **136 distinct transition classes**.

| Family | Estimated classes | Examples |
|---|---:|---|
| Room observation and LISTEN | 32 | ordinary/dark/tainted/threatened look; far/near/exact sound |
| Directed travel and blocked travel | 30 | quiet entry, dark stumble, flooded sluice, Gear Walk, sanctuary threshold |
| Items, lamp, oil, and crank | 22 | taken, already held, fuel loss/refill, machine commitments |
| Knowledge and puzzles | 18 | Echo learned, blind/correct fork, Chart, BREAK, alignment, unknown rune |
| Warden and protection | 12 | retarget, approach, hide wait/evasion, feather ward, capture |
| Vesper relationship | 8 | wary, warning, allied, fled, feather, moonwash |
| Corruption changes | 6 | gain sources, cleanse, maximum state |
| Endings and ending approach | 8 | six endings plus BIND/TURN previews |
| **Total** | **136** | subject to executable enumeration |

The class count is not a target to hit artificially. The Phase 7B generator must report the actual number and explain any split or merge. An outcome class is split whenever one prompt cannot distinguish two contradictory valid targets; it is merged when room/item/object slots already preserve the distinction.

## Coverage and size

Expected reachable semantic cases: approximately 2,000 after combining transition class with legal light, threat, corruption, salient-item, and object states. Generate four to eight valid phrasings per case where language supports it, with heavier coverage for high-frequency observations and lower coverage for structurally simple item transfers.

Target corpus:

- **15,000 valid narration records**;
- **3,000 labeled contradiction records** for validators and optional contrastive experiments;
- **about 18,000 total records**;
- median valid records per transition class: about 100;
- expected range per class: 60–180 after rare-state balancing.

Contradiction records are not silently mixed into next-token training. They are used for semantic validators, ranking experiments, and regression suites unless a documented contrastive objective is added.

## Multiple phrasings

Each transition class needs at least three independent surface families, not three word substitutions inside one fixed skeleton. High-frequency LOOK, LISTEN, travel, threat, and resource-loss classes target six or more.

Surface diversity dimensions:

- subject first: `the lamp ...`;
- player first: `you ...` or `your ...`;
- environment first: `cold glass ...`;
- literal versus sensory but still factual;
- short simple clause versus two short clauses;
- alternate valid local noun only where vocabulary permits.

The authoring tool assigns a `paraphrase_family`. All variants derived from one family and semantic state group stay in one data split. This prevents “cold light thins” from training while “the cold light grows thin” appears in validation as fake novelty.

## Split policy

### Unit of splitting

The indivisible split key is:

```text
(canonical pre-state group,
 action,
 deterministic outcome,
 paraphrase lineage)
```

All surface variants under that key remain together. PRNG seed is never a split unit.

### Distribution

- Train: 70% of state/paraphrase groups.
- Validation: 15% complete groups.
- Test: 15% complete groups, sealed until model selection.

Within validation and test:

- at least 20% of legal light × threat × corruption combinations are completely absent from training;
- at least one full legal salient-item variant per common transition is held out;
- every ending has held-out examples;
- at least twelve route-level action sequences are held out as complete sequences;
- the silver hidden route has both a valid held-out success and near-miss paths missing one predicate;
- forced versus aligned Dome paths are separated across some split groups.

The split manifest stores hashes of canonical group membership. Dataset regeneration with the same design version must reproduce the manifest.

## Route-level holdouts

Individual transition accuracy can hide accumulated-state failures. The generator therefore builds full routes using real actions and records every narration prompt along them.

Hold out route families, not just seeds:

- Dawn escape with Chart;
- Dawn escape by force;
- Keeper route with crank upstairs;
- Keeper route through Vesper;
- lower route with pump drained;
- lower route through corrupted sluice;
- each Gate ending;
- hidden success;
- hidden near-miss with scarred mirror;
- hidden near-miss with consumed feather;
- capture after loud machine;
- capture after leaving a sanctuary threshold.

No route holdout is constructed by directly setting final flags. The simulator must execute public engine actions.

## Semantic validity labels

Every target is labeled `semantic_valid: true` only after checks against both pre- and post-state. Labels include fact domains:

- room and movement;
- item presence and ownership;
- object open/closed/installed/spent state;
- light and fuel direction;
- threat distance and collision;
- Vesper state;
- corruption direction/band;
- knowledge discovery;
- ending identity.

The validator tokenizes each target into a small semantic lexicon and checks forbidden claims. It also supports manually curated assertions for figurative phrases. Ambiguous atmosphere is allowed only if it does not imply false game truth.

Examples:

- “the key stains your hand” is valid for taking a tainted key.
- “the key opens the gate” is invalid for merely taking it.
- “chains stop beyond the door” is valid for a near threat.
- “chains fade far below” is invalid for the same prompt.

## Contradiction suite

For each valid record, generate zero or more controlled negatives by changing exactly one fact:

1. wrong room noun;
2. open/closed polarity swap;
3. item gained/lost swap;
4. fuel rises/falls swap;
5. threat far/near/collision swap;
6. Vesper allied/fled swap;
7. corruption cleansed/gained swap;
8. successful/failed puzzle swap;
9. BIND/TURN/SEVER/CLAIM ending swap;
10. Warden alive/bound/released swap.

Each negative stores `contradiction_type` and the valid source ID. Tests must prove the semantic validator rejects it. Random word corruption is not a meaningful contradiction test.

## Rare-state balancing

Natural random play would underrepresent the hidden ending and overrepresent ordinary travel. Balance by semantic case after reachability, not by inventing impossible states.

- Minimum 120 valid records per authored ending transition, spread across phrasing families and compatible tone states.
- Minimum 80 records for each rare irreversible action.
- Equal test counts for aligned and forced orrery outcomes.
- Equal test counts for mirror installed and mirror scarred near-miss states.
- Feather ward appears at several rooms and threat approaches.
- Corruption bands 0–3 are represented for every outcome where each is legal.
- Threat states still/echo/near are represented for common LOOK, LISTEN, travel, and item outcomes.

Oversampled records retain the same underlying transition ID so metrics can report macro averages rather than allow repetition to inflate quality.

## Controlled response length

- Hard maximum: ten visible tokens including punctuation.
- Preferred: five to eight.
- Minimum: four except a deliberately terse ending beat approved in the dataset card.
- Exactly one final punctuation token.
- EOS follows punctuation.
- No newline, colon, quotation mark, or UI control token.
- Two clauses are permitted only with one comma and no more than ten visible tokens.

The generator rejects overlength targets instead of truncating them, because truncation can invert or remove the semantic outcome.

## Vocabulary discipline

The dataset generator loads one versioned vocabulary proposal. Unknown words are build errors, not implicit additions. A vocabulary report lists:

- frequency by split;
- state-token versus visible-token counts;
- tokens occurring fewer than 25 times;
- tokens used in only one transition class;
- redundant tense/number forms;
- words excluded by the runtime semantic mask;
- projected embedding and output-head bytes.

Low-frequency visible words are replaced with controlled alternatives before increasing vocabulary. Special state tokens may remain rare if they represent required endings or objects.

## Quality metrics

Model selection reports:

- teacher-forced token accuracy;
- exact match against any valid reference for the prompt;
- semantic validity independent of exact wording;
- contradiction rate by fact domain;
- malformed and overlength rate;
- unique valid responses per repeated-state seed set;
- macro accuracy by transition class;
- ending and irreversible-choice accuracy;
- held-out state-combination validity;
- route-level accumulated validity;
- response length distribution;
- vocabulary and parameter cost;
- projected and measured token latency.

Release targets:

- zero contradictions on curated critical transitions and ending routes;
- below 1% contradiction on the held-out legal-state test set;
- zero malformed or overlength runtime output;
- at least 95% state-sensitive paired-test success;
- at least three unique valid outputs across eight seeds for eligible common transitions;
- no transition class below 90% semantic validity without an explicit blocker and redesign.

The current Phase 6 model's 57.5% strict contradiction rate is not acceptable for Moon Below. It remains a performance and implementation fallback, not a Phase 7 content-quality baseline.

## Generated artifacts

Phase 7B dataset generation should emit:

- `adventure/phase7/data/train.jsonl`;
- `adventure/phase7/data/validation.jsonl`;
- `adventure/phase7/data/test.jsonl`;
- `adventure/phase7/data/contradictions.jsonl`;
- `adventure/phase7/data/split-manifest.json`;
- `adventure/phase7/data/dataset-card.json`;
- transition coverage in JSON and Markdown;
- vocabulary frequency and projected-cost reports;
- route-holdout manifests.

None of the targets or paraphrase families is compiled into the production ROM.

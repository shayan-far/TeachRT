# Concept Delta Memory

Concept Delta Memory (CDM) is a fixed-size per-learner state model (`backend/memory.py`) that supplies compact context to the explanation generator without storing or sending full session histories.

## Motivation

When TeachRT detects sustained confusion on a segment, it asks an LLM for an alternative explanation. Including a student's prior struggles and which explanation styles have worked before produces better framing, but concatenating raw transcripts or session logs into the prompt grows without bound, adds latency, and exposes more user data than necessary.

CDM keeps a bounded summary per student and only records the difference when a new observation adds information.

## Segment fingerprints

When lessons load (`backend/lessons.py`), each segment receives a lightweight fingerprint with no LLM call:

- **Concepts:** a normalized sparse vector of its top terms (smoothed TF-IDF across the lesson, with recurring bigrams such as `"learning rate"` merged), or the segment's explicit `concepts` array if authored.
- **Traits:** four `0-1` structural scores describing *how* the passage is written: math density, procedural cues, definitional language, and sentence length density.

## Bounded prototypes

For each student and signal channel (`confused`, `aha`, `bored`), CDM holds at most `K = 6` prototypes. Each prototype summarizes a cluster of related moments: top concept terms, average traits, observation count, decayed weight, recent segment references, and (for `aha`) which explanation modalities preceded it.

On every debounced confusion onset, insight, or drift event:

1. **Decay:** multiply existing prototype weights in that channel by `GAMMA = 0.92` so recent sessions outweigh older ones.
2. **Match:** compute blended similarity against each prototype (`0.75 * concept_cosine + 0.25 * trait_closeness`).
3. **Delta or reinforce:** if the closest prototype is at least `MERGE_SIM = 0.42`, fold in only new or under-weighted concept terms and update traits with a running mean. Repeating the same segment with no new terms is recorded as a `reinforce` with an empty delta.
4. **Insert and compact:** otherwise, add a new prototype. If the channel exceeds `K`, fuse the closest pair when their similarity is at least `FUSE_SIM = 0.30`, or evict the lowest-weight prototype.

Profiles stay within a few kilobytes on disk (`data/profiles/<student>.json`) and persist across lessons.

CDM also tracks:
- **Trait lift:** how much more often confusion occurs on math-heavy, procedural, definitional, or dense passages compared to everything the learner has read.
- **Modality outcomes:** counts of offered, accepted, and insight-followed interventions for `rephrase`, `analogy`, `example`, `diagram`, and `quiz`.

## Prompt context generation

When an explanation is requested for segment `Y`, CDM ranks prototypes by `weight * (0.5 + similarity(Y, p))` and skips prototypes that only reference `Y` itself so the model sees prior context rather than an echo of the current passage. Example rendered block:

```text
- struggled with [chain, effect, rule, depends] x1
- struggled with [learning rate, parameter, update, controls] x1
- struggled with [gradient, parameter, loss, changes] x1
- had an aha on [learning rate, parameter, update] right after the analogy explanation
- had an aha on [gradient, parameter, loss] right after the rephrase explanation
- confusion is less likely on definition-heavy text
- explanation styles so far: rephrase 1/1 led to aha; analogy 1/1 led to aha
```

That block, the passage, and the modality instruction form the entire prompt. Under 300 randomized observations in `tests/test_trace_memory.py`, every channel stays at or below `K` prototypes and rendered context remains under 900 characters.

On an `aha` event, the same memory drives a short one-sentence recap shown as a toast.

## Design properties

- **Constant prompt overhead:** context size is `O(K)`, independent of how many lessons a learner completes.
- **Minimal data exposure:** no transcripts, raw signals, or timestamps leave the server; only concept terms, counts, and modality outcomes are sent.
- **Inspectable updates:** every mutation returns a structured diff (`new`, `delta`, `reinforce`, `fused`, `evicted`) visible in the live debug panel and the instructor view.
- **Cross-lesson transfer:** struggles with terms like `"gradient"` in one lesson carry forward into later lessons such as `"backpropagation"`.

## Fallback chain

`backend/explainer.py` resolves explanations in order: Gemini API -> authored segment alternative for the chosen modality -> static fallback message. Without an API key the app runs locally using the last two tiers, and the UI labels the source on each explanation.

## Parameters (`backend/memory.py`)

`K` (6), `GAMMA` (0.92), `MERGE_SIM` (0.42), `FUSE_SIM` (0.30), `TOP_TERMS` (8).

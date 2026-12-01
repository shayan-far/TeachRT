# TeachRT

Real-time adaptive lesson player and instructor analytics driven by EEG-derived cognitive state signals. TeachRT detects sustained confusion while a student reads, offers tailored alternative explanations via an LLM (with authored and offline fallbacks), and logs session curves and episodes so instructors can see which lesson segments need revision.

Two core subsystems are documented in `docs/` (and compiled into `/tech.html`):
- **RTTraceLog** (`docs/RTTRACELOG.md`): four-tier, bounded-error session logs using multi-channel swinging-door compression and a per-session byte budget (~150-250 KB/hr vs ~29 MB of raw EEG).
- **Concept Delta Memory** (`docs/CONCEPT_DELTA_MEMORY.md`): fixed-size per-student prototype model that passes compact, target-ranked context to the LLM without sending raw history.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # optional: add GEMINI_API_KEY
python scripts/seed_demo.py          # optional: populate simulated sessions for the instructor view
uvicorn backend.main:app --reload
```

Endpoints:
- Library: `http://localhost:8000/`
- Lesson player: `http://localhost:8000/lesson.html?lesson=<id>`
- Instructor view: `http://localhost:8000/dashboard.html`
- Understand the tech: `http://localhost:8000/tech.html`
- Tests: `pytest`

Without `GEMINI_API_KEY`, explanations fall back to the lesson's authored alternatives and then a static prompt. Press **D** (or the panel button in the navbar) during a lesson to open the debug panel showing live confidence, raw input channels (streamed only while open, never saved), feature z-scores, simulator controls, Concept Delta Memory updates, and the RTTraceLog stream.

## Pipeline & signal model

`EEGSource -> 2 s window (0.5 s step) -> FFT band features -> per-user z-score Estimator -> RTTraceLog + Concept Delta Memory -> AdaptationPolicy -> Explainer -> WebSocket client`

| Feature | Definition | Interpretation |
|---|---|---|
| `theta_f` | log theta (4-8 Hz) power, `Fz`/`FCz` | Cognitive load / conflict |
| `alpha_p` | log alpha (8-12 Hz) power, `Pz`/`P3`/`P4` | Drops with effort; rises with mind-wandering |
| `eng` | log beta / (alpha + theta) | Engagement index |
| `emg_fp` | log gamma (30-45 Hz) power, `Fp1`/`Fp2` | Forehead EMG proxy |
| `gamma_t` | log gamma power, `T8` | Insight proxy |

Features are z-scored against a 10 s per-user baseline (clipped to `[-4, 4]`, std floor `0.08`). Windows exceeding `300 uV` peak-to-peak are rejected as artifacts.

- **Confusion:** `0.55*z(theta_f) - 0.45*z(alpha_p) + 0.2*z(emg_fp) + behavioral evidence`, EMA-smoothed and passed through a sigmoid. State becomes `confused` at confidence `>= 0.65`. Behavioral evidence decays with a 10 s half-life (`scrollback` 0.8, `long_pause` 0.5, `quiz_wrong` 1.0, `quiz_slow` 0.4).
- **Aha:** `z(gamma_t) > 2.0` within 3 s of a parietal alpha burst (`z > 1.5`), 10 s cooldown.
- **Bored:** `z(eng) < -1.0` and `z(alpha_p) > 1.0`.
- **Policy:** Confusion `>= 0.65` sustained for 4 s (25 s cooldown) triggers an offer from available modalities (`rephrase`, `analogy`, `example`, `diagram`, `quiz`), ranked by learned per-student preference (`+1.0` for an aha within 20 s, `-0.25` if dismissed).

## Switching to EEG hardware

By default, `EEG_SOURCE=sim` runs a synthetic EEG generator (`SimulatedSource`) through the same feature extraction and estimator pipeline as hardware.

1. Install BrainFlow (`pip install brainflow`) and set `EEG_SOURCE=brainflow`, `BRAINFLOW_BOARD_ID=<id>`, and `SERIAL_PORT=<port>` in `.env` (board id `-1` uses BrainFlow's synthetic board).
2. For boards outside BrainFlow, subclass `EEGSource` (`start`, `read`, `stop`) in `backend/signals/source.py`, returning `(n_channels, n_samples)` in microvolts with `fs` set.
3. Match `CHANNELS` and `GROUPS` in `backend/signals/features.py` to your electrode montage and re-tune the estimator weights and threshold against recorded baseline data.

## Adding lessons & rebuilding docs

- **Lessons:** Add a `.json` file to `lessons/` and restart (or `POST /api/lessons/reload`). Required fields: `title`, `segments[]` (`id`, `title`, `body`). Optional fields: `description`, `subject`, `tags`, `order`, and per segment `alternatives`, `quiz`, `concepts`, `sim_difficulty`.
- **Tech page:** After editing `docs/RTTRACELOG.md` or `docs/CONCEPT_DELTA_MEMORY.md`, run `python scripts/build_docs.py` to regenerate `frontend/tech.html` styled by `frontend/style.css`.

## Repository layout

```text
backend/
  main.py            FastAPI server, REST + WebSocket routes, static frontend mount
  session.py         Per-student session loop (source -> estimator -> trace + CDM -> policy -> explainer)
  config.py          Env / .env configuration
  lessons.py         Lesson loader, auto-extracted metadata, TF-IDF + trait fingerprints
  trace.py           RTTraceLog writer (tiered JSONL, swinging-door compression, byte budget)
  store.py           Cached RTTraceLog reader for analytics and instructor timelines
  memory.py          Concept Delta Memory learner model
  explainer.py       Alternative explanation and recap pipeline with fallback chain
  llm.py             Zero-dependency Gemini REST client
  policy.py          Intervention trigger and modality preference learner
  analytics.py       Segment confusion/aha rates, episode outcomes, modality lift
  authoring.py       LLM helpers for notes-to-lesson generation and segment rewrites
  signals/
    source.py        EEGSource ABC, SimulatedSource, SimDriver, BrainFlowSource
    features.py      Hann-windowed FFT band powers and artifact check
    estimator.py     Per-user calibration and rule-based state classifier
frontend/            Static HTML/CSS/JS (index, lesson, dashboard, tech, common.js, style.css)
lessons/             Lesson JSON files
docs/                RTTRACELOG.md, CONCEPT_DELTA_MEMORY.md
scripts/             build_docs.py, seed_demo.py, author_lesson.py
tests/               Signal pipeline, RTTraceLog, CDM, explainer, and API route tests
data/                (git-ignored) logs/<lesson>/<session>.jsonl, profiles/<student>.json
```

## Privacy & limitations

- Raw EEG is processed in memory and discarded; only derived states, features on transitions/keyframes, and interaction events are persisted. Calibration camera preview stays local in the browser and stops when calibration ends.
- Prompts sent to the LLM contain only the lesson passage and CDM summaries (concept terms, counts, modality rates), never user names, timestamps, or raw signals.
- The state estimator is rule-based and calibrated per user rather than trained on labeled EEG datasets; thresholds and weights should be validated before real-headset studies.
- Sessions created by `scripts/seed_demo.py` use `demo-` session IDs and are tagged as simulated in the instructor view.

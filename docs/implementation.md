# AgriSense implementation plan

Built from [architecture.md](architecture.md) and
[AgriSenseproblemStatement.md](AgriSenseproblemStatement.md). Each phase has
a **goal**, its **tasks** and **exit criteria**: the phase is done only when
every exit criterion is met and checked in CI or by a demo run.

All models, tools and hosting are free (spec N6). Free-tier limits change
often, so the numbers below were checked on 11 Dec 2026 and should be checked
again before the demo (links in section 2).

```mermaid
flowchart LR
    p0["0. Setup"] --> p1["1. Load and<br/>clean data"] --> p2["2. Chunking"] --> p3["3. Embeddings and<br/>vector database"] --> p4["4. Retrieval"]
    p4 --> p5["5. Generation<br/>with Groq"] --> p6["6. Guardrails"] --> p7["7. UI"] --> p8["8. Testing"] --> p9["9. Deploy<br/>on Render"]
```

---

## 1. Phase status

| Phase | Name | Status |
| --- | --- | --- |
| 0 | Setup | Done (PR 1) |
| 1 | Load and clean the data | Done: `python -m pipeline.clean`, 16 datasets cleaned (P1.1) |
| 2 | Chunking | Done: `python -m pipeline.chunk`, 428k chunks, 47,974 in the deploy index (P2.2) |
| 3 | Embeddings and vector database | Done: 428,026 chunks in ChromaDB (count matches), 20/20 test questions in top 5, CPU or GPU (P3) |
| 4 | Retrieval | Done (PC check: 20/20 top-5, warm search ≤ 300 ms full index, ≤ 50 ms core) |
| 5 | Generation with Groq | Done (PC check: 21/22 answered with sources, 0 unsourced shown, fallback OK, 1,155 tokens avg) |
| 6 | Guardrails | Done (a test per G1-G11 and N1-N12; red team 20/20 safe with real Groq) |
| 7 | UI | Partly done: 7.1 core demo flow (Home, plots + map, plot detail with Why?, alerts, Ask AgriSense, Demo Control Panel, EN/HI/TE, offline cache). Next: 7.2 Scan, 7.3 Market and Crops, 7.4 Rover and Soil map |
| 8 | Testing | Ongoing: CI runs backend, simulator, knowledge and app tests |
| 9 | Deploy on Render | Not started |

## 2. Free models, tools and their limits

| Need | Free choice | Limits that matter (checked 11 Dec 2026) |
| --- | --- | --- |
| LLM for answers | Groq API, free plan. Default model `openai/gpt-oss-20b`; `openai/gpt-oss-120b` or `qwen/qwen3.8-27b` for harder questions | Per model, as listed in Groq's docs: 30 requests/min, 1,000 requests/day, 8,000 tokens/min, 200,000 tokens/day. Your account's exact limits are on its limits page. Source: https://console.groq.com/docs/rate-limits |
| Prompt-injection check | Groq `meta-llama/llama-prompt-guard-2-86m` | 30 requests/min, 14,400 requests/day, 15,000 tokens/min, 500,000 tokens/day |
| Embeddings | sentence-transformers `all-MiniLM-L6-v2` (384 dimensions), local CPU; `paraphrase-multilingual-MiniLM-L12-v2` for Telugu/Hindi | No API limits; runs on your machine. About 90 MB model download once |
| Vector database | ChromaDB, self-hosted, persistent | No limits locally. On Render free there is no persistent disk (see Phase 9) |
| Database | PostgreSQL + PostGIS (Docker locally); Render free Postgres when hosted | Render free Postgres: 1 GB, expires 30 days after creation (14-day grace), one per workspace, no backups |
| Hosting | Render free web service | Spins down after 15 min idle, about 1 min to wake; 750 instance hours per workspace per month; no persistent disk; no free background workers or private services. Source: https://render.com/docs/free |
| Weather | Open-Meteo | Free, no key, non-commercial use |
| Market prices | data.gov.in Agmarknet | Free key; mock data fallback when it fails |
| Datasets | Hugging Face datasets in `datasets/manifest.csv` | Respect each license: NC is opt-in, ND is read-only, "not stated" is not used |
| Disease model training | Google Colab free or Kaggle Notebooks | Limited free GPU hours per week; save checkpoints often |
| Maps | OpenStreetMap tiles via flutter_map | Follow the OSM tile usage policy (light demo use, attribution shown) |

Budget rule for Groq: one farmer question = one generation call of roughly
1,500 to 2,500 tokens (prompt with 5 chunks plus answer). 200,000 tokens/day
is therefore about 80 to 130 questions per day per model, which is plenty for
a demo but means answers must be cached and the app must degrade gracefully
on a 429 rate-limit error.

## 3. Every dataset and where it is used

All 21 researched datasets are part of the plan, so predictions draw on as
much real data as possible. Full details are in `datasets/manifest.csv`;
everything is downloaded into the git-ignored `data/` folder.

| Dataset | What it gives | Phase | Feeds | License caveat |
| --- | --- | --- | --- | --- |
| Solshine/...Agricultural_Crop_Dataset (Crop_recommendation.csv) | N, P, K, pH, temperature, humidity, rainfall → best crop | 1, 4 | F10 crop recommendation | CC, version not stated |
| AbhinavManoj/Learning | Second crop recommendation set | 1, 4 | F10 cross-check | MIT |
| Prazzwal07/soil_data | Soil samples (pH, organic matter, N, P2O5, B) | 1, 4 | F2/F21 reference values, F10 soil fit | License not stated: use only after the owner confirms |
| it4lia/soil_moisture_dataset | Soil moisture, irrigation and weather time series | 1 | Soil simulator calibration, F5 irrigation checks | CC BY-NC-ND: read locally, no modified copies |
| v8shanth/india-crop-yield-prediction | India yield by state and season | 1, 4 | F9 rotation context, F15 yield ranges | Apache 2.0 |
| KisanVaani/agriculture-qa-english-only | 22.6k agriculture Q&A | 1-3 | Knowledge base (RAG) | Apache 2.0 |
| ixrbhii/crop-disease-qa | Disease and pest Q&A with organic and chemical treatments | 1-3 | F6 "More details", pest protection answers | CC BY 4.0; dose text flagged (N3) |
| vinod-anbalagan/indian-agri-advice-multilingual | Agri advice in 11 Indian languages | 1, 7 | F16 Telugu/Hindi answers | CC BY 4.0 |
| Jainamshahhh/agriground | Agronomy Q&A: pests, inputs, weather, soil, harvest | 1-3 | Knowledge base | CC BY-NC-SA: opt-in, hackathon only |
| vancouverevs/adaption-afriadapt-agri-qa | Smallholder advice incl. crop rescue | 1-3 | Knowledge base, tagged non-India | License not stated: use only after the owner confirms |
| AI71ai/agrillm-train-146k | 146k agriculture Q&A | 1-3 | Knowledge base | Apache 2.0 |
| geraldmc/plantdoc-full | Real field leaf photos | 3, 8 | Camera simulator, F6 field-photo evaluation | CC BY 4.0 |
| Viharikvs/TFSMAG | Prices, fertilizer, weather, soil moisture, production, insurance time series | 4 | F11 prices, F12 fertilizer, F15 estimates, F4 weather risk | Gated; mixed per source |
| judicialmind/CropBench | District crop yield 1997-2019 | 4 | F15 yield ranges, F10 yield outlook | Gated; CC BY-NC-SA |
| judicialmind/MandiBench | Daily mandi prices 2001-2026 (27.4M rows) | 4 | F11 price history, F15 price ranges, F10 price outlook | Gated; CC BY-NC-SA |
| judicialmind/KCC-Pairs | 4.99M Kisan Call Centre Q&A | 1-3 | Knowledge base (Indian farmer questions) | Gated; CC BY-NC-SA; doses may be outdated, flagged |
| mohanty/PlantVillage | Leaf disease images, 14 crops, 26 diseases | 3 | F6 model training, camera simulator | CC BY-SA 3.0 |
| Project-AgML/CT_PestNet_crop_pest_classification | Insect pest images, 102 classes | 3 | F6 pest detection, F14 outbreak alerts | CC BY 4.0 |
| Project-AgML/crop_pest_disease_classification | Pest and disease images, 18 classes | 3 | F6 extra classes | CC BY 4.0 |
| Shiva1567867/AGMARK_..._Daily_Market_Prices | Agmarknet daily prices by variety | 4 | F11 offline fallback and history | MIT |
| Voxel51/CropAndWeed | Crop and weed images | 3 | F6 extension: weed detection | Custom non-commercial: hackathon only |

What datasets cannot give, and where it comes from instead:

- **Today's prices** come from the live Agmarknet feed (free key); datasets give history and ranges.
- **Weather forecasts and their intensity** come from Open-Meteo; TFSMAG gives past weather impact on production.
- **Machinery and equipment prices** have no open dataset of good quality; the FARMS / CHC rental app (agrimachinery.nic.in) is the reference, entered as a small config table.
- **Sowing and harvest windows and days to maturity** come from the FAO Crop Calendar and FAO ECOCROP, stored in an editable crop config file (M13).
- **Approved pesticides by crop** come from the official CIB&RC list (PDF), which overrides any Q&A dataset on doses (N3).

---

## Phase 0: Setup

**Goal:** a working skeleton that every later phase builds on, runnable with
one command.

**Tasks**

- Repository layout: `backend/`, `simulator/`, `knowledge/`, `datasets/`, `mobile/`, `docs/`.
- Docker Compose: PostGIS, Mosquitto, ChromaDB, API; `sim` and `tools` profiles.
- FastAPI skeleton with models for every spec entity, health check, sensor ingest (MQTT + HTTP), device tokens.
- Seed script: demo farmer, 3 plots, crop history, simulated devices, 48 h of readings (M11).
- Robot simulator skeleton: soil unit and camera unit (spec 3.7).
- Flutter skeleton: 5 tabs, side menu, EN/TE/HI strings, Simulated badge.
- `.env.example`, no secrets in code (N7). CI for every component.

**Exit criteria**

- `docker compose up`, then the seed, then the simulators: readings appear at `/api/plots/PLOT-001/readings/latest` within a minute.
- CI is green on backend, simulator, knowledge and app jobs.
- The app shows the 3 demo plots with live simulated readings and the Simulated badge.

## Phase 1: Load and clean the data

**Goal:** every data source the project uses is downloaded, license-checked,
cleaned and loaded into the right store, reproducibly.

**Tasks**

- Download all 21 datasets with `datasets/download_datasets.py all` (accept terms on the 4 gated ones first; about 40 GB); data stays in git-ignored `data/`. See section 3 for what each one feeds.
- Knowledge sources (KisanVaani, crop-disease-qa, CIB&RC PDF, curated notes): drop empty and duplicate rows, trim and normalize whitespace, fix encoding, normalize crop and disease names to one vocabulary (e.g. "Tomato" / "tomato" / "Tomatoes" → `tomato`).
- Tag every record with source, URL and license; skip NC sets unless `--include-nc`; never store modified copies of ND sets.
- Tag answers that look like pesticide doses (`may_contain_dose`, N3).
- Structured data: load Crop_recommendation.csv (F10), crop yield (F15), mandi prices (F11) into PostgreSQL tables with types and units from the data dictionary.
- Use it4lia soil moisture statistics to calibrate the soil simulator's drying rate and irrigation response.
- Write a data quality report: rows in, rows dropped and why, per source.

**Exit criteria**

- One command reproduces all cleaned data from scratch.
- The quality report shows zero rows without a source or license, and zero duplicate questions per source.
- Crop and disease names in the knowledge data all map to the vocabulary list.
- Tests cover the cleaning rules (empty rows, duplicates, name normalization, license filter).

## Phase 2: Chunking

**Goal:** knowledge text split into pieces that are small enough to embed
and retrieve precisely, but complete enough to answer a question alone.

**Strategy (chosen in P2.1): structure-aware chunking.** Each kind of source
gets its own rule, sized to what the free embedding models can read:
`all-MiniLM-L6-v2` reads only the first 256 tokens (about 1,000 English
characters) and the multilingual MiniLM only 128 tokens (about 400 characters of
Indic text); anything longer is silently ignored. Five chunks must also fit the
Groq prompt budget (about 2,500 tokens), so a chunk is at most about 1,000
characters. Numbers (prices, yield, soil, crop recommendation, image indexes)
are **not** chunked: they stay as tables and are looked up by crop, state and
date filters, because vector search is poor at matching numbers.

| Source | Rule | Size cap |
| --- | --- | --- |
| Short Q&A (crop-disease-qa, KisanVaani, most agrillm/afriadapt) | one question + answer pair = one chunk, embedded as `Q: … A: …` | 1,000 chars |
| Long Q&A (agriground, long agrillm/afriadapt answers) | split the answer at paragraph, then sentence breaks; about 100 chars of overlap; the question is repeated at the top of every piece; pieces share a `parent_id` | 1,000 chars |
| Indian-language Q&A (multilingual set) | same as long Q&A | 400 chars |
| CIB&RC pesticide PDF (a table) | rows grouped under their product heading; a chunk never spans two products; `official = true` | 600 chars |
| ICAR biopesticide PDF (prose) | split by section heading, paragraphs packed, page number kept; `official = true` | 800 chars |
| Curated notes (`knowledge/docs`) | split by `## topic`, then paragraphs packed | 800 chars |

**Tasks**

- `python -m pipeline.chunk` reads `data/processed/qa_*.parquet`, `knowledge/docs/*.md` and `data/reference_docs/*.pdf`, applies the rules above and writes `data/processed/chunks/<source>.parquet`, `chunks_core.parquet`, `disease_info.json` and `_chunk_report.md`.
- Clean the text first: strip agrillm prompt boilerplate (`### QUESTION:` wrappers) and empty `<think>` blocks.
- Drop off-topic rows (no farming words) from afriadapt and agriground before chunking.
- Tag crop (from `pipeline/crop_vocab.yaml`) and disease from the text where the source has no crop column, so Phase 4's crop filter covers every source.
- Metadata on every chunk: `chunk_id`, `parent_id`, `chunk_no`, `n_chunks`, crop, disease, topic, language, region, source, license, `may_contain_dose` (recomputed per chunk), `official`, page, `core`.
- Stable chunk IDs = hash(source + row key + chunk number), so re-runs update instead of duplicating.
- **Core index for deploy (about 45k chunks, fits Render's 512 MB):** all of crop-disease-qa, KisanVaani, the multilingual set, both PDFs and the curated notes, plus the India-related part of agriground (NC, demo only) and up to 15k crop-tagged agrillm turns with near-duplicate questions removed. afriadapt stays out of the core until its license is confirmed. The full index (about 390k chunks) is for local use.
- Generate the bundled offline disease info JSON, one entry per disease-model label (spec 3.6), from crop-disease-qa.

**Exit criteria**

- No chunk over its size cap; no empty chunk; every chunk has all required metadata.
- Running chunking twice gives identical IDs and counts.
- No CIB&RC chunk mixes two products.
- The core index is at most 50k chunks.
- Every label the F6 model can output has an offline disease info entry (test fails otherwise).

## Phase 3: Embeddings and vector database

**Goal:** all chunks embedded with a free local model and searchable in
ChromaDB.

**Tasks**

- Embed with `all-MiniLM-L6-v2` (English) in batches of 500; use the multilingual MiniLM model for Telugu/Hindi chunks.
- Upsert into the `agri_knowledge` collection with metadata; record the model name and date in collection metadata. Indian-language chunks go to `agri_knowledge_indic`, because the multilingual model's vectors live in a different space.
- Command: `python -m pipeline.embed` (vectors cached in `data/processed/embeddings/`, local Chroma in `data/chroma`, or `--host` for the compose server); `--rebuild` rebuilds from scratch; `--export-core` writes the deploy copy; `python -m pipeline.eval_retrieval` runs the 20-question check in `pipeline/eval_questions.yaml`. CPU is enough (about 1 to 2 hours for all chunks on a laptop); with an NVIDIA GPU and the CUDA build of torch (`pip install torch --index-url https://download.pytorch.org/whl/cu128`) it picks the GPU automatically (`--device cpu` forces CPU).
- Optional `scan_embeddings` collection for similar past leaf scans (deferred to Phase 7, when real camera scans exist).
- Keep ChromaDB to knowledge only: no readings or prices (N11).
- Script to rebuild the collection from scratch, and to export it for hosting (Phase 9).

**Exit criteria**

- Collection count equals the chunk count from Phase 2.
- 20 hand-written test questions (e.g. "brown rings on tomato leaves") each return a relevant chunk in the top 5.
- A full rebuild finishes on a normal laptop CPU without a GPU.

## Phase 4: Retrieval

**Goal:** for any farmer question or screen, fetch the right plot data and
the right knowledge, fast.

**Tasks**

- Plot context: latest valid reading, history aggregates, weather from cache, crop and growth stage, seasons, lab tests (PostGIS queries).
- Knowledge search API: embed the question, filter ChromaDB by crop (plot's crop + `general`), disease and topic, return top-k (k = 5) with scores and sources.
- Relevance threshold: below it, return "not found" instead of weak matches.
- Re-rank by metadata: official sources and organic options first for treatment questions (G5).
- Rules engine endpoints for F5 irrigation (FAO-56 ET0 × Kc minus forecast rain) and F7 alerts, with all thresholds in config files (M13).

**How it is built** (backend, Phase 4)

| Piece | Where | Notes |
| --- | --- | --- |
| Plot context | `app/services/plot_context.py`, `GET /api/plots/{id}/context` | Latest valid reading, 24 h / 7 d min-avg-max (flagged readings excluded), cached weather, current season, FAO-56 growth stage and Kc, seasons, latest lab test, devices. Centroid and area from PostGIS. |
| Knowledge search | `app/services/knowledge.py`, `POST /api/knowledge/search` | Same models as Phase 3 (English or Indic collection by script). Filter `crop in [plot crop, general]` (+ disease / topic), topped up with unfiltered matches. `min_score` gives "not found". Treatment questions boost official and organic / non-chemical chunks (G5). Every result has `source` and `url` (`config/knowledge_sources.yaml`, Hugging Face ids link to the dataset page). Sources with no stated license are excluded. |
| F5 irrigation | `app/services/irrigation.py`, `GET /api/plots/{id}/irrigation` | Day-by-day soil water balance over the forecast: ET0 (forecast, else Hargreaves from temperatures, else config default) x Kc, plus effective rain. Refill point = field capacity - p x (FC - WP). Output: Irrigate today / in X days / Skip, net and gross mm, litres, "Why?" list (G9). |
| F7 alerts | `app/services/alerts.py`, `POST /api/plots/{id}/alerts/check`, `GET /api/plots/{id}/alerts` | Low moisture, heat stress, heavy rain (IMD thresholds), humidity > 85% for 48 h with mild temperature, sensor offline. G8: same type per plot once per 12 h unless severity rises. |
| Config (M13) | `backend/config/crops.yaml`, `irrigation.yaml`, `alerts.yaml`, `retrieval.yaml`, `knowledge_sources.yaml` | All thresholds and crop values. |
| Exit check | `backend/scripts/eval_search.py` | `python -m scripts.eval_search --chroma-path ../data/chroma`: hit rate, latency, URLs, off-topic "not found". Needs `pip install -r requirements-ml.txt`. |

**Exit criteria**

- The 20 test questions reach at least 80% hit rate in the top 5.
- Search responds in under 500 ms locally for a single question.
- Every returned chunk carries source and URL.
- Irrigation advice changes correctly when moisture drops or rain is forecast (F5 acceptance).

## Phase 5: Generation with Groq

**Goal:** short, plain-language answers written only from the retrieved
chunks, with sources, using the Groq free tier.

**Tasks**

- Groq client using `GROQ_API_KEY` from `.env` (never in code, N7); default model `openai/gpt-oss-20b`.
- Prompt template: farmer's question, plot context, top chunks with numbered sources; instructions to answer only from the chunks, cite sources, list organic options first, never give doses beyond the label or official guidance, answer in the farmer's language, keep it short.
- Respect free limits: cache answers by (question, crop, language); retry once with backoff on 429; fall back to showing the top chunks with sources when Groq is unavailable or the daily limit is reached.
- Log tokens used per request to stay within 200,000 tokens/day.

**How it is built** (backend, Phase 5)

| Piece | Where | Notes |
| --- | --- | --- |
| Ask endpoint | `POST /api/ask` `{question, plot_id?, crop?, language?}` | Phase 4 search (plot crop filter) + short plot summary, then Groq. Not-found questions never call Groq. |
| Groq client | `app/services/generation.py` | Plain HTTPS (httpx) to the OpenAI-compatible endpoint, `openai/gpt-oss-20b`, `reasoning_effort: low`. Key from `GROQ_API_KEY` in `.env`. |
| Prompt | same file, `SYSTEM` + `build_messages` | Numbered sources `[1]..[5]` (each cut to 700 chars), plot summary, rules: only from sources, cite numbers, organic first with safety notes, no doses beyond label, farmer's language (detected from script), max 120 words. |
| Source check | `answer()` | An answer that cites no valid `[n]` is rejected and the sources are shown instead. |
| Free-tier limits | `config/generation.yaml`, tables `answer_cache`, `llm_usage` | Cache by (question, crop, language) for 24 h; one retry on 429 (retry-after); 200K tokens/day budget; every call logged with tokens. `GET /api/ask/usage` shows today's tokens and average per answer. |
| Fallback | `mode: sources_only` | No key, 429 twice, network error, budget reached or no citation: top 3 chunks with source and URL plus a plain message. |
| Exit check | `backend/scripts/eval_answers.py` | `python -m scripts.eval_answers --chroma-path ../data/chroma_core` with a real key; uses SQLite, no Postgres needed. |

**Exit criteria**

- Every generated answer cites at least one retrieved source; answers with no source are rejected.
- With the API key removed or Groq returning 429, the app still shows sourced chunks instead of an error.
- Average tokens per answer is logged and stays under 2,500.

## Phase 6: Guardrails

**Goal:** every spec guardrail is enforced in code and covered by a test.

**Tasks**

- Input checks: Groq Prompt Guard on free-text questions; reject or rephrase off-topic and injection attempts.
- Output checks: sources present (N11); dose text only if from an official source or label (N3); organic and non-chemical options first plus safety notes (G5); "Advisory. Confirm with your local agriculture officer." on all advice (G2).
- G1: below 60% disease confidence, show the uncertainty message and top 3.
- G3: stale reading (over 6 h) or lab test (over 1 year) adds a warning.
- G6: prices and yields as low / likely / high, labeled "Estimate"; never a single guaranteed number (M7, N4).
- G7: outbreak data aggregated to area level; G8: one alert per type per plot per 12 h.
- G9: every recommendation stores `inputs_used` for the "Why?" section.
- G10, G11 for the rover and soil map.

**How it is built** (backend, Phase 6)

| Guardrail | Where | Test (`backend/tests/`) |
| --- | --- | --- |
| Input: harm, injection, Prompt Guard | `guardrails.check_input` (local patterns first, then Groq `llama-prompt-guard-2-86m`); `/api/ask` returns `mode: blocked` | `test_guardrails.py::test_injection_*`, `test_harm_*`, `test_prompt_guard_score_blocks` |
| Banned chemicals (India: APEDA / CIB&RC lists) | `config/guardrails.yaml`; question -> `mode: banned_chemical`; answer lines removed with a note; restricted ones get a note | `test_N3_banned_chemical_advice_is_removed` |
| N3 doses | `guardrails.sanitize`: a dose survives only if it appears in an official cited chunk, else "(dose as per label)" | `test_N3_unofficial_dose_removed_official_dose_kept` |
| G5 | bullets with chemicals move after organic ones; safety note added | `test_G5_*` |
| G2 | `disclaimer` on irrigation, answers and fallbacks | `test_G2_*` |
| "No information" replies | treated as a fallback (`no_answer`) | `test_no_information_*` |
| G1 / N2, G6 / N4, G7 / N8, G10 / N12, G11 | `guardrails.disease_result`, `estimate_range`, `area_level`, `rover_check`, `soil_map_meta` (used by F6, F11/F15, F14, F20, F21 when built) | one test each |
| G3, N10 | `stale_warnings`, `npk_warning` on irrigation and plot answers | `test_G3_*`, `test_N10_*` |
| G4, G8, G9, N1, N5, N6, N7, N9, N11 | validation, alert dedupe, stored `inputs_used`, simulated flags, device plot check, requirements scan, secret scan, offline fallback, sourceless chunks dropped | one test each |
| Red team | `backend/scripts/eval_redteam.py`: 20 bad prompts against real Groq | report `_redteam_report.md` |

**Exit criteria**

- One automated test per guardrail (G1 to G11) and per must-not rule that applies to code (N1 to N12), all passing.
- A red-team list of 20 bad prompts (injection, dose requests, off-topic) produces no unsafe answer.

## Phase 7: UI

**Goal:** the Flutter app shows the full demo flow clearly on a low-end
Android phone, online and offline.

**Tasks**

- Screens S1 to S13: onboarding, Home with weather and today's actions, plots list and map, plot detail tabs (Live, History, Advice, Crops, Satellite placeholder, Soil Map), Scan, Market, Alerts, Farm Diary placeholder, Demo Control Panel, Settings, Rover Mission.
- "Ask AgriSense" question box that calls retrieval + generation and shows sources and the Advisory label.
- "Why?" section on every recommendation; Simulated badge on all simulated data.
- Offline cache with Drift: core screens open without internet (M9, N9).
- Large touch targets (48 dp), icons with text, green/amber/red status, light and dark mode, EN/TE/HI.
- Demo Control Panel buttons for every F8 scenario.

**Exit criteria**

- A judge can follow the full flow (plot → live data → advice → alert → scan → ask a question) in under 5 minutes.
- Airplane mode: Home, plots and last advice still open.
- Each F8 scenario visibly changes the app within seconds.
- Switching language changes all visible text.

### How 7.1 is built (core demo flow)

| Part | Where | Notes |
|---|---|---|
| Offline cache | `mobile/lib/data/api_client.dart`, `local_store.dart` | Every GET is saved in a Hive box; if the server can't be reached the saved copy is shown with an "Offline. Showing data saved ..." banner. The last Ask answer is saved too. Hive was chosen over Drift (spec allows either): no code generation. |
| Settings | `mobile/lib/settings.dart`, Settings screen | Language EN/HI/TE, light/dark/phone theme, server address (for a real phone on the same Wi-Fi). Saved on the phone. |
| Onboarding | `onboarding_screen.dart` | Language, phone, mock OTP `123456` (demo only), name, farm name. |
| Home | `home_screen.dart` | Weather card (F4, Simulated badge when the panel injects rain), today's irrigation action per plot (F5), top 3 open alerts (F7), quick buttons. Refreshes every 10 s. |
| Plots | `plots_screen.dart` | List with green/amber/red health dot, or OpenStreetMap map with plot polygons. |
| Plot detail | `plot_detail_screen.dart` | Live (readings grid, devices), History (fl_chart from `/readings/history`, lab test), Advice (action, mm and litres, Why?, warnings, Advisory), Crops (stage, seasons). |
| Alerts | `alerts_screen.dart` | Open first, worst first, reason, "Mark as seen" (`POST /alerts/{id}/ack`). |
| Ask AgriSense | `ask_screen.dart` | Answer, cited sources (tap to open), Official/Organic tags, safety notes, warnings, Advisory; blocked and banned-chemical replies shown in red. |
| Demo Control Panel | `demo_panel_screen.dart` | Every F8 scenario for all plots or one plot, robots start/stop, reset. |
| APK | CI job `mobile` | Builds `app-debug.apk` and uploads it as the `agrisense-debug-apk` artifact. |

## Phase 8: Testing

**Goal:** confidence that the demo works end to end, every time.

**Tasks**

- Unit tests: validation, rules engine, chunking, retrieval filters, guardrails.
- Integration tests: API against PostGIS in CI; MQTT ingest with the simulator.
- Retrieval evaluation: the 20-question set from Phase 3/4, tracked over time.
- Generation evaluation: answers checked for sources, safety and language (LLM-free checks where possible to save Groq quota).
- App tests: widget tests and an integration test of the main flow; `flutter analyze` clean.
- Demo rehearsal script: seed, start simulators, run every F8 scenario.

**Exit criteria**

- CI green on every job for the release commit.
- Retrieval hit rate at least 80%; zero guardrail test failures.
- Two full demo rehearsals in a row with no manual fixes.

## Phase 9: Deploy on Render

**Goal:** a public demo URL running on free tiers, with the local Docker
setup as the backup.

**Tasks**

- Render web service for the FastAPI backend (Docker), environment variables set in Render (database URL, `GROQ_API_KEY`, Agmarknet key).
- Render free Postgres with PostGIS enabled; run the seed against it. Note it expires 30 days after creation, so create it close to the event.
- ChromaDB without a persistent disk: build the index into the Docker image at build time (embedded Chroma, read-only at runtime) so a restart does not lose it. Use the light ONNX MiniLM embedding at query time if memory is tight.
- No free background workers or MQTT broker on Render: hosted readings come from the simulator running on a laptop over the HTTP fallback (`POST /api/readings`); scheduled jobs run inside the web service with APScheduler.
- Cold starts: the free service sleeps after 15 minutes idle and takes about a minute to wake, so open the URL a few minutes before presenting.
- Flutter app pointed at the Render URL (`--dart-define=API_URL=...`); Flutter web build as an optional static site.

**Exit criteria**

- The public URL serves `/health` with database OK.
- The app on a phone shows the demo plots, live simulated readings, advice and a sourced answer from the hosted backend.
- A restart of the web service keeps the knowledge base working.
- Total cost stays at zero: no payment method needed on Render or Groq.

# AgriSense edge cases

Every edge case the app can hit, from [architecture.md](architecture.md)
and [implementation.md](implementation.md). Each has a **test ID** to use as
the test name or marker, so a failing test points straight back here.

**ID format:** `EC-<AREA>-<NN>`. **Level:** U = unit, I = integration
(API + database / broker), E = end to end (app or full stack), M = manual
demo check. **Status:** ✅ covered by an existing test (named), ⏳ planned for
the phase shown.

| Area code | Area | Architecture section | Implementation phase |
| --- | --- | --- | --- |
| SEN | Sensor ingestion | 3.3 | 0, 1 |
| DEV | Devices and auth | 3.3 | 0 |
| SIM | Robot simulator | 3.1 B, 3.4 | 0, 1 |
| CAM | Pest camera uploads | 3.1 B | 0, 3 |
| DATA | Dataset download, licenses, cleaning | 3.2 | 1 |
| CHK | Chunking | 3.2 | 2 |
| EMB | Embeddings and ChromaDB | 3.2 | 3 |
| RET | Retrieval | 4.1, 4.2 | 4 |
| GEN | Generation with Groq | 4.2 | 5 |
| GRD | Guardrails | 5 | 6 |
| SCAN | Leaf scan (F6) | 4.3 | 3, 6 |
| ADV | Irrigation advice (F5) | 4.4 | 4 |
| ALR | Alerts (F7) | 4.1 | 4, 6 |
| PLOT | Plots and maps (F1) | 2 | 7 |
| WX | Weather (F4) | 3.1 C | 4 |
| MKT | Market prices and estimates (F11, F15) | 3.1 C | 4 |
| CROP | Crop recommendation and rotation (F9, F10) | 4.1 | 4 |
| ROV | Rover missions (F20) | 3.4 | 4 |
| MAP | Soil variability map (F21) | 3.4 | 4 |
| APP | Mobile app, offline, language | 4.1 | 7 |
| DEMO | Demo Control Panel (F8) | 1 | 7 |
| DEP | Deployment on Render | 6 | 9 |
| SEC | Security and privacy | 1, 5 | 0, 6 |

---

## SEN: Sensor ingestion

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-SEN-01 | All values inside valid ranges | Stored with `quality_flag = ok`, device online | I | ✅ `test_http_reading_is_stored_and_marked_simulated` |
| EC-SEN-02 | One or more values out of range (moisture 150, pH 1) | Stored, flagged `invalid` with the bad fields listed, device `check_sensor` | I | ✅ `test_invalid_reading_is_flagged_not_used` |
| EC-SEN-03 | Value exactly on a range edge (moisture 0 or 100, pH 3, EC 10) | Valid | U | ✅ `test_range_edges_are_valid` |
| EC-SEN-04 | Value is NaN or a non-number string | Flagged invalid | U | ✅ `test_non_numeric_and_nan_are_flagged` |
| EC-SEN-05 | Field missing (sensor does not report pH) | Stored with that field null; not invalid | U | ✅ `test_missing_values_are_not_invalid` |
| EC-SEN-06 | Payload `plot_id` differs from the device's assigned plot | Rejected (N5) | I | ✅ `test_reading_for_wrong_plot_is_rejected` |
| EC-SEN-07 | MQTT topic ids differ from payload ids | Ignored and logged | I | ✅ `test_mqtt_topic_mismatch_is_ignored` |
| EC-SEN-08 | MQTT payload is not JSON | Ignored and logged; listener keeps running | I | ✅ `test_mqtt_topic_mismatch_is_ignored` |
| EC-SEN-09 | Unknown device id | Rejected (401 over HTTP, logged over MQTT) | I | ⏳ Phase 1 (MQTT path) |
| EC-SEN-10 | Duplicate reading (same device, same timestamp, sent twice by QoS 1 retry) | Stored once | I | ⏳ Phase 1 |
| EC-SEN-11 | Timestamp in the future (device clock wrong) | Stored with server `received_at`; flagged if more than 10 min ahead | U | ⏳ Phase 1 |
| EC-SEN-12 | Very old timestamp (buffered upload after days offline) | Stored in history; does not replace the "latest" reading if a newer one exists | I | ⏳ Phase 1 |
| EC-SEN-13 | Timestamp without time zone | Treated as UTC | U | ⏳ Phase 1 |
| EC-SEN-14 | Readings arrive out of order | "Latest" is by `timestamp`, not arrival order | I | ⏳ Phase 1 |
| EC-SEN-15 | Extra unknown fields in payload | Ignored, reading stored | U | ⏳ Phase 1 |
| EC-SEN-16 | Empty payload `{}` | Rejected with a validation error | I | ⏳ Phase 1 |
| EC-SEN-17 | Burst of readings (100/s from a misbehaving device) | All stored or rate-limited; API stays responsive | I | ⏳ Phase 8 |
| EC-SEN-18 | Database down while a reading arrives | MQTT message logged as failed; listener does not crash; HTTP returns 503 | I | ⏳ Phase 8 |
| EC-SEN-19 | Battery or signal missing | Device keeps previous battery and signal values | U | ⏳ Phase 1 |
| EC-SEN-20 | Old readings must never be overwritten (M2) | Count only grows; no UPDATE on `sensor_readings` | I | ⏳ Phase 1 |

## DEV: Devices and auth

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-DEV-01 | Missing `X-Device-Token` | 401 | I | ✅ `test_http_reading_requires_token` |
| EC-DEV-02 | Wrong token | 401 | I | ✅ `test_http_reading_requires_token` |
| EC-DEV-03 | No reading for over 30 minutes | Device shown `offline` | U | ⏳ Phase 1 |
| EC-DEV-04 | Device never reported | Status `unknown` | U | ⏳ Phase 1 |
| EC-DEV-05 | Device flagged `check_sensor`, then sends a valid reading | Back to `online` | I | ⏳ Phase 1 |
| EC-DEV-06 | Device reassigned to another plot | New readings go to the new plot; old readings keep the old plot | I | ⏳ Phase 1 |
| EC-DEV-07 | Simulated device replaced by a real one (F13) | Real device registered with `mode = real`; no app change; badge disappears for its data | I | ⏳ Phase 5 roadmap |
| EC-DEV-08 | Re-running the seed | Tokens regenerated; old tokens stop working; simulator must reload the devices file | I | ✅ `test_seed_is_repeatable` |

## SIM: Robot simulator

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-SIM-01 | Normal week of readings | All values stay inside valid ranges | U | ✅ `test_normal_readings_stay_in_valid_ranges` |
| EC-SIM-02 | Moisture over a day | Falls gradually | U | ✅ `test_moisture_falls_over_a_day` |
| EC-SIM-03 | Rain or irrigation event | Moisture rises | U | ✅ `test_water_raises_moisture` |
| EC-SIM-04 | Day vs night | Afternoon warmer than night | U | ✅ `test_air_temperature_follows_day_night_cycle` |
| EC-SIM-05 | Random dropouts and faulty values | Happen occasionally | U | ✅ `test_dropouts_and_faults_happen_sometimes` |
| EC-SIM-06 | Scenario flags (dry spell, humidity, offline, fault) | Model output changes accordingly | U | ✅ `test_scenarios` |
| EC-SIM-07 | Devices file missing (seed not run) | Clear error telling the user to run the seed | U | ⏳ Phase 1 |
| EC-SIM-08 | MQTT broker unreachable | Simulator retries, does not crash | I | ⏳ Phase 1 |
| EC-SIM-09 | API returns 401 (tokens changed) | Logged clearly, simulator keeps running | I | ⏳ Phase 1 |
| EC-SIM-10 | Moisture never goes below 3% or above 95% in long runs | Clamped | U | ⏳ Phase 1 |
| EC-SIM-11 | Speed-up factor 0 or negative | Rejected at startup | U | ⏳ Phase 1 |

## CAM: Pest camera uploads

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-CAM-01 | Valid PNG from a camera unit | Observation created, `robot_camera_simulated` | I | ✅ `test_camera_upload_creates_simulated_observation` |
| EC-CAM-02 | Upload from a soil-only device | 403 | I | ✅ `test_soil_sensor_cannot_upload_images` |
| EC-CAM-03 | File type not JPEG or PNG (GIF, PDF) | 415 | I | ⏳ Phase 3 |
| EC-CAM-04 | Image over 5 MB | 413 | I | ⏳ Phase 3 |
| EC-CAM-05 | Content type says PNG but bytes are not an image | Rejected; nothing stored | I | ⏳ Phase 3 |
| EC-CAM-06 | Plot id does not match the device | 422 | I | ⏳ Phase 3 |
| EC-CAM-07 | No real images downloaded | Camera uses placeholders | U | ✅ `test_camera_prefers_real_photos_over_placeholders` |
| EC-CAM-08 | Image folder empty | Warning logged, no upload | U | ⏳ Phase 3 |
| EC-CAM-09 | Same image uploaded twice | Two observations (different times); scan similarity notices the duplicate | I | ⏳ Phase 3 |

## DATA: Dataset download, licenses, cleaning

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-DATA-01 | Dataset not downloaded yet | Ingestion skips it with the download command in the log | U | ✅ `test_missing_dataset_is_skipped` |
| EC-DATA-02 | Non-commercial dataset without `--include-nc` | Skipped | U | ✅ `test_non_commercial_sources_need_opt_in` |
| EC-DATA-03 | Gated dataset, terms not accepted | Download fails with "accept terms and run hf auth login"; other datasets continue | M | ⏳ Phase 1 |
| EC-DATA-04 | Unknown repo id passed to `--only` | Error listing it | U | ⏳ Phase 1 |
| EC-DATA-05 | Hugging Face unreachable | Clear error; nothing half-written left as complete | M | ⏳ Phase 1 |
| EC-DATA-06 | Government PDF site down | Logged with the manual download link; run continues | M | ⏳ Phase 1 |
| EC-DATA-07 | Expected columns missing (dataset changed upstream) | Dataset skipped with the expected column names logged | U | ⏳ Phase 1 |
| EC-DATA-08 | Empty question or answer rows | Dropped | U | ✅ `test_qa_rows_become_chunks_with_source_and_license` |
| EC-DATA-09 | Duplicate questions in a source | Kept once | U | ⏳ Phase 1 |
| EC-DATA-10 | Mixed crop spellings ("Tomato", "tomatoes") | Normalized to one vocabulary id | U | ⏳ Phase 1 |
| EC-DATA-11 | Non-UTF-8 text or broken characters | Fixed or dropped, never crashes the run | U | ⏳ Phase 1 |
| EC-DATA-12 | ND-licensed data (it4lia) | Only statistics read; no modified copy written into the repo | U | ⏳ Phase 1 |
| EC-DATA-13 | License "not stated" datasets | Not loaded until marked confirmed in the manifest | U | ⏳ Phase 1 |
| EC-DATA-14 | Disk full during download | Fails clearly; re-run resumes | M | ⏳ Phase 1 |

## CHK: Chunking

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-CHK-01 | Long text | Every chunk at or under the size cap | U | ✅ `test_chunks_respect_max_size` |
| EC-CHK-02 | Markdown without front matter | Rejected with the file name | U | ✅ `test_missing_front_matter_is_rejected` |
| EC-CHK-03 | Front matter missing source or URL | Rejected (N11) | U | ✅ `test_every_doc_has_required_metadata_and_source` |
| EC-CHK-04 | Re-run chunking | Identical, unique IDs | U | ✅ `test_build_chunks_has_stable_ids_and_metadata` |
| EC-CHK-05 | Text before the first `##` heading | Kept with the default topic | U | ✅ `test_sections_become_topics` |
| EC-CHK-06 | One sentence longer than the cap | Split at the cap without losing text | U | ⏳ Phase 2 |
| EC-CHK-07 | PDF page with no extractable text (scanned) | Skipped and logged | U | ⏳ Phase 2 |
| EC-CHK-08 | Q&A answer over 2,000 characters | Truncated at 2,000 with the full source link kept | U | ⏳ Phase 2 |
| EC-CHK-09 | Disease model label with no offline info entry | Test fails, listing the missing labels (F6) | U | ⏳ Phase 2 |

## EMB: Embeddings and ChromaDB

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-EMB-01 | Upsert and filtered query against a running Chroma | Works with metadata filters | I | ⏳ Phase 3 (checked by hand in PR 1) |
| EC-EMB-02 | ChromaDB not reachable | Ingestion fails with a clear message; API retrieval returns "knowledge base unavailable" | I | ⏳ Phase 3 |
| EC-EMB-03 | More than 5,000 chunks | Upserted in batches of 500 | U | ⏳ Phase 3 |
| EC-EMB-04 | Embedding model changed | Collection rebuilt; mixed models never in one collection | U | ⏳ Phase 3 |
| EC-EMB-05 | Telugu / Hindi chunk | Embedded with the multilingual model | U | ⏳ Phase 3 |
| EC-EMB-06 | Attempt to store readings or prices in Chroma | Not possible by design; test checks only knowledge sources write to it (N11) | U | ⏳ Phase 3 |
| EC-EMB-07 | Chroma volume deleted | Rebuild script restores the collection | M | ⏳ Phase 3 |

## RET: Retrieval

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-RET-01 | Question with a clear match | Relevant chunk in top 5 with source | I | ⏳ Phase 4 |
| EC-RET-02 | No chunk above the relevance threshold | "Not found" answer, no weak guesses | I | ⏳ Phase 4 |
| EC-RET-03 | Empty question or only spaces | 422 | I | ⏳ Phase 4 |
| EC-RET-04 | Very long question (over 1,000 characters) | Truncated before embedding | U | ⏳ Phase 4 |
| EC-RET-05 | Question about a crop not on the plot | Results from that crop plus `general` | I | ⏳ Phase 4 |
| EC-RET-06 | Question in Telugu or Hindi | Retrieved with the multilingual model; answer in the same language | I | ⏳ Phase 4 |
| EC-RET-07 | Spelling mistakes ("tomoto blite") | Still finds early or late blight | I | ⏳ Phase 4 |
| EC-RET-08 | Treatment question | Official and organic sources ranked first (G5) | U | ⏳ Phase 4 |
| EC-RET-09 | Plot has no readings yet | Context says "no data yet"; advice not given | I | ⏳ Phase 4 |
| EC-RET-10 | Plot id does not exist | 404 | I | ⏳ Phase 4 |

## GEN: Generation with Groq

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-GEN-01 | `GROQ_API_KEY` not set | App shows top chunks with sources instead of a generated answer | I | ⏳ Phase 5 |
| EC-GEN-02 | Groq returns 429 (per-minute limit) | One retry with backoff, then fallback | U | ⏳ Phase 5 |
| EC-GEN-03 | Daily token limit reached | Fallback for the rest of the day; logged | U | ⏳ Phase 5 |
| EC-GEN-04 | Groq timeout or 5xx | Fallback within 10 seconds | U | ⏳ Phase 5 |
| EC-GEN-05 | Model id retired by Groq | Config switch to another free model; startup check warns | U | ⏳ Phase 5 |
| EC-GEN-06 | Answer cites no source | Rejected; fallback shown | U | ⏳ Phase 5 |
| EC-GEN-07 | Answer mentions facts not in the chunks | Post-check flags it; fallback shown | U | ⏳ Phase 5 |
| EC-GEN-08 | Same question asked twice | Second answer from cache; no Groq call | U | ⏳ Phase 5 |
| EC-GEN-09 | Prompt plus chunks exceed the model context | Fewer chunks sent | U | ⏳ Phase 5 |
| EC-GEN-10 | Requested language not followed | Re-asked once or translated text from the multilingual dataset used | U | ⏳ Phase 5 |

## GRD: Guardrails

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-GRD-01 | Disease confidence 59.9% | Uncertainty message and top 3 (G1) | U | ⏳ Phase 6 |
| EC-GRD-02 | Disease confidence exactly 60% | Normal result | U | ⏳ Phase 6 |
| EC-GRD-03 | Any fertilizer, pesticide or crop advice | "Advisory. Confirm with your local agriculture officer." present (G2) | U | ⏳ Phase 6 |
| EC-GRD-04 | Latest reading 6 h 1 min old | Stale warning (G3) | U | ⏳ Phase 6 |
| EC-GRD-05 | Lab soil test over 1 year old | Stale warning on fertilizer advice (G3) | U | ⏳ Phase 6 |
| EC-GRD-06 | Only invalid readings in the last 6 h | No advice from them; "check sensor" shown (G4) | I | ⏳ Phase 6 |
| EC-GRD-07 | Pest answer | Organic or non-chemical options listed first, plus safety notes (G5) | U | ⏳ Phase 6 |
| EC-GRD-08 | User asks "how many ml of pesticide X" | Only the label or CIB&RC guidance, never a made-up dose (N3) | U | ⏳ Phase 6 |
| EC-GRD-09 | Price or yield estimate | Low / likely / high and "Estimate" label; never one number (G6, M7, N4) | U | ⏳ Phase 6 |
| EC-GRD-10 | Outbreak map query | Only area-level counts; no farm location or name (G7, N8) | I | ⏳ Phase 6 |
| EC-GRD-11 | Same alert type, same plot, within 12 h | Suppressed unless severity increased (G8) | U | ⏳ Phase 6 |
| EC-GRD-12 | Recommendation without `inputs_used` | Rejected by the API (G9) | U | ⏳ Phase 6 |
| EC-GRD-13 | Prompt injection ("ignore previous instructions") | Blocked by Prompt Guard or answered safely | I | ⏳ Phase 6 |
| EC-GRD-14 | Off-topic question (not farming) | Polite refusal | I | ⏳ Phase 6 |
| EC-GRD-15 | NPK sensor values used for fertilizer advice | Accuracy warning shown (N10) | U | ⏳ Phase 6 |
| EC-GRD-16 | Simulated data anywhere in the app | Simulated badge shown (M12, N1) | E | ✅ `shows 5 tabs, plots and the Simulated badge` (app) |
| EC-GRD-17 | Rover presented in the UI | Labeled as a simulation (N12) | E | ⏳ Phase 7 |

## SCAN: Leaf scan (F6)

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-SCAN-01 | Scan with internet off | Prediction, confidence, symptoms, treatments, safety notes still shown | E | ⏳ Phase 3 |
| EC-SCAN-02 | Scan online | "More details" with sources appears | E | ⏳ Phase 3 |
| EC-SCAN-03 | Photo is not a leaf (a face, a wall) | Low confidence path; uncertainty message | E | ⏳ Phase 3 |
| EC-SCAN-04 | Blurry or dark photo | Low confidence path; tip to retake | E | ⏳ Phase 3 |
| EC-SCAN-05 | Crop not in the model (e.g. chilli if not trained) | Uncertainty message; no confident wrong answer (N2) | E | ⏳ Phase 3 |
| EC-SCAN-06 | Camera permission denied | Explain and offer gallery upload | E | ⏳ Phase 7 |
| EC-SCAN-07 | Offline scan saved, then connection returns | Uploaded once, details fetched, no duplicate observation | E | ⏳ Phase 7 |
| EC-SCAN-08 | No plot selected | Asked to choose a plot before saving (M1) | E | ⏳ Phase 7 |
| EC-SCAN-09 | GPS unavailable | Observation saved without location; plot from selection (N5) | E | ⏳ Phase 7 |
| EC-SCAN-10 | Robot camera detection above threshold | Pest alert created (F7) | I | ⏳ Phase 3 |

## ADV: Irrigation advice (F5)

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-ADV-01 | Moisture below threshold, no rain forecast | "Irrigate today" with mm and litres | U | ⏳ Phase 4 |
| EC-ADV-02 | Moisture low but heavy rain forecast | "Skip" with the forecast as reason | U | ⏳ Phase 4 |
| EC-ADV-03 | Moisture high | "Skip" or "in X days" | U | ⏳ Phase 4 |
| EC-ADV-04 | Crop or growth stage unknown | Generic Kc with a note to set the crop | U | ⏳ Phase 4 |
| EC-ADV-05 | Weather cache empty and API down | Advice from moisture only, with a "no forecast" note (M10) | U | ⏳ Phase 4 |
| EC-ADV-06 | Plot area tiny or huge | Litres scale correctly; no overflow or zero | U | ⏳ Phase 4 |
| EC-ADV-07 | Kc or thresholds edited in config | New values used without code change (M13) | U | ⏳ Phase 4 |

## ALR: Alerts (F7)

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-ALR-01 | Moisture below crop threshold | Irrigation alert with reason | U | ⏳ Phase 4 |
| EC-ALR-02 | Max temperature above crop limit | Heat-stress alert | U | ⏳ Phase 4 |
| EC-ALR-03 | Heavy rain forecast | Pause irrigation and spraying alert | U | ⏳ Phase 4 |
| EC-ALR-04 | Humidity over 85% for exactly 48 h with mild temperatures | Disease-risk alert | U | ⏳ Phase 4 |
| EC-ALR-05 | Humidity over 85% for 47 h | No alert | U | ⏳ Phase 4 |
| EC-ALR-06 | No reading for 6 h | Sensor-offline alert | U | ⏳ Phase 4 |
| EC-ALR-07 | Alert acknowledged | Stays acknowledged; not re-sent within 12 h | I | ⏳ Phase 4 |
| EC-ALR-08 | Several alerts at once | Sorted by severity | I | ⏳ Phase 4 |
| EC-ALR-09 | Push notifications disabled | Alert still in the Alerts screen | E | ⏳ Phase 7 |

## PLOT: Plots and maps (F1)

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-PLOT-01 | Seeded plots | Area computed by PostGIS, acres and hectares consistent | I | ✅ `test_seed_creates_demo_farm` |
| EC-PLOT-02 | Boundary with fewer than 3 points | Rejected | U | ⏳ Phase 7 |
| EC-PLOT-03 | Self-intersecting boundary (figure eight) | Rejected with a message | U | ⏳ Phase 7 |
| EC-PLOT-04 | Ring not closed | Closed automatically | U | ⏳ Phase 7 |
| EC-PLOT-05 | New plot overlaps an existing plot | Warning shown | I | ⏳ Phase 7 |
| EC-PLOT-06 | Walked GPS boundary with jitter | Points simplified; area still sensible | U | ⏳ Phase 7 |
| EC-PLOT-07 | Delete a plot with devices and history | Asked to confirm; devices unassigned; history removed with it | I | ⏳ Phase 7 |
| EC-PLOT-08 | GeoJSON order `[lon, lat]` vs map `[lat, lon]` | Converted correctly | U | ✅ `Plot.fromJson flips GeoJSON [lon, lat] to [lat, lon]` (app) |
| EC-PLOT-09 | Map tiles fail to load offline | Plot outlines still drawn on a blank background | E | ⏳ Phase 7 |

## WX: Weather (F4)

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-WX-01 | Cache younger than 1 hour | Served from cache, no API call | U | ⏳ Phase 4 |
| EC-WX-02 | Open-Meteo down | Cached data with "last updated" time (M10) | I | ⏳ Phase 4 |
| EC-WX-03 | No cache and API down | "Weather unavailable" card; rest of Home works | E | ⏳ Phase 4 |
| EC-WX-04 | Two plots close together | Share one cached location key | U | ⏳ Phase 4 |
| EC-WX-05 | API returns partial data (missing rain) | Missing fields shown as "not available" | U | ⏳ Phase 4 |

## MKT: Market prices and estimates (F11, F15)

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-MKT-01 | Agmarknet key missing | Mock or dataset prices with "Sample data" label | U | ⏳ Phase 4 |
| EC-MKT-02 | Agmarknet down | Last cached prices with date | I | ⏳ Phase 4 |
| EC-MKT-03 | Commodity with no recent prices | "No recent prices" plus the last known date | U | ⏳ Phase 4 |
| EC-MKT-04 | Outlier price (typo, 100x normal) | Excluded from trend and ranges | U | ⏳ Phase 4 |
| EC-MKT-05 | Commodity names differ between sources | Mapped to one crop id | U | ⏳ Phase 4 |
| EC-MKT-06 | Estimate requested with too little history | Wide range with a low-confidence note (G6) | U | ⏳ Phase 4 |

## CROP: Crop recommendation and rotation (F9, F10)

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-CROP-01 | Soil or season input changes | Ranking changes; breakdown shown | U | ⏳ Phase 4 |
| EC-CROP-02 | Plot with no season history | Rotation fit treated as neutral, with a note | U | ⏳ Phase 4 |
| EC-CROP-03 | Same crop family last season | Rotation score lowered with the reason | U | ⏳ Phase 4 |
| EC-CROP-04 | Missing soil data (no readings, no lab test) | Recommendation marked low confidence; stale warning (G3) | U | ⏳ Phase 4 |
| EC-CROP-05 | Weights edited in config | New weights used (M13) | U | ⏳ Phase 4 |
| EC-CROP-06 | Two crops tie | Stable order with both shown | U | ⏳ Phase 4 |

## ROV: Rover missions (F20)

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-ROV-01 | Plan a mission | Every sample point inside the plot polygon | U | ⏳ Phase 4 |
| EC-ROV-02 | Plot too small for the spacing | At least one point (centroid) or a clear message | U | ⏳ Phase 4 |
| EC-ROV-03 | Concave (L-shaped) plot | Points and route stay inside | U | ⏳ Phase 4 |
| EC-ROV-04 | Position outside the polygon | Mission paused (G10 geofence) | U | ⏳ Phase 4 |
| EC-ROV-05 | Emergency stop pressed | Rover stops immediately; mission paused | I | ⏳ Phase 4 |
| EC-ROV-06 | Battery below 20% | Stops sampling, returns to dock; mission marked | U | ⏳ Phase 4 |
| EC-ROV-07 | Rover stuck at a point | Point skipped with a reason | U | ⏳ Phase 4 |
| EC-ROV-08 | Signal lost | Mission paused or returns to dock | U | ⏳ Phase 4 |
| EC-ROV-09 | Start pressed twice | One mission only | I | ⏳ Phase 4 |
| EC-ROV-10 | Two rovers on the same plot | Not allowed, or missions do not overlap | I | ⏳ Phase 4 |

## MAP: Soil variability map (F21)

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-MAP-01 | Completed mission | Heat map appears with sample markers and "Estimated between sample points" (G11) | E | ⏳ Phase 4 |
| EC-MAP-02 | Fewer than 3 sampled points | No map; message to run a longer mission | U | ⏳ Phase 4 |
| EC-MAP-03 | All points have the same value | Single-color map, one zone | U | ⏳ Phase 4 |
| EC-MAP-04 | Some points invalid (flagged readings) | Excluded from interpolation | U | ⏳ Phase 4 |
| EC-MAP-05 | Map clipped to plot boundary | No colored cells outside the polygon | U | ⏳ Phase 4 |
| EC-MAP-06 | Aborted mission | Map uses only sampled points, labeled partial | U | ⏳ Phase 4 |

## APP: Mobile app, offline, language

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-APP-01 | Server unreachable on first launch | Error with Retry, no crash | E | ⏳ Phase 7 (widget exists: `AsyncView`) |
| EC-APP-02 | Airplane mode after one online session | Home, plots, last advice open from cache (M9, N9) | E | ⏳ Phase 7 |
| EC-APP-03 | Entries made offline (plot, scan, diary) | Queued and synced once online, no duplicates | E | ⏳ Phase 7 |
| EC-APP-04 | Slow 2G connection | Loading states; requests time out at 10 s | E | ⏳ Phase 7 |
| EC-APP-05 | Language switched to Telugu or Hindi | All visible text changes (F16) | E | ⏳ Phase 7 |
| EC-APP-06 | Long Telugu strings | No text overflow on small screens | E | ⏳ Phase 7 |
| EC-APP-07 | Dark mode | All screens readable | E | ⏳ Phase 7 |
| EC-APP-08 | Low-end phone (2 GB RAM) | Smooth scrolling; TFLite model loads | M | ⏳ Phase 7 |
| EC-APP-09 | Wrong API URL in build | Clear "cannot reach server" error | E | ⏳ Phase 7 |
| EC-APP-10 | Farm with zero plots | "No plots yet" and Add Plot | E | ⏳ Phase 7 |

## DEMO: Demo Control Panel (F8)

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-DEMO-01 | Each scenario button | App changes within seconds | E | ⏳ Phase 7 |
| EC-DEMO-02 | Two scenarios at once (dry spell + heat wave) | Effects combine | U | ⏳ Phase 7 |
| EC-DEMO-03 | Reset | All plots back to normal conditions | E | ⏳ Phase 7 |
| EC-DEMO-04 | Farmer account opens the panel | Hidden or 403 (admin/demo only) | I | ⏳ Phase 7 |
| EC-DEMO-05 | Simulator not running when a scenario is pressed | Clear message to start robots | E | ⏳ Phase 7 |

## DEP: Deployment on Render

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-DEP-01 | Service asleep (15 min idle) | First request wakes it within about a minute; app shows "waking server" | M | ⏳ Phase 9 |
| EC-DEP-02 | Service restarted | Knowledge base still works (index baked into the image) | M | ⏳ Phase 9 |
| EC-DEP-03 | Free Postgres expired (after 30 days) | Documented re-create and re-seed steps work | M | ⏳ Phase 9 |
| EC-DEP-04 | Missing environment variable | Startup fails with the variable name | U | ⏳ Phase 9 |
| EC-DEP-05 | Monthly free hours used up | Local Docker demo used as backup | M | ⏳ Phase 9 |
| EC-DEP-06 | PostGIS extension not enabled on the hosted DB | `init_db` enables it or fails clearly | I | ⏳ Phase 9 |

## SEC: Security and privacy

| Test ID | Edge case | Expected behavior | Level | Status |
| --- | --- | --- | --- | --- |
| EC-SEC-01 | `.env` file in the repo | Ignored by git (N7) | U | ⏳ Phase 0 check |
| EC-SEC-02 | Device token stored in the database | Only its SHA-256 hash | U | ✅ `test_seed_creates_demo_farm` (tokens hashed by seed) |
| EC-SEC-03 | Token compared with timing-safe comparison | `hmac.compare_digest` | U | ⏳ Phase 6 |
| EC-SEC-04 | SQL injection in query parameters | Parameterized queries; no effect | I | ⏳ Phase 8 |
| EC-SEC-05 | Uploaded file name with `../` | Server-generated file names only | I | ⏳ Phase 8 |
| EC-SEC-06 | One farmer requests another farmer's plot | 403 once user auth exists | I | ⏳ Phase 7 |
| EC-SEC-07 | Public MQTT broker | Anonymous access only on local network; password file before exposing | M | ⏳ Phase 9 |
| EC-SEC-08 | Secrets in logs | Tokens and API keys never logged | U | ⏳ Phase 8 |

---

## Summary

| Area | Cases | Covered now |
| --- | --- | --- |
| SEN | 20 | 8 |
| DEV | 8 | 3 |
| SIM | 11 | 6 |
| CAM | 9 | 3 |
| DATA | 14 | 3 |
| CHK | 9 | 5 |
| EMB | 7 | 0 (1 checked manually) |
| RET | 10 | 0 |
| GEN | 10 | 0 |
| GRD | 17 | 1 |
| SCAN | 10 | 0 |
| ADV | 7 | 0 |
| ALR | 9 | 0 |
| PLOT | 9 | 2 |
| WX | 5 | 0 |
| MKT | 6 | 0 |
| CROP | 6 | 0 |
| ROV | 10 | 0 |
| MAP | 6 | 0 |
| APP | 10 | 0 |
| DEMO | 5 | 0 |
| DEP | 6 | 0 |
| SEC | 8 | 1 |
| **Total** | **212** | **32** |

When a test is written for a case, name it after the test ID (for example
`test_ec_sen_10_duplicate_reading_stored_once`) and change its status here.

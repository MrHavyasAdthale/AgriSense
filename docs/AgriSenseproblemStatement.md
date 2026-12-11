# AgriSense: From Soil to Market, Smarter Farming Decisions

_Problem statement, product specification (hackathon edition) and data dictionary._

This is the single reference for the project. Part A is the full problem
statement and specification (converted from `AgriSense_Problem_Statement.txt`
without changing its content). Part B is the data dictionary: every table,
column, unit and allowed value in the database, the robot interface, and the
external datasets and APIs we use.

**Contents**

- Part A: Problem statement and specification
  - 1. Overview · 2. Users · 3. Data · 4. Must Do · 5. Must Not Do · 6. Guardrails
  - 7. UI (Mobile App) · 8. Tech Constraints · 9. Phases · 10. Feature Specifications (F1 to F21) · 11. Feature-to-Screen-to-Phase Map
- Part B: Data dictionary
  - B1. Conventions · B2. Database tables · B3. Robot interface (MQTT and HTTP) · B4. Validation and status rules · B5. Knowledge base (ChromaDB) · B6. External datasets · B7. Live APIs
- Part C: Build status

---

# Part A: Problem statement and specification


## 1. Overview

#### Problem

Most small and medium farmers decide what to plant, when to irrigate, how much fertilizer to apply and how to handle pests based on experience, guesswork or advice from input sellers, not on data from their own fields. Soil is tested rarely. Plot-wise crop history is not recorded, which leads to poor crop rotation and recurring pest cycles. Pests and diseases are usually noticed only after damage has spread. Weather is increasingly unpredictable, and farmers have little visibility into market prices when choosing crops.

Existing tools solve these problems separately (weather apps, one-time soil tests, standalone disease identification apps), so farmers never get one clear answer to the question: "What should I do on my field today?"

#### Solution

AgriSense is an integrated hardware and software platform. Field sensors continuously monitor soil conditions for each plot. The app combines this sensor data with crop history, weather forecasts, camera-based pest and disease detection and market prices to give farmers simple, explainable recommendations on crop choice, rotation, irrigation, fertilization and pest control.

#### Hackathon Scope: the Field Robot Is Simulated

The AgriSense field robot (the in-field hardware unit that tests the soil and watches for pests) is NOT built for the hackathon. It is fully SIMULATED in software:

- Soil sensing is simulated by a sensor simulator script.
- The robot's pest camera is simulated by a camera simulator that sends sample leaf/pest images.
- The robot's movement through the field is simulated by a rover simulator: a virtual rover drives a route inside the plot, stops at sampling points and tests the soil at each one.

Both simulators send data through exactly the same interface the real robot will use, so the physical robot can be connected later with no change to the app. All simulated data is labeled "Simulated" in the app. Full details: Section 3.7.

#### One-line Pitch

Farmers make critical decisions without timely, plot-level data; AgriSense combines field sensors, crop history, weather, AI pest detection and market prices into one system that gives explainable, actionable farming advice.

## 2. Users

#### Primary User: Farmer

- Small or medium landholder managing one or more plots.
- May have limited literacy, limited English and a low-end Android phone.
- Often has weak or no internet connectivity in the field.
- Needs: simple daily advice, alerts, pest identification, price information.

#### Secondary User: Agronomist / Extension Officer

- Advises multiple farmers.
- Needs: view of multiple farms, outbreak map, ability to review recommendations and edit crop and rotation rules.

#### Tertiary User: Admin / Developer

- Manages devices, sensor simulator, rule configurations and data exports.
- Needs: device status, raw data access, scenario controls for testing and demos.

#### Demo Audience: Hackathon Judges

- Must be able to understand the full flow within 3 to 5 minutes.
- Scenario Control Panel (F8) exists specifically to show live system reactions.

## 3. Data

### 3.1 Data Entities

```text
User          : id, name, phone, preferred language, role
Farm          : id, user id, name, village/district
Plot          : id, farm id, name, boundary polygon, area (acres and
                hectares, auto-computed), soil type, irrigation
                source, current crop, color on map
Device        : id, plot id, mode (simulated/real), unit type
                (soil sensor / pest camera), status, battery,
                signal, last seen time
SensorReading : device id, plot id, timestamp, soil moisture (%),
                soil temperature (C), pH, EC (dS/m), air temperature
                (C), humidity (%), optional N/P/K, quality flag;
                for rover readings also: latitude, longitude,
                probe depth (cm), mission id, sample point id
RoverMission  : id, plot id, device id, status (planned / running /
                paused / returning / completed / aborted), sampling
                pattern, point spacing (m), planned route, start and
                end time, distance covered, battery at start and end
SamplePoint   : mission id, point number, latitude, longitude,
                status (pending / sampled / skipped), skip reason
RoverPosition : device id, mission id, timestamp, latitude,
                longitude, heading, speed, battery (live track)
LabSoilTest   : plot id, date, N, P, K, organic carbon, pH, EC,
                micronutrients, source (manual / soil health card)
Season        : plot id, crop, variety, sowing date, harvest date,
                yield, total cost, sale price
Observation   : plot id, image, predicted disease/pest, confidence,
                GPS location, timestamp, verified (yes/no)
Alert         : plot id, type, severity, message, reason, created
                time, acknowledged (yes/no)
Recommendation: plot id, type, output, inputs used, explanation
                text, created time
WeatherCache  : location, current conditions, 7-day forecast,
                fetched time
MarketPrice   : commodity, market, date, min/max/modal price
ExpenseEntry  : plot id, season id, category, amount, date, note
```

### 3.2 Data Sources

```text
Soil and field sensors : Sensor simulator (hackathon), ESP32 devices
                         (roadmap)
Weather                : Open-Meteo API (free, no key required)
Market prices          : data.gov.in Agmarknet API (free key), with
                         mock data fallback
Maps                   : OpenStreetMap tiles
Disease images         : PlantVillage public dataset for model
                         training
Satellite imagery      : Copernicus Sentinel-2 (roadmap)
Lab soil tests         : Manual entry or Soil Health Card details
Agronomy knowledge base: Public crop guides, disease/pest fact
                         sheets and package-of-practices documents
                         from agricultural universities and
                         government sources, stored in ChromaDB
```

### 3.3 Sensor Payload Format (Same for Simulator and Real Hardware)

```text
{
  "device_id": "DEV-001",
  "plot_id": "PLOT-001",
  "timestamp": "2026-12-11T09:30:00Z",
  "soil_moisture": 32.4,
  "soil_temp": 24.1,
  "ph": 6.8,
  "ec": 0.45,
  "air_temp": 29.3,
  "humidity": 64.0,
  "battery": 87,
  "signal": -71
}
Rover readings use the same payload plus:
  "lat": 16.5062, "lon": 80.6480, "depth_cm": 15,
  "mission_id": "MIS-001", "point_id": 7
```

### 3.4 Simulated Data Rules

- Soil moisture falls gradually over the day; rises after irrigation or rain events.
- Temperature follows a day-night cycle.
- pH and EC drift slowly over days.
- Small random noise on every reading.
- Occasional dropouts and faulty values to test validation.

### 3.5 Valid Ranges (Readings Outside Are Flagged, Not Used for Advice)

```text
Soil moisture   : 0 to 100 %
Soil temperature: -5 to 60 C
pH              : 3 to 10
EC              : 0 to 10 dS/m
Humidity        : 0 to 100 %
```

### 3.6 Storage Layout (Where Each Kind of Data Lives)

PostgreSQL + PostGIS (structured and time-series data): Users, farms, plots (polygons), devices, sensor readings, lab soil tests, seasons, observations, alerts, recommendations, weather cache, market prices, expenses.

ChromaDB (vector database, semantic search): Collection "agri_knowledge"

  - Text chunks from crop guides, disease and pest fact sheets, treatment and safety guidance, rotation and fertilizer notes.
  - Metadata per chunk: crop, disease/pest name, topic (symptoms / treatment / prevention / nutrition / rotation), language, source document, source URL, date added.
  - Embeddings: free local model via sentence-transformers (e.g., all-MiniLM-L6-v2; a multilingual model such as paraphrase-multilingual-MiniLM-L12-v2 for Telugu/Hindi).

Collection "scan_embeddings" (optional)

  - Image embeddings of past leaf scans with metadata (plot id, predicted label, confidence, date, verified yes/no).
  - Used to find visually similar past cases.

Local device storage (SQLite via Drift): Offline cache of the farmer's own plots, latest readings, advice, alerts, diary entries and queued uploads.

Bundled offline disease info file (shipped inside the app): A small JSON file with one entry per label the disease model can output: crop, disease/pest name (in each supported language), short symptoms, organic and chemical management options, safety notes and source. Generated from the same documents loaded into ChromaDB, and regenerated whenever the model or knowledge base changes, so both stay consistent.

Rule: ChromaDB is used only for knowledge retrieval and similarity search. Sensor readings, prices and all other records stay in PostgreSQL, which handles time ranges, aggregation and relationships.

### 3.7 Field Robot Simulation (Hackathon)

#### What Is Simulated

The entire field robot. No physical hardware is required for the hackathon demo. Each simulated robot is registered as a Device with mode = "simulated" and assigned to a plot.

#### Simulated Robot Part 1: Soil Sensor Unit

- A Python simulator script acts as one robot per plot.
- Publishes readings in the payload format of 3.3 every 1 to 5 minutes (demo speed; real robot every 15 to 30 minutes).
- Follows the realistic data rules in 3.4.
- Reports simulated battery and signal values.

#### Simulated Robot Part 2: Pest Camera Unit

- A camera simulator script picks images from a local folder of sample leaf/pest photos (e.g., PlantVillage test images) and uploads them for a plot at set intervals or on demand.
- The server runs the same disease model (F6) on each image and saves the result as an Observation marked "Robot camera (simulated)".
- Detections above the confidence threshold create a pest alert (F7).

#### Same Interface As the Real Robot

- Soil data : MQTT topic agrisense/{plot_id}/{device_id}/soil (HTTP POST fallback), payload as in 3.3.
- Images    : HTTP POST /api/devices/{device_id}/images with plot id, timestamp and image file.
- Same device token authentication for simulated and real units.
- Switching from simulated to real = registering the real device and stopping the simulator. No app or backend code changes.

#### Simulated Robot Part 3: Field Rover (Moving Robot)

- A rover simulator script acts as a moving robot that drives through a plot and tests the soil at many points (F20).
- Mission planning: generates sampling points inside the plot polygon using a grid or zigzag pattern with configurable spacing (e.g., 10 to 20 m); points outside the polygon are rejected.
- Movement: drives point to point at a set speed with a demo speed multiplier; publishes its live position every 1 to 2 seconds.
- Sampling: pauses at each point to simulate pushing the soil probe in, then publishes one reading with GPS location.
- Realistic field variation: soil values come from a hidden variation map per plot (e.g., a wetter low corner, a patch of low pH) plus noise, so the soil map (F21) shows real-looking zones.
- Camera: optionally captures a leaf image at some points via the camera unit interface (Part 2).
- Battery: drains with distance; below 20% the rover stops sampling and returns to its dock; mission marked accordingly.
- Events: can simulate a stuck rover or lost signal (skips the point with a reason, or pauses the mission).

#### Rover Interface (Same for Simulated and Real Rover)

- Position : MQTT agrisense/{plot_id}/{device_id}/position
- Readings : MQTT agrisense/{plot_id}/{device_id}/soil (payload 3.3 with location fields)
- Status   : MQTT agrisense/{plot_id}/{device_id}/mission
- Commands : MQTT agrisense/{device_id}/command (start mission, pause, resume, return to dock, emergency stop)

#### Control and Labeling

- Simulators are started/stopped and steered from the Demo Control Panel (F8).
- Every reading, image, observation and alert from a simulated robot carries mode = "simulated" and shows a "Simulated" badge in the app (M12, N1).

## 4. Must Do

- **M1.** Link every reading, recommendation, alert and record to a specific plot.
- **M2.** Store all sensor readings as time-series history; never overwrite old readings.
- **M3.** Show the reason behind every recommendation in plain language.
- **M4.** Use the same data interface for simulated and real sensors.
- **M5.** Validate all incoming sensor data and flag invalid readings.
- **M6.** Show a confidence level for every AI pest/disease prediction.
- **M7.** Show market price forecasts as ranges, never as single guaranteed numbers.
- **M8.** Work on low-end Android phones.
- **M9.** Cache key data so core screens open without internet.
- **M10.** Handle failures of external APIs (weather, prices) gracefully using cached or mock data, with a visible "last updated" time.
- **M11.** Include a seed script that creates a demo farmer with 3 plots, crop history and simulated devices so the app is demo-ready.
- **M12.** Clearly label simulated data as simulated inside the app.
- **M13.** Keep all agronomic rules (crop coefficients, rotation rules, thresholds) in editable config files, not hardcoded.

## 5. Must Not Do

- **N1.** Must not present simulated sensor data as real field data.
- **N2.** Must not give a confident pest/disease diagnosis when model confidence is low.
- **N3.** Must not recommend specific pesticide doses beyond what is on the product label or official guidance.
- **N4.** Must not show price or yield predictions as guaranteed.
- **N5.** Must not rely on live phone GPS alone to decide which plot a reading belongs to (use plot polygons and device assignment).
- **N6.** Must not use paid APIs, paid services or paid libraries.
- **N7.** Must not store secrets or API keys in source code.
- **N8.** Must not share a farmer's exact location or personal data with other users (community features use anonymized, area-level data only).
- **N9.** Must not block the user when the internet is unavailable.
- **N10.** Must not use advice from low-cost NPK sensors alone for fertilizer decisions without a stale-data or accuracy warning.
- **N11.** Must not store sensor readings, market prices or other transactional records in ChromaDB; must not show knowledge base text to the farmer without naming its source.
- **N12.** Must not claim that a physical rover or real autonomous navigation exists; the rover is a simulation for the hackathon and must be presented as one.

## 6. Guardrails

#### G1. Low-Confidence AI

If disease detection confidence is below 60%, show: "Uncertain result. Please consult an agriculture expert." Show top 3 possibilities instead of one answer.

#### G2. Advisory Disclaimer

All fertilizer, pesticide and crop recommendations are labeled "Advisory. Confirm with your local agriculture officer."

#### G3. Stale Data Warning

If the latest sensor reading is older than 6 hours, or the latest lab soil test is older than 1 year, show a warning on the related recommendation.

#### G4. Sensor Fault Handling

Readings outside valid ranges are flagged and excluded from recommendations; the device is marked "Check sensor".

#### G5. Chemical Safety

Pesticide suggestions always include organic or non-chemical options first, plus safety notes (protective gear, waiting period before harvest).

#### G6. Forecast Uncertainty

Price and yield forecasts are displayed with low, likely and high values and the label "Estimate".

#### G7. Privacy

Outbreak map shows detections at area level (for example, within a few km), never exact farm locations or farmer names.

#### G8. Alert Fatigue

Do not send the same alert type for the same plot more than once in 12 hours unless severity increases.

#### G9. Explainability

Every recommendation screen has a "Why?" section listing the inputs used (moisture, forecast, crop stage, etc.).

#### G10. Rover Safety

- Geofence: the rover's route and position must stay inside the plot polygon; a position outside it pauses the mission.
- Emergency stop button always visible on the rover screen.
- Automatic return to dock on low battery or lost signal.
- Real rover (roadmap): obstacle detection and stop near people or animals; never left to operate unsupervised in testing. These rules are enforced in the simulator too, so the logic is ready for the real rover.

#### G11. Soil Map Accuracy

The soil variability map (F21) is an estimate between sampled points; it shows sampled point markers and the label "Estimated between sample points".

## 7. UI (Mobile App)

### 7.1 Design Principles

- Simple, large touch targets (minimum 48 dp).
- Icons alongside text on all main actions.
- Color-coded status: green (good), amber (attention), red (act now).
- Minimal typing; prefer taps, selections and photos.
- Language selection on first launch; all text translatable.
- Light and dark mode.
- Bottom navigation with 5 tabs.

### 7.2 Navigation Structure

```text
Bottom navigation:
  [Home]  [Plots]  [Scan]  [Market]  [Alerts]
Side menu:
  Profile, Language, Farm Diary, Settings, Demo Control Panel
  (admin/demo only), About
```

### 7.3 Screens

#### S1. Onboarding / Login

Language choice, phone login (mock OTP for demo), farm name.

#### S2. Home (Today's Actions)

- Weather card for the farm (F4).
- "Today's actions" list: irrigation advice, alerts, pending tasks, one card per plot (F5, F7).
- Quick buttons: Scan Leaf, Add Plot, View Prices.

#### S3. Plots List

List of plots with color, crop, area and health status badge.

#### S4. Plot Map / Create Plot

Map view with plot polygons; draw a boundary or walk it with GPS (F1).

#### S5. Plot Detail (Tabbed)

- **Tab A, Live:** current sensor values, device status (F2)
- **Tab B, History:** charts of soil parameters over time, lab test history (F3)
- **Tab C, Advice:** irrigation (F5), fertilizer (F12), with "Why?" sections
- **Tab D, Crops:** crop history, rotation suggestion (F9), crop recommendation (F10)
- **Tab E, Satellite:** crop health map (F18, roadmap placeholder)
- **Tab F, Soil Map:** soil variability heat map and zones from rover missions (F21)

#### S6. Scan (Pest/Disease)

Camera capture, result card with confidence, top-3 predictions, symptoms, treatments, save to plot (F6).

#### S7. Outbreak Map

Area-level map of nearby pest/disease reports (F14, roadmap).

#### S8. Market

Crop selector, current prices at nearby markets, trend chart, estimate range (F11, F15).

#### S9. Alerts

List of alerts sorted by severity with reason and suggested action; acknowledge button (F7).

#### S10. Farm Diary

Expense and activity entries per plot and season; profit summary (F19, roadmap).

#### S11. Demo Control Panel

Scenario buttons and simulator controls (F8).

#### S12. Settings

Language, voice readout toggle (F16), offline sync status (F17), units, notifications.

#### S13. Rover Mission

Map of the plot with planned sampling points, rover's live position and route trail, progress (points sampled / total), battery, status; buttons: Plan mission, Start, Pause, Return to dock, Emergency stop; "Simulated" badge (F20). Opened from Plot Detail and from the Home quick buttons.

## 8. Tech Constraints (Free Tools Only)

All tools must be free and open source, or free-tier without any payment method required.

```text
Mobile app       : Flutter (Dart)
State management : Riverpod
Local storage    : Drift (SQLite) or Hive for offline cache
Maps             : flutter_map with OpenStreetMap tiles
Charts           : fl_chart
Backend API      : Python FastAPI
Database         : PostgreSQL + PostGIS (plot polygons)
                   (TimescaleDB open-source edition optional for
                   time series)
Vector database  : ChromaDB (open source, self-hosted, persistent
                   mode) for the agronomy knowledge base and scan
                   similarity search
Embeddings       : sentence-transformers (free local models); no
                   paid embedding APIs
Device messaging : Eclipse Mosquitto (MQTT broker) + HTTP fallback
Scheduled jobs   : APScheduler (simple) or Celery + Redis
Robot simulator  : Python scripts (paho-mqtt, requests) for the
                   soil sensor unit, pest camera unit and field
                   rover (Section 3.7)
Geometry / maps  : Shapely (sampling points inside polygons),
                   NumPy/SciPy (interpolation for soil maps)
AI model         : TensorFlow / Keras, exported to TensorFlow Lite
                   for on-device inference
Training data    : PlantVillage dataset (public)
Training compute : Google Colab free tier or Kaggle Notebooks
Weather          : Open-Meteo API (no key)
Market prices    : data.gov.in Agmarknet API (free registration)
Push alerts      : Firebase Cloud Messaging (free) or local
                   notifications
Voice readout    : flutter_tts (uses device text-to-speech)
Translations     : Flutter ARB localization files
Satellite        : Copernicus Data Space Ecosystem (roadmap)
Containers       : Docker + Docker Compose
Version control  : Git + GitHub
Hosting (demo)   : Local machine, or any free tier available at the
                   time of the event (verify limits beforehand)
Firmware         : Arduino framework / PlatformIO for ESP32
                   (roadmap)
```

Not allowed: paid APIs, paid map services, paid cloud ML services, proprietary datasets requiring payment.

## 9. Phases

#### Phase 0 - Setup

- Repository, Docker Compose, database, MQTT broker, Flutter app skeleton, seed script, environment config.
- Field robot simulator skeleton (soil unit and camera unit) using the Section 3.7 interface.
- ChromaDB container with persistent volume; ingestion script that chunks knowledge base documents, embeds them and loads them into the "agri_knowledge" collection with metadata.

#### Phase 1 - Foundation (Demo Core)

- F1 Plot mapping and management
- F2 Live soil monitoring (simulated sensors)
- F3 Soil history and trends
- F4 Weather forecast per plot

#### Phase 2 - Decision Support (Demo Core)

- F5 Smart irrigation advice
- F7 Smart alerts
- F8 Scenario control panel

#### Phase 3 - AI (Demo Core)

- F6 AI pest and disease detection

#### Phase 4 - Additions (If Time Allows)

- F9  Crop history and rotation suggestions
- F10 Crop recommendation
- F11 Market prices
- F20 Field rover missions (simulated)
- F21 Soil variability map

(F20 and F21 have high demo value: a rover moving across the plot map and a soil heat map appearing are very visual for judges.)

#### Phase 5 - Roadmap (Present on Slides; Placeholders in App)

- F12 Fertilizer and fertigation planning
- F13 Real field hardware
- F14 Community pest outbreak alerts
- F15 Market price trends and yield estimates
- F16 Regional language and voice support
- F17 Offline mode
- F18 Satellite crop health monitoring
- F19 Farm diary and expense tracking

#### Demo Readiness Check

Phases 0 to 3 complete = full, convincing hackathon demo.

## 10. Feature Specifications

Each feature has its own block: purpose, inputs, logic, output, screen location, phase and acceptance criteria.

### F1. Plot Mapping and Management

- **Purpose:** Separate a farm into plots so all data is plot-specific.
- **Inputs:** Boundary drawn on map or GPS points walked by farmer; plot name, soil type, irrigation source, current crop.
- **Logic:** Store boundary as a polygon; compute area in acres and hectares; assign a color; devices are linked to a plot at setup.
- **Output:** Plot list and map with colored polygons.
- **Screen:** S3 Plots List, S4 Plot Map / Create Plot
- **Phase:** 1
- **Acceptance:** User can create, edit and delete a plot; area shows automatically; each plot shows on the map.

### F2. Live Soil Monitoring (Simulated Sensors)

- **Purpose:** Show current soil conditions for each plot.
- **Inputs:** Sensor payloads from simulator via MQTT/HTTP.
- **Logic:** Validate values (Section 3.5); store; mark device online if a reading arrived in the last 30 minutes.
- **Output:** Current soil moisture, soil temperature, pH, EC, air temperature, humidity; device status, battery, signal; "Simulated" label.
- **Screen:** S5 Plot Detail, Tab A - Live
- **Phase:** 1
- **Acceptance:** Values update automatically; invalid values flagged; offline devices shown clearly.

### F3. Soil History and Trends

- **Purpose:** Track soil health over time instead of one-time tests.
- **Inputs:** Stored sensor readings; lab soil tests.
- **Logic:** Aggregate readings into hourly/daily averages; show lab test values as markers on the timeline.
- **Output:** Line charts per parameter for day, week, month, season.
- **Screen:** S5 Plot Detail, Tab B - History
- **Phase:** 1
- **Acceptance:** Charts switch between time ranges; lab tests visible; charts load from cache when offline.

### F4. Weather Forecast per Plot

- **Purpose:** Provide location-specific weather for planning.
- **Inputs:** Plot centroid coordinates; Open-Meteo API.
- **Logic:** Fetch current conditions and 7-day forecast; cache for 1 hour; show "last updated" time.
- **Output:** Temperature, rainfall, humidity, wind; 7-day forecast.
- **Screen:** S2 Home (weather card); S5 Plot Detail header
- **Phase:** 1
- **Acceptance:** Forecast displays per plot; cached data shown if API fails.

### F5. Smart Irrigation Advice

- **Purpose:** Tell the farmer when to irrigate and how much water.
- **Inputs:** Soil moisture; crop and growth stage; weather forecast; plot area.
- **Logic:** Calculate crop water need using reference evapotranspiration (FAO-56 method) multiplied by crop coefficient (Kc) for the growth stage; subtract forecast rainfall; compare with soil moisture thresholds.
- **Output:** "Irrigate today / Irrigate in X days / Skip" with amount in mm and litres for the plot, plus "Why?" explanation.
- **Screen:** S2 Home (Today's actions); S5 Plot Detail, Tab C - Advice
- **Phase:** 2
- **Acceptance:** Advice changes correctly when moisture drops or rain is forecast; reason is always shown.

### F6. AI Pest and Disease Detection

- **Purpose:** Identify diseases and pests early from leaf photos.
- **Inputs:** Photo from phone camera; selected plot.
- **Logic:** 1. DETECT (always offline): On-device TensorFlow Lite model (e.g., MobileNet trained on PlantVillage); return top 3 predictions with confidence; apply Guardrail G1 below 60%.
   2. BASIC INFO (always offline): Show symptoms, key treatments (organic first) and safety notes from the bundled offline disease info file (see 3.6), matched by the model's label. Every label the model can output must have an entry in this file.
   3. DETAILED INFO (only when online): Query the ChromaDB "agri_knowledge" collection (filtered by crop and disease) for richer, sourced guidance, shown in a "More details" section with sources.
   4. If offline, the scan is saved and queued; ChromaDB details and the "scan_embeddings" similar-cases lookup run automatically after sync.
- **Output:** Disease/pest name, confidence, symptoms, organic and chemical management options, safety notes (offline); "More details" with sources (online); saved as a geotagged observation.
- **Screen:** S6 Scan
- **Phase:** 3
- **Acceptance:** With internet switched off, a scan still shows the prediction, confidence, symptoms, treatments and safety notes; when online, "More details" appears with sources; low-confidence results show the uncertainty message; result saved to the plot and synced later if offline; a test checks every model label has an offline entry.

### F7. Smart Alerts

- **Purpose:** Warn farmers before problems cause damage.
- **Inputs:** Sensor readings; weather forecast; alert rules config.
- **Logic:** Rule checks, for example:
   - Soil moisture below crop threshold -> irrigation
   - Max temperature above crop limit -> heat stress
   - Heavy rain forecast -> pause irrigation/spraying
   - Humidity above 85% for 48+ hours with mild temperatures -> disease risk
   - No reading for 6 hours -> sensor offline

  Apply Guardrail G8 to avoid repeated alerts.
- **Output:** Alert with severity, reason and suggested action; push notification.
- **Screen:** S9 Alerts; S2 Home (top alerts)
- **Phase:** 2
- **Acceptance:** Alerts trigger when conditions are met; duplicate alerts suppressed; each alert shows its reason.

### F8. Scenario Control Panel (Demo Tool)

- **Purpose:** Show judges how the system reacts to real situations.
- **Inputs:** Button presses.
- **Logic:** Controls the simulated field robots (Section 3.7) instantly, for example:
   - "Start / stop robots" -> run or pause simulators
   - "Dry spell"         -> moisture drops fast
   - "High humidity"     -> humidity 90% for 3 days
   - "Heavy rain coming" -> injects rain into forecast
   - "Heat wave"         -> temperature rises
   - "Sensor fault"      -> sends invalid values
   - "Robot offline"     -> robot stops reporting
   - "Pest spotted"      -> camera unit sends a diseased leaf image for a chosen plot
   - "Start rover mission" -> rover drives and samples a chosen plot (F20)
   - "Rover stuck"       -> rover skips the current point
   - "Rover low battery" -> rover returns to dock
   - "Reset"             -> normal conditions
- **Output:** Live changes in readings, advice and alerts.
- **Screen:** S11 Demo Control Panel (side menu, admin/demo only)
- **Phase:** 2
- **Acceptance:** Each scenario visibly changes the app within seconds.

### F9. Crop History and Rotation Suggestions

- **Purpose:** Maintain soil health and break pest cycles.
- **Inputs:** Past seasons per plot; rotation rules config.
- **Logic:** Rules such as: avoid same crop family in consecutive seasons; prefer a legume after a cereal; avoid crops sharing major pests with the previous crop.
- **Output:** Season timeline per plot; suggested next crops with reasons.
- **Screen:** S5 Plot Detail, Tab D - Crops
- **Phase:** 4
- **Acceptance:** Timeline shows past seasons; suggestions follow rules and explain them.

### F10. Crop Recommendation

- **Purpose:** Suggest the best crops for each plot and season.
- **Inputs:** Soil data; season; temperature range; water availability; rotation history; market prices.
- **Logic:** Score each candidate crop on soil fit, season fit, water fit, rotation fit and price outlook; weights stored in config; module designed to be replaceable by an ML model later.
- **Output:** Top 5 crops with total score, score breakdown and reasons.
- **Screen:** S5 Plot Detail, Tab D - Crops
- **Phase:** 4
- **Acceptance:** Rankings change when soil or season input changes; breakdown visible.

### F11. Market Prices

- **Purpose:** Support planting and selling decisions.
- **Inputs:** Agmarknet API (or mock data); selected crop and market.
- **Logic:** Fetch and cache daily prices; compute recent trend.
- **Output:** Current min/max/modal prices at nearby markets; price history chart.
- **Screen:** S8 Market
- **Phase:** 4
- **Acceptance:** Prices load or fall back to cached/mock data with label.

### F12. Fertilizer and Fertigation Planning (Roadmap)

- **Purpose:** Recommend fertilizer type, amount and timing.
- **Inputs:** Lab soil test; sensor pH/EC; crop nutrient needs by growth stage.
- **Logic:** Nutrient gap = crop requirement minus soil supply; split into stage-wise doses; Guardrails G2, G3 and N10 apply.
- **Output:** Stage-wise fertilizer schedule with reasons.
- **Screen:** S5 Plot Detail, Tab C - Advice
- **Phase:** 5
- **Acceptance:** Schedule shown with warnings when data is stale.

### F13. Real Field Hardware (Roadmap)

- **Purpose:** Build the physical field robot to replace the simulators in Section 3.7.
- **Components:** Soil unit: ESP32 microcontroller; capacitive soil moisture sensor; DS18B20 soil temperature probe; analog pH and EC sensors; DHT22/BME280 air sensor. Camera unit: ESP32-CAM or similar camera module. Rover platform: 4-wheel chassis with DC motors and motor driver; GPS module (RTK GNSS for higher accuracy); IMU/compass; ultrasonic obstacle sensors; linear actuator to push the soil probe into the ground; physical emergency stop switch. Shared: GSM or LoRa module; solar panel and battery.
- **Logic:** Soil readings every 15-30 minutes; images on a schedule; local buffering when offline; deep sleep to save power; same MQTT topics, payload and image endpoint as 3.7.
- **Output:** Real readings and images with "Live device" label.
- **Screen:** S5 Plot Detail, Tab A - Live; device setup in S12
- **Phase:** 5
- **Acceptance:** Real device data appears with no app changes.

### F14. Community Pest Outbreak Alerts (Roadmap)

- **Purpose:** Early warning from detections across many farms.
- **Inputs:** Anonymized observations from F6.
- **Logic:** If several detections of the same pest/disease occur within a set radius and time window, alert nearby farmers growing susceptible crops; Guardrail G7 applies.
- **Output:** Area-level outbreak map; outbreak alerts.
- **Screen:** S7 Outbreak Map; S9 Alerts
- **Phase:** 5
- **Acceptance:** No exact locations or names shown.

### F15. Market Price Trends and Yield Estimates (Roadmap)

- **Purpose:** Help plan crops for profit.
- **Inputs:** Historical prices; past yields; sensor and weather data.
- **Logic:** Seasonal baseline plus trend for prices; yield estimate from past seasons; Guardrail G6 applies.
- **Output:** Low / likely / high ranges labeled "Estimate".
- **Screen:** S8 Market; S5 Plot Detail, Tab D - Crops
- **Phase:** 5
- **Acceptance:** Never shows a single guaranteed number.

### F16. Regional Language and Voice Support (Roadmap)

- **Purpose:** Make the app usable for farmers with limited English or literacy.
- **Inputs:** Language preference.
- **Logic:** All strings in ARB files (English, Telugu, Hindi to start); flutter_tts reads advice and alerts aloud.
- **Output:** Translated UI; speaker button on advice and alert cards.
- **Screen:** S1 Onboarding; S12 Settings; speaker icon on S2, S5, S9
- **Phase:** 5 (structure all strings for translation from Phase 0)
- **Acceptance:** Switching language changes all visible text.

### F17. Offline Mode (Roadmap)

- **Purpose:** Work in fields with weak connectivity.
- **Inputs:** Local database cache.
- **Logic:** Read from local cache first; queue new entries (plots, scans, diary) and sync when online.
- **Output:** Sync status indicator; full basic functionality offline.
- **Screen:** S12 Settings (sync status); indicator in app header
- **Phase:** 5 (basic caching from Phase 1, full sync in Phase 5)
- **Acceptance:** Core screens open and new entries save without internet.

### F18. Satellite Crop Health Monitoring (Roadmap)

- **Purpose:** See crop stress across the whole field, not just at the sensor point.
- **Inputs:** Sentinel-2 imagery for plot polygon.
- **Logic:** Compute NDVI vegetation index; compare with previous images.
- **Output:** Color-coded health map of the plot; change over time.
- **Screen:** S5 Plot Detail, Tab E - Satellite (placeholder in demo)
- **Phase:** 5
- **Acceptance:** NDVI map shown for each plot with image date.

### F19. Farm Diary and Expense Tracking (Roadmap)

- **Purpose:** Record activities and costs; calculate profit.
- **Inputs:** Expense entries (seed, fertilizer, labour, water, pesticide); sales.
- **Logic:** Total costs per plot and season; profit = sales minus costs; profit per acre; feeds F10 profitability score.
- **Output:** Diary list; season profit summary.
- **Screen:** S10 Farm Diary
- **Phase:** 5
- **Acceptance:** Entries saved offline; profit summary correct.

### F20. Field Rover Missions (Simulated Moving Robot)

- **Purpose:** Test the soil at many points across a plot instead of one fixed spot, showing how soil varies within a field.
- **Inputs:** Plot polygon; sampling pattern (grid / zigzag); point spacing; dock location; rover simulator (Section 3.7).
- **Logic:** Generate sampling points inside the polygon; plan a route through them; send start command; track live position; save one geotagged reading per point; apply Guardrail G10 (geofence, emergency stop, return on low battery or lost signal); mark skipped points with a reason; mark mission complete or aborted.
- **Output:** Mission record, sampled points with readings, route trail, mission summary (points sampled, distance, time, battery used).
- **Screen:** S13 Rover Mission; controls also in S11 Demo Control Panel
- **Phase:** 4
- **Acceptance:** Planned points all fall inside the plot; the rover icon moves along the route on the map in real time; each sampled point stores a reading with location; emergency stop halts the rover immediately; low battery triggers return to dock; everything shows the "Simulated" badge.

### F21. Soil Variability Map

- **Purpose:** Show which parts of a plot are drier, more acidic or saltier, so water and fertilizer can be applied where needed.
- **Inputs:** Geotagged readings from the latest completed rover mission (F20).
- **Logic:** Interpolate between sample points (inverse distance weighting) on a grid clipped to the plot polygon; split the plot into 2 to 3 zones (e.g., low / medium / high moisture); generate zone-wise notes for irrigation (F5) and fertilizer (F12); apply Guardrail G11.
- **Output:** Color heat map per parameter (moisture, pH, EC, temperature) with sample point markers, zone outlines and zone-wise advice; comparison with previous missions.
- **Screen:** S5 Plot Detail, Tab F - Soil Map
- **Phase:** 4
- **Acceptance:** Map appears after a mission completes; colors match the sampled values; map stays inside the plot boundary; parameter selector works; "Estimated between sample points" label shown.

## 11. Feature-to-screen-to-phase Map

| ID | Feature | Screen(s) | Phase |
| --- | --- | --- | --- |
| F1 | Plot mapping and management | S3, S4 | 1 |
| F2 | Live soil monitoring | S5-A | 1 |
| F3 | Soil history and trends | S5-B | 1 |
| F4 | Weather forecast per plot | S2, S5 header | 1 |
| F5 | Smart irrigation advice | S2, S5-C | 2 |
| F6 | AI pest and disease detection | S6 | 3 |
| F7 | Smart alerts | S9, S2 | 2 |
| F8 | Scenario control panel | S11 | 2 |
| F9 | Crop history and rotation | S5-D | 4 |
| F10 | Crop recommendation | S5-D | 4 |
| F11 | Market prices | S8 | 4 |
| F12 | Fertilizer and fertigation | S5-C | 5 |
| F13 | Real field hardware | S5-A, S12 | 5 |
| F14 | Community outbreak alerts | S7, S9 | 5 |
| F15 | Price trends and yield estimates | S8, S5-D | 5 |
| F16 | Regional language and voice | S1, S12, S2, S5, S9 | 5 |
| F17 | Offline mode | S12, header | 5 |
| F18 | Satellite crop health | S5-E | 5 |
| F19 | Farm diary and expenses | S10 | 5 |
| F20 | Field rover missions (simulated) | S13, S11 | 4 |
| F21 | Soil variability map | S5-F | 4 |

---

# Part B: Data dictionary

## B1. Conventions

- **Where data lives (spec 3.6):** structured and time-series records in PostgreSQL + PostGIS; agronomy knowledge text in ChromaDB only; the phone keeps an offline cache in SQLite (Drift).
- **IDs:** people, farms, plots, devices and missions use readable string IDs (`USR-001`, `FARM-001`, `PLOT-001`, `DEV-S001`, `MIS-001`). All other records use auto-increment integers.
- **Time:** every timestamp is stored in UTC (`timestamptz`). The app shows local time (IST for the demo farm).
- **Geometry:** WGS84 (SRID 4326). GeoJSON order is `[longitude, latitude]`.
- **Plot link (M1):** every reading, observation, alert, recommendation, season, lab test and expense has a `plot_id`.
- **Append-only readings (M2):** sensor readings are never updated or overwritten.
- **Simulated data (M12, N1):** each device has `mode` = `simulated` or `real`; readings copy it, and the app shows a "Simulated" badge.
- Source of truth for the schema: `backend/app/models.py`.

## B2. Database tables

#### User (`users`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | text(32) | PK | e.g. USR-001 |
| `name` | text(120) |  |  |
| `phone` | text(20) |  |  |
| `preferred_language` | text(8) |  | en / te / hi |
| `role` | text(16) |  | farmer / agronomist / admin |

#### Farm (`farms`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | text(32) | PK | e.g. FARM-001 |
| `user_id` | text(32) | FK → users |  |
| `name` | text(120) |  |  |
| `village` | text(120) |  |  |
| `district` | text(120) |  |  |

#### Plot (`plots`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | text(32) | PK | e.g. PLOT-001 |
| `farm_id` | text(32) | FK → farms |  |
| `name` | text(120) |  |  |
| `boundary` | Polygon |  | Polygon, WGS84 (SRID 4326), [lon, lat] |
| `area_hectares` | float |  | Auto-computed by PostGIS from the boundary |
| `area_acres` | float |  | Auto-computed by PostGIS from the boundary |
| `soil_type` | text(40) |  |  |
| `irrigation_source` | text(40) |  |  |
| `current_crop` | text(60) |  |  |
| `color` | text(9) |  | Hex color on the map |

#### Device (`devices`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | text(32) | PK | e.g. DEV-S001 soil, DEV-C001 camera, DEV-R001 rover |
| `plot_id` | text(32) | FK → plots |  |
| `mode` | text(10) |  | simulated / real (M12, N1) |
| `unit_type` | text(16) |  | soil_sensor / pest_camera / rover |
| `status` | text(16) |  | online / offline / check_sensor / unknown; offline if no reading in 30 min |
| `battery` | integer |  | % |
| `signal` | integer |  | dBm |
| `last_seen` | timestamp (UTC) |  |  |
| `token_hash` | text(64) |  | SHA-256 of the device token (token itself never stored) |

#### SensorReading (`sensor_readings`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | integer | PK |  |
| `device_id` | text(32) | FK → devices |  |
| `plot_id` | text(32) | FK → plots |  |
| `timestamp` | timestamp (UTC) |  | Measurement time from the device (UTC) |
| `received_at` | timestamp (UTC) |  | When the server stored it |
| `mode` | text(10) |  | Copied from the device: simulated / real |
| `soil_moisture` | float |  | % (valid 0 to 100) |
| `soil_temp` | float |  | °C (valid -5 to 60) |
| `ph` | float |  | pH (valid 3 to 10) |
| `ec` | float |  | dS/m (valid 0 to 10) |
| `air_temp` | float |  | °C |
| `humidity` | float |  | % (valid 0 to 100) |
| `n` | float |  | Optional, low-cost NPK sensor (N10 warning applies) |
| `p` | float |  | Optional |
| `k` | float |  | Optional |
| `quality_flag` | text(10) |  | ok / invalid (G4: invalid readings never used for advice) |
| `invalid_fields` | json |  | List of fields outside valid ranges |
| `lat` | float |  | Rover only |
| `lon` | float |  | Rover only |
| `depth_cm` | float |  | Rover only, probe depth |
| `mission_id` | text(32) | FK → rover_missions | Rover only |
| `point_id` | integer |  | Rover only, sample point number |

#### RoverMission (`rover_missions`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | text(32) | PK | e.g. MIS-001 |
| `plot_id` | text(32) | FK → plots |  |
| `device_id` | text(32) | FK → devices |  |
| `status` | text(12) |  | planned / running / paused / returning / completed / aborted |
| `sampling_pattern` | text(10) |  | grid / zigzag |
| `point_spacing_m` | float |  | m (10 to 20 typical) |
| `planned_route` | Linestring |  | LineString, SRID 4326 |
| `start_time` | timestamp (UTC) |  |  |
| `end_time` | timestamp (UTC) |  |  |
| `distance_m` | float |  | m |
| `battery_start` | integer |  | % |
| `battery_end` | integer |  | % |

#### SamplePoint (`sample_points`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | integer | PK |  |
| `mission_id` | text(32) | FK → rover_missions |  |
| `point_number` | integer |  |  |
| `lat` | float |  |  |
| `lon` | float |  |  |
| `status` | text(10) |  | pending / sampled / skipped |
| `skip_reason` | text(120) |  |  |

#### RoverPosition (`rover_positions`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | integer | PK |  |
| `device_id` | text(32) | FK → devices |  |
| `mission_id` | text(32) | FK → rover_missions |  |
| `timestamp` | timestamp (UTC) |  |  |
| `lat` | float |  |  |
| `lon` | float |  |  |
| `heading` | float |  | degrees |
| `speed` | float |  | m/s |
| `battery` | integer |  | % |

#### LabSoilTest (`lab_soil_tests`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | integer | PK |  |
| `plot_id` | text(32) | FK → plots |  |
| `date` | date |  |  |
| `n` | float |  | kg/ha |
| `p` | float |  | kg/ha |
| `k` | float |  | kg/ha |
| `organic_carbon` | float |  | % |
| `ph` | float |  |  |
| `ec` | float |  | dS/m |
| `micronutrients` | json |  | JSON, e.g. {zn, fe} ppm |
| `source` | text(20) |  | manual / soil_health_card |

#### Season (`seasons`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | integer | PK |  |
| `plot_id` | text(32) | FK → plots |  |
| `crop` | text(60) |  |  |
| `variety` | text(60) |  |  |
| `sowing_date` | date |  |  |
| `harvest_date` | date |  |  |
| `yield_kg` | float |  | kg for the plot |
| `total_cost` | float |  | ₹ |
| `sale_price` | float |  | ₹ per kg |

#### Observation (`observations`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | integer | PK |  |
| `plot_id` | text(32) | FK → plots |  |
| `device_id` | text(32) | FK → devices |  |
| `source` | text(30) |  | phone / robot_camera_simulated / robot_camera |
| `image_path` | text(255) |  | Relative path under the uploads folder |
| `predicted_label` | text(120) |  | Filled by the F6 model |
| `confidence` | float |  | 0 to 1 (G1: below 0.6 shows the uncertainty message) |
| `top_predictions` | json |  | Top 3 [{label, confidence}] |
| `lat` | float |  |  |
| `lon` | float |  |  |
| `timestamp` | timestamp (UTC) |  |  |
| `verified` | boolean |  | Confirmed by a person |

#### Alert (`alerts`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | integer | PK |  |
| `plot_id` | text(32) | FK → plots |  |
| `type` | text(40) |  |  |
| `severity` | text(10) |  | info / warning / critical |
| `message` | text |  |  |
| `reason` | text |  | Plain-language reason (M3) |
| `created_at` | timestamp (UTC) |  |  |
| `acknowledged` | boolean |  |  |
| `simulated` | boolean |  | True if caused by simulated data |

#### Recommendation (`recommendations`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | integer | PK |  |
| `plot_id` | text(32) | FK → plots |  |
| `type` | text(30) |  | irrigation / fertilizer / crop / rotation |
| `output` | json |  | JSON result, e.g. {action, mm, litres} |
| `inputs_used` | json |  | JSON of inputs shown in the Why? section (G9) |
| `explanation` | text |  | Plain-language explanation (M3) |
| `created_at` | timestamp (UTC) |  |  |

#### WeatherCache (`weather_cache`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | integer | PK |  |
| `location_key` | text(40) |  | Rounded 'lat,lon' |
| `current` | json |  |  |
| `forecast` | json |  |  |
| `fetched_at` | timestamp (UTC) |  | Shown as 'last updated' (M10) |

#### MarketPrice (`market_prices`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | integer | PK |  |
| `commodity` | text(60) |  |  |
| `market` | text(120) |  |  |
| `date` | date |  |  |
| `min_price` | float |  | ₹ per quintal |
| `max_price` | float |  | ₹ per quintal |
| `modal_price` | float |  | ₹ per quintal |
| `source` | text(20) |  | agmarknet / mock |

#### ExpenseEntry (`expense_entries`)

| Column | Type | Key | Units / allowed values / notes |
| --- | --- | --- | --- |
| `id` | integer | PK |  |
| `plot_id` | text(32) | FK → plots |  |
| `season_id` | integer | FK → seasons |  |
| `category` | text(30) |  | seed / fertilizer / labour / water / pesticide / other |
| `amount` | float |  | ₹ |
| `date` | date |  |  |
| `note` | text |  |  |

## B3. Robot interface (same for simulated and real units)

| Channel | Address | Payload |
| --- | --- | --- |
| Soil readings | MQTT `agrisense/{plot_id}/{device_id}/soil` | Sensor payload (below) |
| Soil readings, fallback | HTTP `POST /api/readings` with header `X-Device-Token` | Sensor payload |
| Pest camera images | HTTP `POST /api/devices/{device_id}/images` with `X-Device-Token` | multipart: `plot_id`, `timestamp`, `image` (JPEG/PNG, max 5 MB) |
| Rover position | MQTT `agrisense/{plot_id}/{device_id}/position` | lat, lon, heading, speed, battery (F20) |
| Rover mission status | MQTT `agrisense/{plot_id}/{device_id}/mission` | mission id, status, current point (F20) |
| Rover commands | MQTT `agrisense/{device_id}/command` | start mission, pause, resume, return to dock, emergency stop (F20) |

**Sensor payload fields**

| Field | Type | Unit | Required | Notes |
| --- | --- | --- | --- | --- |
| `device_id` | string | | yes | Must be a registered device |
| `plot_id` | string | | yes | Must match the device's assigned plot (N5), and the MQTT topic |
| `timestamp` | ISO 8601 string | UTC | yes | e.g. `2026-12-11T09:30:00Z` |
| `soil_moisture` | number | % | no | |
| `soil_temp` | number | °C | no | |
| `ph` | number | pH | no | |
| `ec` | number | dS/m | no | |
| `air_temp` | number | °C | no | |
| `humidity` | number | % | no | |
| `n`, `p`, `k` | number | | no | Optional low-cost NPK sensor |
| `battery` | integer | % | no | Updates the device record |
| `signal` | integer | dBm | no | Updates the device record |
| `lat`, `lon` | number | degrees | rover only | |
| `depth_cm` | number | cm | rover only | Probe depth |
| `mission_id` | string | | rover only | |
| `point_id` | integer | | rover only | Sample point number |

## B4. Validation and status rules

Kept in editable config files (M13), not in code:

| Rule | Value | File |
| --- | --- | --- |
| Soil moisture valid range | 0 to 100 % | `backend/config/valid_ranges.yaml` |
| Soil temperature valid range | -5 to 60 °C | same |
| pH valid range | 3 to 10 | same |
| EC valid range | 0 to 10 dS/m | same |
| Humidity valid range | 0 to 100 % | same |
| Device "online" window | reading in the last 30 minutes | `backend/config/device_status.yaml` |
| Sensor offline alert | no reading for 6 hours | same |

A reading with any value out of range is stored with `quality_flag = invalid`
and the bad fields in `invalid_fields`, is never used for advice, and the
device shows "check sensor" (G4).

## B5. Knowledge base (ChromaDB)

Collection `agri_knowledge`, one record per text chunk. Embeddings come
from a free local sentence-transformers model (`all-MiniLM-L6-v2`; a
multilingual model for Telugu/Hindi).

| Metadata field | Meaning |
| --- | --- |
| `title` | Document title, or the question for Q&A pairs |
| `crop` | Crop name in lower case, or `general` |
| `disease` | Disease or pest, or `none` |
| `topic` | symptoms / treatment / prevention / nutrition / rotation / irrigation / general_qa / pesticide_registry |
| `language` | en / te / hi |
| `source`, `source_url` | Where the text came from; always shown with the text (N11) |
| `license` | License of the source |
| `may_contain_dose` | true if the text looks like it gives a pesticide dose (N3 warning) |
| `official` | true for government documents such as the CIB&RC list |
| `page` | PDF page number, for PDFs |
| `date_added` | Date the chunk was loaded |

Inputs: curated notes in `knowledge/docs/`, Q&A datasets and PDFs listed in
`knowledge/sources.yaml`. Sensor readings, prices and other records are
never stored in ChromaDB (N11).

## B6. External datasets

Downloaded into the git-ignored `data/` folder by
`datasets/download_datasets.py`; the list is `datasets/manifest.csv`.
NC = non-commercial only (fine for the hackathon, opt-in in our scripts).
ND = no derivatives (read locally only). "Not stated" = not used until the
owner confirms.

| Dataset | Topic | Feature(s) | Phase | Size | License | Gated | How AgriSense uses it |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [Solshine/CollegeOfAgricultureAndForestry_Agricultural_Crop_Dataset](https://huggingface.co/datasets/Solshine/CollegeOfAgricultureAndForestry_Agricultural_Crop_Dataset) | Crop recommendation (N P K pH rainfall) | F10 | 4 | 1K-10K rows | CC (version not stated) | no | F10 crop recommendation: training/validation for the crop scoring model |
| [AbhinavManoj/Learning](https://huggingface.co/datasets/AbhinavManoj/Learning) | Crop recommendation (N P K pH rainfall) | F10 | 4 | 276 kB | MIT | no | F10 crop recommendation: second source to cross-check scores |
| [Prazzwal07/soil_data](https://huggingface.co/datasets/Prazzwal07/soil_data) | Soil samples Nepal-India (pH OM N P2O5 B) | F2 F3 F21 | - | 68.8 kB | Not stated | no | Reference only until the owner confirms reuse (license not stated) |
| [it4lia/soil_moisture_dataset](https://huggingface.co/datasets/it4lia/soil_moisture_dataset) | Soil moisture + irrigation + weather (Italy 2023-2025) | F2 F5 | 1 | 31 MB | CC BY-NC-ND 4.0 | no | Calibrate the soil simulator (read locally at runtime; ND license, so no modified copies are stored or shared) |
| [v8shanth/india-crop-yield-prediction](https://huggingface.co/datasets/v8shanth/india-crop-yield-prediction) | India crop yield by state/season | F9 F15 | 4-5 | 925 kB | Apache 2.0 | no | F9 rotation context and F15 yield estimate ranges |
| [KisanVaani/agriculture-qa-english-only](https://huggingface.co/datasets/KisanVaani/agriculture-qa-english-only) | Agriculture Q&A (English) | Knowledge base | 0 | 1.97 MB | Apache 2.0 | no | Knowledge base: loaded into ChromaDB by knowledge/ingest.py |
| [ixrbhii/crop-disease-qa](https://huggingface.co/datasets/ixrbhii/crop-disease-qa) | Disease/pest Q&A with chemical and organic treatments | F6 knowledge base | 0 | 1K-10K rows | CC BY 4.0 | no | Knowledge base for F6 'More details': loaded into ChromaDB; dose text flagged (N3) |
| [vinod-anbalagan/indian-agri-advice-multilingual](https://huggingface.co/datasets/vinod-anbalagan/indian-agri-advice-multilingual) | Indian agri advice in 11 languages | F16 | 5 | 34.2 MB | CC BY 4.0 | no | F16 Telugu/Hindi advice text |
| [Jainamshahhh/agriground](https://huggingface.co/datasets/Jainamshahhh/agriground) | Agronomy Q&A (pests inputs weather soil harvest) | Knowledge base | 0 | 126 MB | CC BY-NC-SA 4.0 | no | Knowledge base, only with --include-nc (non-commercial) |
| [vancouverevs/adaption-afriadapt-agri-qa](https://huggingface.co/datasets/vancouverevs/adaption-afriadapt-agri-qa) | Smallholder advice (East/Southern Africa) | Knowledge base | - | 234 MB | Not stated | no | Not used: not India-specific and license not stated |
| [AI71ai/agrillm-train-146k](https://huggingface.co/datasets/AI71ai/agrillm-train-146k) | 146k agriculture Q&A | Knowledge base | later | 251 MB | Apache 2.0 | no | Optional extra knowledge base text |
| [geraldmc/plantdoc-full](https://huggingface.co/datasets/geraldmc/plantdoc-full) | PlantDoc real field disease photos | F6 | 0/3 | small (~2.6k images) | CC BY 4.0 | no | Camera simulator images (real field photos) and F6 evaluation |
| [Viharikvs/TFSMAG](https://huggingface.co/datasets/Viharikvs/TFSMAG) | Ag time series: prices fertilizer weather soil moisture production insurance | F4 F11 F12 F15 | 4-5 | 156 MB | Mixed per source | yes | F11/F12/F15 time series (gated) |
| [judicialmind/CropBench](https://huggingface.co/datasets/judicialmind/CropBench) | India district crop yield 1997-2019 | F9 F15 | 5 | 80.7 MB | CC BY-NC-SA 4.0 | yes | F15 district yield ranges (gated, NC) |
| [judicialmind/MandiBench](https://huggingface.co/datasets/judicialmind/MandiBench) | India daily mandi prices 2001-2026 (27.4M rows) | F11 F15 | 4-5 | 1.29 GB | CC BY-NC-SA 4.0 | yes | F11 price history and F15 price ranges (gated, NC) |
| [judicialmind/KCC-Pairs](https://huggingface.co/datasets/judicialmind/KCC-Pairs) | Kisan Call Centre Q&A (4.99M pairs) | Knowledge base | later | 3.67 GB | CC BY-NC-SA 4.0 | yes | Optional knowledge base, only with --include-nc; doses may be outdated |
| [mohanty/PlantVillage](https://huggingface.co/datasets/mohanty/PlantVillage) | Leaf disease images 14 crops 26 diseases | F6 | 0/3 | 2.2 GB | CC BY-SA 3.0 | no | Camera simulator images and F6 model training |
| [Project-AgML/CT_PestNet_crop_pest_classification](https://huggingface.co/datasets/Project-AgML/CT_PestNet_crop_pest_classification) | Insect pest images 102 classes (IP102) | F6 F14 | 3/5 | 3.19 GB | CC BY 4.0 | no | F6 insect pest classes and F14 |
| [Project-AgML/crop_pest_disease_classification](https://huggingface.co/datasets/Project-AgML/crop_pest_disease_classification) | Pest/disease images 18 classes | F6 | 3 | 8.43 GB | CC BY 4.0 | no | F6 extra disease/pest classes |
| [Shiva1567867/AGMARK_Commodity_Pricing_Variety_Wise_Daily_Market_Prices_Data_Commodity_2022_2025](https://huggingface.co/datasets/Shiva1567867/AGMARK_Commodity_Pricing_Variety_Wise_Daily_Market_Prices_Data_Commodity_2022_2025) | Agmarknet daily prices 2001-2026 | F11 F15 | 4 | 7.18 GB | MIT | no | F11 offline fallback for mandi prices |
| [Voxel51/CropAndWeed](https://huggingface.co/datasets/Voxel51/CropAndWeed) | Crop and weed detection images | F6 | - | 11.6 GB | Custom non-commercial | no | Not planned (weed detection is out of scope) |

Official reference PDFs (downloaded into `data/reference_docs/`):

- CIB&RC, Major uses of pesticides (insecticides and bio-insecticides) as on 31.03.2024: https://ppqs.gov.in/sites/default/files/major_uses_of_pesticides_insecticides_bio_insecticides_as_on_31.03.2024.pdf
- ICAR, Biopesticide technologies: https://icar.org.in/sites/default/files/2022-06/ICAR-Technologies-Biopesticides.pdf

## B7. Live APIs (called by the backend)

| Need | Source | Key | Feature |
| --- | --- | --- | --- |
| Weather forecast, evapotranspiration | Open-Meteo, https://open-meteo.com/en/docs | none | F4, F5 |
| Daily mandi prices | data.gov.in Agmarknet, https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi | free key in `.env` | F11 |
| Soil properties by GPS | SoilGrids, https://rest.isric.org/ | none | Plot defaults |
| Sowing and harvest windows | FAO Crop Calendar, https://cropcalendar.apps.fao.org/ | none | F10 |
| Map tiles | OpenStreetMap | none | F1, F20, F21 |

---

# Part C: Build status

| Phase | Scope | Status |
| --- | --- | --- |
| 0 | Setup: repo, Docker Compose, PostGIS, MQTT, ChromaDB, API and app skeletons, seed, robot simulator (soil + camera), knowledge base ingestion, dataset wiring | Done, in PR 1 |
| 1 | F1 plots, F2 live soil, F3 history, F4 weather | Not started |
| 2 | F5 irrigation, F7 alerts, F8 Demo Control Panel | Not started |
| 3 | F6 pest and disease detection | Not started |
| 4 | F9, F10, F11, F20 rover, F21 soil map | Not started |
| 5 | F12 to F19 (roadmap placeholders) | Not started |

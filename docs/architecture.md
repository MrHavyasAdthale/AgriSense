# AgriSense architecture

How AgriSense is built, derived from
[AgriSenseproblemStatement.md](AgriSenseproblemStatement.md). The system has
two halves:

- **Offline ingestion** prepares data before a farmer asks anything:
  knowledge documents are cleaned, chunked, embedded and indexed; robot
  readings are validated and stored; weather and prices are fetched and
  cached; the disease model is trained and bundled into the app.
- **Online retrieval** answers a farmer's request in real time: it reads the
  plot's latest data, retrieves the relevant knowledge, applies the rules and
  guardrails, and returns explainable advice with its sources.

Everything uses free tools only (spec section 8, N6).

---

## 1. System context

```mermaid
flowchart LR
    farmer["Farmer<br/>(Android app)"]
    agronomist["Agronomist /<br/>extension officer"]
    admin["Admin / demo<br/>operator"]

    subgraph field["Field (simulated for the hackathon)"]
        soil["Soil sensor unit<br/>(simulator)"]
        cam["Pest camera unit<br/>(simulator)"]
        rover["Field rover<br/>(simulator)"]
    end

    subgraph platform["AgriSense platform"]
        api["FastAPI backend"]
        pg[("PostgreSQL + PostGIS<br/>records and time series")]
        chroma[("ChromaDB<br/>agri_knowledge")]
        mqtt["Mosquitto<br/>MQTT broker"]
    end

    ext["External sources<br/>Open-Meteo, Agmarknet,<br/>Hugging Face datasets,<br/>govt. PDFs"]

    soil -->|"MQTT soil readings"| mqtt
    rover -->|"MQTT position, readings"| mqtt
    cam -->|"HTTP image upload"| api
    mqtt -->|"subscribe"| api
    api --> pg
    api --> chroma
    ext -->|"scheduled fetch /<br/>ingestion scripts"| api
    farmer -->|"HTTPS"| api
    agronomist -->|"HTTPS"| api
    admin -->|"Demo Control Panel"| api
```

## 2. Components

| Component | Technology (free) | Role |
| --- | --- | --- |
| Mobile app | Flutter, Riverpod, Drift, flutter_map, fl_chart | Farmer UI, offline cache, on-device disease model |
| Backend API | Python FastAPI | REST API, MQTT listener, rules engine, retrieval |
| Relational store | PostgreSQL + PostGIS | Users, plots (polygons), devices, readings, alerts, advice, caches |
| Vector store | ChromaDB (self-hosted, persistent) | Agronomy knowledge chunks with source metadata |
| Embeddings | sentence-transformers (`all-MiniLM-L6-v2`, multilingual MiniLM for Telugu/Hindi) | Turn text into vectors, locally |
| Answer generation | Groq API, free tier (open-weight Llama models) | Writes the plain-language answer from retrieved, sourced chunks |
| Device messaging | Eclipse Mosquitto + HTTP fallback | Robot to backend transport |
| Robot simulator | Python (paho-mqtt, requests) | Soil unit, camera unit, rover |
| Disease model | TensorFlow / Keras → TensorFlow Lite | Leaf disease detection on the phone |
| Scheduler | APScheduler | Weather and price refresh, alert checks |

---

## 3. Offline ingestion

Offline ingestion covers every pipeline that runs **ahead of** or **apart
from** a farmer's request. Nothing here waits on a user.

### 3.1 Overview

```mermaid
flowchart TB
    subgraph K["A. Knowledge ingestion (batch, on demand)"]
        k1["Curated notes<br/>knowledge/docs/*.md"]
        k2["Hugging Face Q&A<br/>KisanVaani, crop-disease-qa"]
        k3["Official PDFs<br/>CIB&RC pesticide list"]
        kload["Load and clean"]
        kchunk["Chunk by topic<br/>~800 characters"]
        kembed["Embed<br/>sentence-transformers"]
        kstore[("ChromaDB<br/>agri_knowledge")]
        kjson["Offline disease info JSON<br/>(bundled in the app)"]
        k1 --> kload
        k2 --> kload
        k3 --> kload
        kload --> kchunk --> kembed --> kstore
        kchunk --> kjson
    end

    subgraph S["B. Sensor ingestion (continuous)"]
        s1["Soil unit / rover<br/>payload (spec 3.3)"]
        s2["MQTT topic or<br/>HTTP fallback"]
        s3["Authenticate device<br/>check plot assignment"]
        s4["Validate ranges<br/>(valid_ranges.yaml)"]
        s5[("sensor_readings<br/>append-only")]
        s1 --> s2 --> s3 --> s4 --> s5
    end

    subgraph E["C. External data (scheduled)"]
        e1["Open-Meteo<br/>every hour per plot"]
        e2["Agmarknet<br/>daily"]
        e3[("weather_cache<br/>market_prices")]
        e1 --> e3
        e2 --> e3
    end

    subgraph M["D. Disease model (offline training)"]
        m1["PlantVillage +<br/>PlantDoc images"]
        m2["Train MobileNet<br/>(Colab / Kaggle free)"]
        m3["Export TFLite<br/>+ label list"]
        m4["Bundle in<br/>Flutter app"]
        m1 --> m2 --> m3 --> m4
    end
```

### 3.2 Knowledge ingestion (RAG index build)

```mermaid
flowchart LR
    src["Sources listed in<br/>knowledge/sources.yaml"]
    dl["datasets/download_datasets.py<br/>into git-ignored data/"]
    lic{"License allowed?<br/>NC needs --include-nc<br/>ND / not stated: skip"}
    clean["Clean<br/>drop empty rows, trim,<br/>normalize whitespace"]
    meta["Attach metadata<br/>crop, disease, topic,<br/>language, source, URL, license"]
    dose["Tag may_contain_dose<br/>(spec N3)"]
    chunk["Chunk<br/>docs: by ## topic, ~800 chars<br/>Q&A: one pair per chunk<br/>PDF: per page, ~800 chars"]
    ids["Stable chunk IDs<br/>(SHA-1 of source + position)"]
    emb["Embed in batches of 500<br/>all-MiniLM-L6-v2 (384-d)"]
    upsert[("Upsert into ChromaDB<br/>agri_knowledge")]
    export["Export offline disease info<br/>one entry per model label"]

    src --> dl --> lic
    lic -->|"yes"| clean --> meta --> dose --> chunk --> ids --> emb --> upsert
    lic -->|"no"| skipped["Skipped and logged"]
    chunk --> export
```

Rules that apply here:

- Only knowledge text goes into ChromaDB. Readings, prices and other records
  never do (N11).
- Every chunk keeps `source`, `source_url` and `license`, so the app can
  always name the source (N11).
- Re-running is safe: stable IDs mean chunks are updated, not duplicated.
- The bundled offline disease info file is generated from the same chunks,
  so offline and online answers stay consistent (spec 3.6).

### 3.3 Sensor ingestion

```mermaid
flowchart TB
    robot["Robot unit<br/>(simulated or real)"]
    topic["MQTT agrisense/{plot}/{device}/soil<br/>or POST /api/readings"]
    auth{"Known device?<br/>token valid?"}
    plot{"Payload plot ==<br/>device's plot?"}
    range{"All values in<br/>valid ranges?"}
    ok["quality_flag = ok<br/>device status = online"]
    bad["quality_flag = invalid<br/>device status = check_sensor"]
    store[("sensor_readings<br/>append-only, mode = simulated/real")]
    reject["Rejected and logged"]

    robot --> topic --> auth
    auth -->|"no"| reject
    auth -->|"yes"| plot
    plot -->|"no"| reject
    plot -->|"yes"| range
    range -->|"yes"| ok --> store
    range -->|"no"| bad --> store
```

The same pipeline serves the simulator and future real hardware (M4): only
the device registration changes.

### 3.4 Rover missions and soil map (F20, F21)

```mermaid
flowchart LR
    plan["Plan mission<br/>grid or zigzag points<br/>inside plot polygon (Shapely)"]
    drive["Rover simulator drives<br/>publishes position every 1-2 s"]
    geo{"Inside plot<br/>polygon?"}
    sample["Sample point<br/>publish reading with GPS"]
    pause["Pause mission<br/>(guardrail G10)"]
    done["Mission completed<br/>or returned to dock"]
    idw["Inverse distance weighting<br/>on a grid clipped to the plot"]
    zones["2-3 zones per parameter<br/>+ zone advice"]
    map[("Soil map<br/>'Estimated between sample points'")]

    plan --> drive --> geo
    geo -->|"yes"| sample --> drive
    geo -->|"no"| pause
    drive --> done --> idw --> zones --> map
```

---

## 4. Online retrieval

Online retrieval runs **when a farmer opens a screen or asks a question**.
It reads what offline ingestion prepared and never blocks on slow external
calls: weather and prices come from the cache (M10).

### 4.1 Overview

```mermaid
flowchart TB
    app["Flutter app"]
    cache[("Drift offline cache<br/>on the phone")]
    api["FastAPI"]

    subgraph data["Plot context retrieval"]
        d1["Latest valid reading<br/>(quality_flag = ok)"]
        d2["Reading history<br/>hourly / daily averages"]
        d3["Weather from cache<br/>with 'last updated'"]
        d4["Crop, growth stage,<br/>seasons, lab tests"]
    end

    subgraph rules["Rules engine (config files, M13)"]
        r1["Irrigation: FAO-56 ET0 x Kc<br/>minus forecast rain"]
        r2["Alert rules<br/>with 12 h de-duplication"]
        r3["Crop and rotation scoring"]
    end

    subgraph rag["Knowledge retrieval (RAG)"]
        q1["Embed question"]
        q2["ChromaDB search<br/>filtered by crop, disease, topic"]
        q3["Groq LLM writes answer<br/>only from retrieved chunks"]
    end

    guard["Guardrails G1-G11<br/>disclaimer, stale data,<br/>confidence, sources"]
    resp["Response<br/>advice + 'Why?' + sources<br/>+ Simulated badge"]

    app -->|"online"| api
    app -->|"offline"| cache
    api --> data --> rules --> guard
    api --> rag --> guard
    guard --> resp --> app
    resp -->|"saved for offline"| cache
```

### 4.2 Knowledge question (RAG) flow

```mermaid
flowchart TB
    ask["Farmer asks<br/>'Brown rings on my tomato leaves?'"]
    ctx["Add plot context<br/>crop = tomato, latest reading,<br/>weather, language"]
    embed["Embed question<br/>same model as ingestion"]
    search["ChromaDB top-k search<br/>where crop in (tomato, general)"]
    score{"Relevant chunks<br/>found?"}
    prompt["Build prompt<br/>question + context + chunks<br/>+ rules: cite sources,<br/>no doses beyond label"]
    groq["Groq LLM<br/>(free tier)"]
    check["Post-checks<br/>sources cited? doses?<br/>organic options first?"]
    answer["Answer + sources<br/>+ 'Advisory' disclaimer"]
    fallback["'I could not find this in<br/>the knowledge base. Please<br/>consult an agriculture officer.'"]
    nollm["Groq unavailable:<br/>show top chunks with sources"]

    ask --> ctx --> embed --> search --> score
    score -->|"yes"| prompt --> groq --> check --> answer
    score -->|"no"| fallback
    groq -->|"error or rate limit"| nollm
```

### 4.3 Leaf scan flow (F6)

```mermaid
flowchart TB
    photo["Farmer takes a photo<br/>or robot camera uploads one"]
    tflite["On-device TFLite model<br/>top 3 predictions"]
    conf{"Confidence<br/>at least 60%?"}
    unsure["'Uncertain result. Please<br/>consult an agriculture expert.'<br/>+ top 3 (guardrail G1)"]
    basic["Offline disease info<br/>symptoms, organic first,<br/>safety notes"]
    online{"Online?"}
    more["'More details' from ChromaDB<br/>with sources"]
    queue["Save scan, queue upload<br/>details fetched after sync"]
    obs[("Observation saved<br/>to the plot")]
    alert["Pest alert if above<br/>threshold (F7)"]

    photo --> tflite --> conf
    conf -->|"no"| unsure --> obs
    conf -->|"yes"| basic --> online
    online -->|"yes"| more --> obs
    online -->|"no"| queue --> obs
    obs --> alert
```

### 4.4 Daily advice flow (F5 irrigation, F7 alerts)

```mermaid
flowchart LR
    open["Farmer opens Home"]
    latest["Latest valid reading<br/>per plot"]
    stale{"Reading older<br/>than 6 h?"}
    warn["Add stale-data<br/>warning (G3)"]
    et["Crop water need<br/>ET0 x Kc (FAO-56)"]
    rain["Minus forecast rain<br/>(weather cache)"]
    decide["Irrigate today /<br/>in X days / skip<br/>mm and litres"]
    why["'Why?' inputs list (G9)<br/>+ Advisory label (G2)"]
    card["Today's action card"]

    open --> latest --> stale
    stale -->|"yes"| warn --> et
    stale -->|"no"| et
    et --> rain --> decide --> why --> card
```

---

## 5. Guardrails in the pipeline

| Guardrail | Where it is enforced |
| --- | --- |
| G1 low-confidence AI | Scan flow: below 60% shows the uncertainty message and top 3 |
| G2 advisory disclaimer | Every advice and RAG answer response |
| G3 stale data | Rules engine: reading older than 6 h, lab test older than 1 year |
| G4 sensor faults | Sensor ingestion: invalid readings flagged, never used for advice |
| G5 chemical safety | RAG prompt and post-check: organic first, safety notes, no doses beyond label (N3) |
| G6 forecast uncertainty | Price and yield responses: low / likely / high, labeled "Estimate" |
| G7 privacy | Outbreak map: area-level aggregation only |
| G8 alert fatigue | Alert rules: one alert per type per plot per 12 h unless severity rises |
| G9 explainability | Every recommendation carries `inputs_used` for the "Why?" section |
| G10 rover safety | Rover simulator and mission service: geofence, emergency stop, return on low battery |
| G11 soil map accuracy | Soil map response: sample markers and "Estimated between sample points" |

## 6. Deployment

```mermaid
flowchart LR
    subgraph local["Local demo (Docker Compose)"]
        lapi["api"]
        ldb[("db: PostGIS")]
        lmq["mqtt"]
        lch[("chroma")]
        lsim["simulator + camera<br/>(profile: sim)"]
        lkb["kb-ingest<br/>(profile: tools)"]
    end

    subgraph cloud["Hosted demo (Render free tier)"]
        rapi["Web service<br/>FastAPI"]
        rdb[("Render Postgres<br/>free")]
    end

    groq["Groq API<br/>(free tier)"]
    phone["Android phone<br/>or Flutter web"]

    phone --> lapi
    phone --> rapi
    lapi --> ldb
    lapi --> lmq
    lapi --> lch
    lsim --> lmq
    lkb --> lch
    rapi --> rdb
    lapi --> groq
    rapi --> groq
```

Details of the hosted setup, and the limits of each free tier, are in
[implementation.md](implementation.md).

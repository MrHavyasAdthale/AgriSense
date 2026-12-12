# AgriSense: from soil to market, smarter farming decisions

AgriSense gives small and medium farmers one clear answer to
"What should I do on my field today?" by combining plot-level soil sensors,
crop history, weather, AI pest detection and market prices into simple,
explainable advice.

For the hackathon the **field robot is simulated in software** (soil sensor
unit, pest camera unit and, later, a moving field rover). The simulators use
exactly the same interface the real robot will use, and everything they
produce is labeled **Simulated** in the app.

![Home screen with simulated readings](docs/screenshots/phase0-home.png)

## What's in the repo

| Folder | What it is |
| --- | --- |
| `backend/` | FastAPI API, PostgreSQL + PostGIS models for every entity in the spec, MQTT listener, HTTP fallback, seed script |
| `simulator/` | Python field robot simulator: soil sensor units and pest camera units |
| `knowledge/` | Agronomy knowledge base (Markdown with sources, Hugging Face Q&A sets, CIB&RC PDF) and the ChromaDB ingestion script |
| `datasets/` | Manifest of every dataset we use, with licenses and phases, and the downloader (data goes to git-ignored `data/`) |
| `mobile/` | Flutter app (Riverpod, Material 3, English/Telugu/Hindi strings) |
| `mosquitto/` | MQTT broker config |

## Quick start (Docker)

You need Docker with Docker Compose.

```bash
cp .env.example .env                      # then change POSTGRES_PASSWORD (and DATABASE_URL to match)
docker compose up -d --build              # db, mqtt, chroma, api
docker compose exec api python -m scripts.seed   # demo farmer, 3 plots, simulated robots
docker compose --profile sim up -d simulator camera   # start the simulated robots
```

- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/health
- Latest reading for a plot: http://localhost:8000/api/plots/PLOT-001/readings/latest

Download the open datasets (about 750 MB, see `datasets/README.md`) and load
the knowledge base into ChromaDB (downloads a small free embedding model the
first time):

```bash
pip install -U huggingface_hub
python datasets/download_datasets.py
docker compose --profile tools run --rm kb-ingest
```

For real leaf photos in the camera simulator:
`cd simulator && pip install datasets pillow && python tools/fetch_leaf_images.py`.

### Run the app

```bash
cd mobile
flutter pub get
flutter run --dart-define=API_URL=http://10.0.2.2:8000     # Android emulator
flutter run -d chrome --dart-define=API_URL=http://localhost:8000
```

On a real phone, use your computer's LAN IP in `API_URL`.

## The simulated field robot

| Robot part | Simulator | Interface (same for the real robot) |
| --- | --- | --- |
| Soil sensor unit | `python -m agrisense_sim soil` | MQTT `agrisense/{plot_id}/{device_id}/soil` (or HTTP `POST /api/readings`) |
| Pest camera unit | `python -m agrisense_sim camera` | HTTP `POST /api/devices/{device_id}/images` |
| Field rover | coming with feature F20 | MQTT `.../position`, `.../mission`, `agrisense/{device_id}/command` |

The soil model follows the spec's data rules: moisture falls through the day
and rises after water, temperatures follow a day-night cycle, pH and EC drift
slowly, every value has a little noise, and occasional dropouts and faulty
values test the backend's validation. Scenario flags (dry spell, heat wave,
high humidity, sensor fault, offline) are already in the model for the Demo
Control Panel.

Run the simulator outside Docker:

```bash
cd simulator
pip install -r requirements.txt
python -m agrisense_sim soil --transport http --api-url http://localhost:8000 --interval 10 --speed 360
python -m agrisense_sim camera --once --subfolder diseased
```

It reads device tokens from `simulator/devices.local.json`, which the seed
script writes (git-ignored). Each device authenticates with its own token
(`X-Device-Token` header over HTTP).

## Rules live in config, not code

Valid sensor ranges and device status rules are in `backend/config/*.yaml`
(spec M13). Readings outside the valid ranges are stored but flagged, never
used for advice, and the device shows "check sensor" (guardrail G4).

## Development

One Python virtual environment for everything (Python 3.12 or newer):

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows (PowerShell: .venv\Scripts\Activate.ps1)
source .venv/bin/activate          # macOS / Linux
pip install -r requirements.txt    # API, simulator, data tools
pip install -r requirements-ml.txt # optional: embeddings, image datasets
pytest                             # quick setup check (folders, .gitignore, installs)
```

Component tests:

```bash
# Backend tests need a PostGIS database
docker run -d --name agri-testdb -e POSTGRES_USER=agrisense -e POSTGRES_PASSWORD=agrisense \
  -e POSTGRES_DB=agrisense_test -p 55432:5432 postgis/postgis:16-3.4
cd backend && pip install -r requirements-dev.txt && pytest

cd simulator && pytest
cd knowledge && pytest
cd mobile && flutter analyze && flutter test
```

CI runs all of these on every pull request.

## Roadmap (spec phases)

- [x] **Phase 0, setup:** repo, Docker Compose, PostGIS, MQTT, ChromaDB, API and app skeletons, seed, robot simulator skeleton, knowledge base ingestion
- [ ] **Phase 1, foundation:** plot mapping (F1), live soil monitoring (F2), soil history (F3), weather (F4)
- [ ] **Phase 2, decision support:** irrigation advice (F5), smart alerts (F7), Demo Control Panel (F8)
- [ ] **Phase 3, AI:** pest and disease detection (F6)
- [ ] **Phase 4, additions:** rotation (F9), crop recommendation (F10), market prices (F11), field rover missions (F20), soil variability map (F21)
- [ ] **Phase 5, roadmap placeholders:** F12 to F19

## Notes

- Free tools only (spec N6). No secrets in code (N7): copy `.env.example` to `.env`.
- The MQTT broker allows anonymous connections for the local demo. Add a
  password file or TLS before exposing it beyond your own network.
- Knowledge base documents in `knowledge/docs/` are short starter summaries
  with their sources. Review them, and add more from agricultural university
  and government sources, before the demo.
- Telugu and Hindi strings were drafted for the skeleton; have a native speaker review them.

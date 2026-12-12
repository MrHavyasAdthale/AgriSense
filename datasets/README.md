# Datasets used by AgriSense

`manifest.csv` lists every dataset we checked (Hugging Face repo, size,
license, gated or not) and the `phase` / `agrisense_use` columns say where
each one goes in the build. The data itself is **never committed**: it is
downloaded into `<repo>/data/`, which is git-ignored.

```bash
pip install -U huggingface_hub
python datasets/download_datasets.py                 # small group, ~750 MB, plus 2 official PDFs
python datasets/download_datasets.py --only KisanVaani/agriculture-qa-english-only ixrbhii/crop-disease-qa
python datasets/download_datasets.py --list
```

Gated sets (TFSMAG, CropBench, MandiBench, KCC-Pairs): open the dataset page
on Hugging Face, click "Agree and access", then `hf auth login` once.

## Where each dataset is used

| Phase | Dataset | Used for | Status |
| --- | --- | --- | --- |
| 0 | KisanVaani/agriculture-qa-english-only | ChromaDB knowledge base | wired: `knowledge/ingest.py` |
| 0 | ixrbhii/crop-disease-qa | ChromaDB, F6 "More details" | wired; answers with doses are tagged `may_contain_dose` |
| 0 | CIB&RC major uses of pesticides PDF | ChromaDB, official pesticide guidance (N3, G5) | wired, tagged `official` |
| 0 | Jainamshahhh/agriground | ChromaDB | wired, only with `--include-nc` |
| 0 / 3 | mohanty/PlantVillage, geraldmc/plantdoc-full | Pest camera simulator images; F6 training and field-photo evaluation | wired: `simulator/tools/fetch_leaf_images.py` |
| 1 | it4lia/soil_moisture_dataset | Calibrate the soil simulator (drying rate, response to irrigation) | planned |
| 3 | Project-AgML pest/disease sets | Extra F6 classes (insects) | planned |
| 4 | Crop_recommendation.csv (Solshine), AbhinavManoj/Learning | F10 crop scoring: check and tune weights | planned |
| 4 | MandiBench, AGMARK dump | F11 price history and offline fallback | planned |
| 4-5 | v8shanth/india-crop-yield-prediction, CropBench, TFSMAG | F9 / F15 yield and price ranges (low, likely, high) | planned |
| 5 | vinod-anbalagan/indian-agri-advice-multilingual | F16 Telugu/Hindi advice | planned |
| 1 | AI71ai/agrillm-train-146k, judicialmind/KCC-Pairs (NC) | Extra knowledge base Q&A | planned |
| 3 | Voxel51/CropAndWeed (non-commercial) | F6 extension: weed detection, hackathon only | planned |
| 1/4 | Prazzwal07/soil_data, vancouverevs/adaption-afriadapt-agri-qa | Soil reference values; pest and crop rescue advice | planned, after the owners confirm reuse (license not stated) |

All 21 datasets in the manifest are part of the plan; see `docs/implementation.md` section 3 for the phase each one feeds.

Live APIs (called by the backend, not downloaded): Open-Meteo (F4, F5),
data.gov.in Agmarknet (F11, free key in `.env`), SoilGrids (default soil
properties for a new plot).

## License rules we follow

- **Attribution (CC BY, CC BY-SA):** keep the source and license with the
  data. Leaf images keep theirs in `simulator/sample_images/labels.csv`;
  knowledge chunks keep `source`, `source_url` and `license` in ChromaDB, and
  the app shows the source with any text it displays (spec N11).
- **Non-commercial (NC):** fine for the hackathon, not for a paid product.
  NC datasets are opt-in (`--include-nc`).
- **No derivatives (ND), e.g. it4lia:** used only to read statistics on the
  developer's machine. No modified copy is stored in the repo or shared.
- **License not stated:** not used until the owner confirms.
- **Pesticide doses:** the app never shows a dose beyond the product label or
  official guidance (N3). Q&A answers that look like they contain doses are
  tagged so the app can hide them or show the label warning.

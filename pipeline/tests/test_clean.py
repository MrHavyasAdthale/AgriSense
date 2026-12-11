"""Phase 1 cleaning tests on tiny fixtures shaped like the real datasets."""
import json

import pandas as pd
import pytest

from pipeline import clean
from pipeline.common import may_contain_dose, normalize_crop, snake, to_number


def write(path, df):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".csv":
        df.to_csv(path, index=False)
    elif path.suffix == ".jsonl":
        df.to_json(path, orient="records", lines=True)
    else:
        df.to_parquet(path, index=None)  # keeps a named index, like the real it4lia files


@pytest.fixture
def data(tmp_path):
    d = tmp_path / "data"
    write(d / "Solshine__CollegeOfAgricultureAndForestry_Agricultural_Crop_Dataset/Crop_recommendation.csv",
          pd.DataFrame({"N": [90, 85, 90, 60], "P": [42, 58, 42, 55], "K": [43, 41, 43, 44],
                        "temperature": [20.8, 21.7, 20.8, 23.0], "humidity": [82, 80, 82, 82],
                        "ph": [6.5, 7.0, 6.5, 14.0], "rainfall": [202, 226, 202, 263],
                        "label": ["rice", "Paddy", "rice", "maize"]}))
    write(d / "AbhinavManoj__Learning/data.csv",
          pd.DataFrame({"N": [10], "P": [20], "K": [30], "temperature": [25], "humidity": [60],
                        "ph": [6.0], "rainfall": [100], "label": ["Corn"]}))
    write(d / "Prazzwal07__soil_data/soil.csv",
          pd.DataFrame({"Location": ["Kailali "], "Longitude": [80.6], "Latitude": [28.7], "parentsoil": ["Alluvial"],
                        "ph": [6.1], "clay": ["10.28 %"], "organicMatter": ["1.5 %"], "totalNitrogen": ["0.08 %"],
                        "boron": ["0.5 ppm"], "p2o5": ["54.91 kg/ha"], "sand": ["40 %"]}))
    write(d / "v8shanth__india-crop-yield-prediction/crop_yield.csv",
          pd.DataFrame({"Crop": ["Arhar/Tur", "Rice"], "Year": [1997, 1997], "Season": ["Kharif     ", "Rabi"],
                        "State": ["andhra pradesh", "Assam"], "Area": [100, -5], "Production": [50, 10],
                        "Annual_Rainfall": [900, 2000], "Fertilizer": [1, 2], "Pesticide": [0.1, 0.2],
                        "Yield": [0.5, 2.0]}))
    write(d / "KisanVaani__agriculture-qa-english-only/train.parquet",
          pd.DataFrame({"question": ["How to control aphids?", "How to control aphids?", " "],
                        "answers": ["Spray neem oil 5 ml per litre.", "Spray neem oil 5 ml per litre.", "x"]}))
    write(d / "AI71ai__agrillm-train-146k/train.parquet",
          pd.DataFrame({"system_prompt": ["s"], "turns": [[{"user": "When to sow wheat?", "assistant": "November."},
                                                           {"user": "And irrigate?", "assistant": "At CRI stage."}]]}))
    write(d / "judicialmind__KCC-Pairs/data/train.jsonl",
          pd.DataFrame({"query": ["paddy blast control", "paddy blast control"], "answer": ["Use tricyclazole 75% WP", "Use tricyclazole 75% WP"],
                        "query_lang": ["en", "en"], "state": ["Andhra Pradesh"] * 2, "crop": ["Paddy (Dhan)"] * 2,
                        "category": ["Plant Protection"] * 2}))
    write(d / "geraldmc__plantdoc-full/data/train.parquet",
          pd.DataFrame({"image": [{"bytes": b"\x00", "path": "a.jpg"}], "class_label": ["Tomato leaf late blight"],
                        "host": ["Tomato"], "disease": ["late blight"], "split": ["train"]}))
    write(d / "Shiva1567867__AGMARK_Commodity_Pricing_Variety_Wise_Daily_Market_Prices_Data_Commodity_2022_2025/2024.csv",
          pd.DataFrame({"Unnamed: 0": [0, 1, 2], "State": ["Andhra Pradesh"] * 3, "District": ["Krishna"] * 3,
                        "Market": ["Vijayawada"] * 3, "Commodity": ["Tomato", "Tomato", "Onion"],
                        "Variety": ["Local"] * 3, "Grade": ["FAQ"] * 3,
                        "Arrival_Date": ["05/02/2024", "06/02/2024", "05/02/2024"],
                        "Min_Price": [800, 900, 0], "Max_Price": [1200, 800, 0], "Modal_Price": [1000, 850, 0]}))
    write(d / "it4lia__soil_moisture_dataset/field_sensor_data_consortium1.parquet",
          pd.DataFrame({"result_time": ["2024-06-01T10:00:00Z", "2024-06-01T11:00:00Z", "2024-06-01T12:00:00Z"],
                        "datastream_name": ["s"] * 3, "result": [25.0, 27.0, 140.0], "datastream_id": [1] * 3,
                        "sensor_type": ["soil_moisture"] * 3, "ground_offset": [-30] * 3})
          .set_index("result_time"))  # the real files keep the time as the parquet index
    stats = d / "AbhinavManoj__Learning/crop_dataset_structure/data/stats/x/totals.json"
    stats.parent.mkdir(parents=True)
    stats.write_text('{"total": 5, "by_crop": {"rice": 2}}')
    write(d / "vinod-anbalagan__indian-agri-advice-multilingual/train.parquet",
          pd.DataFrame({"question": ["धान की पत्तियाँ पीली क्यों हैं?", "Why are rice leaves pale?"],
                        "answer": ["नाइट्रोजन की कमी हो सकती है।", "Possibly nitrogen deficiency."],
                        "crop_primary": ["rice", "rice"], "category": ["fertilizer"] * 2,
                        "region": ["upper_gangetic_plains"] * 2}))
    ip = d / "Project-AgML__CT_PestNet_crop_pest_classification"
    write(ip / "data/train-00000-of-00007.parquet",
          pd.DataFrame({"image": [{"bytes": b"\x00", "path": "a.jpg"}], "label": [0]}))
    (ip / "README.md").write_text("---\ndataset_info:\n  features:\n  - name: image\n    dtype: image\n"
                                  "  - name: label\n    dtype:\n      class_label:\n        names:\n"
                                  "          '0': rice leaf roller\n          '1': rice leaf caterpillar\n---\n# IP102\n")
    (d / "judicialmind__MandiBench").mkdir(parents=True)
    (d / "judicialmind__MandiBench/leaderboard.json").write_text('{"model": {"mae": 1}}')
    write(d / "judicialmind__MandiBench/catalog.parquet", pd.DataFrame({"series_id": ["a"], "n_obs": [2]}))
    write(d / "judicialmind__MandiBench/series/all.parquet",
          pd.DataFrame({"series_id": ["a", "a"], "ts": ["2025-01-01", "2025-01-02"], "target": [2100.0, -1.0],
                        "cov_min_price": [2000.0, 1.0], "cov_max_price": [2200.0, 2.0],
                        "state": ["Telangana"] * 2, "district": ["Warangal"] * 2, "market": ["Warangal"] * 2,
                        "commodity": ["Cotton"] * 2, "variety": ["H-4"] * 2}))
    write(d / "judicialmind__CropBench/panel/panel.parquet",
          pd.DataFrame({"state_name": ["Andhra Pradesh"], "district_name": ["KRISHNA"], "crop": ["Rice"],
                        "season": ["Kharif"], "year": [2019], "area_ha": [1000.0], "production": [3000.0],
                        "yield": [3.0], "src": ["dacnet"]}))
    write(d / "Viharikvs__TFSMAG/india_mandi/train.parquet",
          pd.DataFrame({"series_id": ["m1"], "name": ["Onion Lasalgaon"], "unit": ["Rs/q"],
                        "timestamps": [["2025-01-01", "2025-01-02"]], "values": [[1500.0, 1550.0]]}))
    write(d / "vancouverevs__adaption-afriadapt-agri-qa/data/train_0.jsonl",
          pd.DataFrame({"instruction": ["How should Mrs. Njeri save water for maize?", None, None],
                        "output": ["<think></think>Mulch the rows and plant early.", "Ili kuboresha udongo wa shamba na mahindi, tumia mbolea ya samadi kwa wakati.", None],
                        "enhanced_prompt": ["x", "Provide your response to the following prompt: <prompt>How to improve soil?</prompt> Be brief.",
                                            "Provide your response to the following prompt: How to store beans?"],
                        "enhanced_completion": ["y", "z", "Dry them well and keep them in sealed bags."],
                        "metadata": [{"focus": "water management"}, None, None]}))
    return d


def test_helpers():
    assert snake("organicMatter") == "organic_matter"
    assert snake("Arrival_Date") == "arrival_date"
    assert normalize_crop("Paddy") == "rice"
    assert normalize_crop("Corn_(maize)") == "maize"
    assert normalize_crop("Tomato___Early_blight") == "tomato"
    assert normalize_crop("Pepper,_bell___healthy") == "pepper_bell"
    assert normalize_crop("Arhar/Tur") == "pigeonpea"
    assert to_number(pd.Series(["10.28 %", "1,409", None])).tolist()[:2] == [10.28, 1409.0]
    assert may_contain_dose("Spray 2 ml per litre") and not may_contain_dose("Remove infected leaves")


def test_ec_dat_clean_all_fixtures(data, tmp_path):
    out = tmp_path / "processed"
    assert clean.main(["--data-dir", str(data), "--out-dir", str(out)]) == 0
    report = {r["name"]: r for r in json.loads((out / "_report.json").read_text(encoding="utf-8"))}

    crops = pd.read_parquet(out / "crop_recommendation.parquet")
    assert sorted(crops["crop"]) == ["maize", "rice", "rice"]  # pH 14 dropped, duplicate dropped
    assert report["crop_recommendation"]["dropped"] == {"ph outside 3..10": 1, "duplicate": 1}

    soil = pd.read_parquet(out / "soil_samples.parquet").iloc[0]
    assert soil["clay_pct"] == 10.28 and soil["p2o5_kg_ha"] == 54.91 and soil["location"] == "Kailali"

    yld = pd.read_parquet(out / "yield_state.parquet")
    assert yld["crop"].tolist() == ["pigeonpea"] and yld["season"].tolist() == ["kharif"]

    kv = pd.read_parquet(out / "qa_kisanvaani.parquet")
    assert len(kv) == 1 and bool(kv["may_contain_dose"].iloc[0])
    assert len(pd.read_parquet(out / "qa_agrillm.parquet")) == 2

    kcc = pd.read_parquet(out / "qa_kcc.parquet")
    assert len(kcc) == 1 and kcc["crop"].iloc[0] == "rice" and kcc["may_contain_dose"].iloc[0]

    img = pd.read_parquet(out / "images_plantdoc.parquet")
    assert "image" not in img.columns and img["crop"].iloc[0] == "tomato"

    prices = pd.read_parquet(out / "prices_agmark.parquet")
    assert len(prices) == 1 and str(prices["date"].iloc[0]) == "2024-02-05"
    assert report["prices_agmark"]["dropped"]["not min <= modal <= max"] == 1

    assert any(n.startswith("non-commercial") for n in report["qa_kcc"]["notes"])
    assert any(n.startswith("license not stated") for n in report["soil_samples"]["notes"])
    assert sorted(pd.read_parquet(out / "qa_multilingual.parquet")["language"]) == ["en", "hi"]
    pests = pd.read_parquet(out / "images_ip102_pests.parquet").iloc[0]
    assert pests["label"] == "rice leaf roller" and pests["crop"] is None
    af = pd.read_parquet(out / "qa_afriadapt.parquet").set_index("question")
    assert af.loc["How should Mrs. Njeri save water for maize?", "answer"] == "Mulch the rows and plant early."
    assert af.loc["How to improve soil?", "language"] == "sw"
    assert af.loc["How to store beans?", "answer"].startswith("Dry them")
    prof = pd.read_parquet(out / "soil_moisture_profile.parquet")
    assert prof["count"].sum() == 2 and prof["depth_cm"].iloc[0] == 30  # 140 % dropped, only stats saved
    assert report["prices_mandibench"]["rows_out"] == 1
    assert pd.read_parquet(out / "yield_district.parquet")["district"].iloc[0] == "Krishna"
    assert len(pd.read_parquet(out / "timeseries_tfsmag.parquet")) == 2
    assert all(r["status"] != "failed" for r in report.values())
    md = (out / "_report.md").read_text(encoding="utf-8")
    assert "## crop_recommendation" in md and "| qa_kcc | ok |" in md


def test_max_rows_and_only(data, tmp_path):
    out = tmp_path / "p"
    clean.main(["--data-dir", str(data), "--out-dir", str(out), "--only", "qa_kisanvaani", "--max-rows", "1"])
    report = json.loads((out / "_report.json").read_text(encoding="utf-8"))
    assert [r["name"] for r in report] == ["qa_kisanvaani"] and report[0]["rows_in"] == 1

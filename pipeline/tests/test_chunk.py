"""Phase 2 chunking tests (rules from docs/implementation.md, Phase 2)."""
import json

import pandas as pd
import pytest

from pipeline import chunk
from pipeline.clean import main as clean_main  # noqa: F401  (keeps the import path honest)

QA_COLS = ["question", "answer", "crop", "disease", "topic", "language", "region", "source", "license",
           "may_contain_dose"]


def qa(rows, **defaults):
    base = dict(crop=None, disease=None, topic=None, language="en", region=None, source="s", license="l",
                may_contain_dose=False)
    return pd.DataFrame([{**base, **defaults, **r} for r in rows], columns=QA_COLS)


LONG = " ".join(f"Sentence {i} explains how to manage fall armyworm in maize with scouting and traps." for i in range(60))


@pytest.fixture
def data(tmp_path, monkeypatch):
    d = tmp_path / "data"
    p = d / "processed"
    p.mkdir(parents=True)
    qa([{"question": "What causes early blight?", "answer": "Alternaria solani fungus.", "crop": "tomato",
         "disease": "early blight"}]).to_parquet(p / "qa_crop_disease.parquet")
    qa([{"question": "How do I control aphids on okra?", "answer": "Spray neem oil 5 ml per litre."}]).to_parquet(
        p / "qa_kisanvaani.parquet")
    qa([{"question": "Kharif maize in Telangana: armyworm?", "answer": LONG},
        {"question": "What is SCSS?", "answer": "A CSS preprocessor."}]).to_parquet(p / "qa_agriground.parquet")
    qa([{"question": "Develop a comprehensive answer. ### QUESTION: When to sow wheat? ### ANSWER:",
         "answer": "In November."}]).to_parquet(p / "qa_agrillm.parquet")
    qa([{"question": "धान की पत्तियाँ पीली क्यों हैं?", "answer": "नाइट्रोजन की कमी। " * 60, "crop": "rice",
         "language": "hi"}]).to_parquet(p / "qa_multilingual.parquet")
    (d / "reference_docs").mkdir()
    (d / "reference_docs" / chunk.PDFS["cibrc_pdf"]["file"]).write_bytes(b"%PDF fake")
    # shaped like real pypdf output of the CIB&RC table (pages 3 and 8)
    pages = [(3, "3 \n \nAzadirachtin 05.00% w/w Min. Neem Extract Concentrates \nTea Caterpillar, Pink mite, \n"
                 "Red spider mites, Thrips \n- 200.0 400 05 \nRice \n(Paddy) \nBrown plant hopper, Leaf \n"
                 "folder, Stem borer \n- 200.0 400 05 \nBacillus thuringiensis var. galleriae 1593 M serotype H 59 5b, "
                 "1.3% flowable concentrate Potency 1500 \nIU/mg \nCabbage & \nCauliflower \nDiamond back moth \n"
                 "- 06-1.0 500 - \n"),
             (8, "8 \n \nMetarhizium anisopliae 1.15% WP (1x108 CFU/gm min) Strain No. AAI, Allahabad, Accession No. \n"
                 "NAIMCC-F-03037. \nChickpea Heliothis armigera 2.5 500 -\n- \nCrop Common name of the \n"
                 "target organism \nTomato Root-knot nematodes \nTreat the seeds with Trichoderma viride l.5% WP @ 20 \n"
                 "gm/kg of seeds. \n")]
    monkeypatch.setattr(chunk, "read_pdf_pages", lambda path: pages)
    return d


def run(data, tmp_path, *extra):
    out = tmp_path / "chunks"
    assert chunk.main(["--data-dir", str(data), "--out-dir", str(out), *extra]) == 0
    return out


def test_cap_core_keeps_whole_answers():
    df = pd.DataFrame({"parent_id": ["a", "a", "b", "c", "c", "c"], "core": [True] * 6})
    kept = chunk.cap_core(df, 3)
    assert kept.sum() <= 3
    assert all(kept[df["parent_id"] == p].nunique() == 1 for p in "abc")  # never half an answer


def test_split_text_caps_and_overlap():
    pieces = chunk.split_text(LONG, 400)
    assert len(pieces) > 1 and all(len(p) <= 400 for p in pieces)
    assert pieces[1].startswith("…")  # overlap carried from the previous piece


def test_ec_chk_rules(data, tmp_path):
    out = run(data, tmp_path)
    short = pd.read_parquet(out / "qa_crop_disease.parquet")
    assert len(short) == 1 and short["text"].iloc[0] == "Q: What causes early blight?\nA: Alternaria solani fungus."

    kv = pd.read_parquet(out / "qa_kisanvaani.parquet").iloc[0]
    assert kv["crop"] == "okra" and kv["may_contain_dose"]  # tagged from text, dose recomputed

    ag = pd.read_parquet(out / "qa_agriground.parquet")
    assert set(ag["question"]) == {"Kharif maize in Telangana: armyworm?"}  # off-topic SCSS row dropped
    assert len(ag) > 1 and (ag["chars"] <= chunk.ENGLISH_MAX).all()
    assert ag["text"].str.startswith("Q: Kharif maize in Telangana").all() and ag["parent_id"].nunique() == 1
    assert ag["core"].all()  # India-related

    assert pd.read_parquet(out / "qa_agrillm.parquet")["question"].iloc[0] == "When to sow wheat?"
    ml = pd.read_parquet(out / "qa_multilingual.parquet")
    assert len(ml) > 1 and (ml["chars"] <= chunk.INDIC_MAX).all()

    pdf = pd.read_parquet(out / "cibrc_pdf.parquet")
    assert pdf["official"].all()
    products = ["Azadirachtin", "Bacillus thuringiensis", "Metarhizium"]
    assert len(pdf) == 3
    for text in pdf["text"]:  # every chunk names exactly one product
        assert text.startswith("Product: ") and sum(p in text.split("\n")[0] for p in products) == 1
    bt = pdf[pdf["text"].str.contains("galleriae")]["text"].iloc[0]
    assert "IU/mg" in bt.split("\n")[0] and "Cabbage & Cauliflower Diamond back moth" in bt
    assert "NAIMCC-F-03037" in pdf[pdf["text"].str.contains("Metarhizium")]["text"].iloc[0].split("\n")[0]

    notes = pd.read_parquet(out / "curated_notes.parquet")
    assert len(notes) and (notes["chars"] <= chunk.PROSE_MAX).all()

    core = pd.read_parquet(out / "chunks_core.parquet")
    assert core["core"].all() and len(core) <= chunk.CORE_LIMIT
    for p in out.glob("*.parquet"):
        df = pd.read_parquet(p)
        assert df["text"].str.len().gt(0).all() and df["chunk_id"].is_unique
        assert df[["source", "license", "language"]].notna().all().all()
    report = (out / "_chunk_report.md").read_text(encoding="utf-8")
    assert "Total chunks" in report and "```" in report


def test_only_run_keeps_other_report_lines(data, tmp_path):
    out = run(data, tmp_path)
    run(data, tmp_path, "--only", "qa_kisanvaani")
    report = (out / "_chunk_report.md").read_text(encoding="utf-8")
    assert "| qa_crop_disease |" in report and "| qa_kisanvaani |" in report


def test_ec_chk_ids_are_stable(data, tmp_path):
    a = pd.read_parquet(run(data, tmp_path / "a") / "qa_agriground.parquet")
    b = pd.read_parquet(run(data, tmp_path / "b") / "qa_agriground.parquet")
    assert a["chunk_id"].tolist() == b["chunk_id"].tolist()


def test_disease_info(data, tmp_path):
    raw = data / "ixrbhii__crop-disease-qa"
    raw.mkdir()
    pd.DataFrame({"crop": ["Tomato", "Tomato"], "disease": ["Early Blight"] * 2,
                  "model_label_name": ["Tomato___Early_blight"] * 2, "category": ["symptoms", "treatment"],
                  "answer": ["Target-like rings.", "Remove lower leaves."]}).to_parquet(raw / "train.parquet")
    out = run(data, tmp_path, "--only", "disease_info")
    info = json.loads((out / "disease_info.json").read_text(encoding="utf-8"))
    assert info["Tomato___Early_blight"]["crop"] == "tomato"
    assert set(info["Tomato___Early_blight"]["sections"]) == {"symptoms", "treatment"}


def test_icar_title_after_bullets():
    p1 = ("6\nICAR TECHNOLOGIES: BIOPESTICIDES\n y Microbial constituent: Bacillus thuringiensis var. kurstaki \n"
          "ICAR-NBAIR BT25 \n y Type: Liquid; 1 × 108 cfu/mL\n y benefits:\n \x8a 85-90% reduction in pest\n"
          "6. Shatpada Armour\nContact:\nDirector, ICAR-NBAIR\n")
    p2 = " y Microbial constituent: Beauveria bassiana\n y Shelf life: 12 months\n"
    p3 = " y benefits: 30% more yield\n7. Next Product\n"
    toc = "1. Alpha\n2. Beta\n3. Gamma\n"
    foreword = "FOREWORD\nBiopesticides have a huge role to play.\n"
    blocks = chunk.parse_icar([(2, foreword), (3, toc), (20, p1), (21, p2), (22, p3)])
    assert [b["title"] for b in blocks] == ["Introduction", "6. Shatpada Armour", "7. Next Product"]
    assert blocks[2]["page"] == 21 and "30% more yield" in blocks[2]["text"]
    assert "kurstaki ICAR-NBAIR BT25" in blocks[1]["text"] and "Beauveria" in blocks[2]["text"]

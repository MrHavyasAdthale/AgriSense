"""Phase 3 tests with a tiny bag-of-words embedder (no model download), real local ChromaDB."""
import hashlib
import json
import re

import numpy as np
import pandas as pd
import pytest
import yaml

from pipeline import embed, eval_retrieval


def fake_encode(texts):
    out = np.zeros((len(texts), 384), dtype=np.float32)
    for i, t in enumerate(texts):
        for w in re.findall(r"\w+", t.lower()):
            out[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % 384] += 1
    norms = np.linalg.norm(out, axis=1, keepdims=True)
    return out / np.where(norms == 0, 1, norms)


@pytest.fixture(autouse=True)
def fake_models(monkeypatch):
    calls = []

    def encode(texts):
        calls.append(len(texts))
        return fake_encode(texts)

    monkeypatch.setattr(embed, "_MODELS", {embed.EN_MODEL: encode, embed.INDIC_MODEL: encode})
    return calls


def chunks(rows, language="en", core=True, prefix="a"):
    return pd.DataFrame([{
        "chunk_id": f"{prefix}{i}{language}", "parent_id": f"p{i}", "chunk_no": 0, "n_chunks": 1, "text": t,
        "question": None, "crop": "tomato" if "tomato" in t else None, "disease": None, "topic": None,
        "language": language, "region": None, "source": "src", "license": "lic", "may_contain_dose": False,
        "official": False, "page": None, "core": core if i == 0 else False, "chars": len(t)} for i, t in enumerate(rows)])


@pytest.fixture
def data(tmp_path):
    d = tmp_path / "data"
    c = d / "processed" / "chunks"
    c.mkdir(parents=True)
    chunks(["Q: brown rings on tomato leaves? A: early blight, Alternaria target spots.",
            "Q: what is crop rotation? A: growing different crops in sequence.",
            "Q: drip irrigation benefits? A: saves water."]).to_parquet(c / "qa_a.parquet")
    pd.concat([chunks(["Q: धान की पत्तियाँ पीली? A: नाइट्रोजन की कमी।"], language="hi", prefix="b"),
               chunks(["Q: neem for aphids? A: azadirachtin spray."], language="en", core=False, prefix="c")]
              ).reset_index(drop=True).to_parquet(c / "qa_b.parquet")
    pd.DataFrame().to_parquet(c / "chunks_core.parquet")  # ignored
    return d


def test_ec_emb_counts_match_and_cache(data, fake_models):
    assert embed.main(["--data-dir", str(data)]) == 0
    report = json.loads((data / "processed/embeddings/_embed_report.json").read_text(encoding="utf-8"))
    assert report["count_check"]["match"]
    assert report["count_check"]["actual"] == {"agri_knowledge": 4, "agri_knowledge_indic": 1}
    import chromadb
    coll = chromadb.PersistentClient(path=str(data / "chroma")).get_collection("agri_knowledge")
    assert coll.metadata["embedding_model"] == embed.EN_MODEL and "embedded_on" in coll.metadata
    got = coll.get(ids=["a0en"], include=["metadatas", "documents"])
    assert got["metadatas"][0]["crop"] == "tomato" and "region" not in got["metadatas"][0]  # None left out

    calls_before = len(fake_models)
    assert embed.main(["--data-dir", str(data), "--rebuild"]) == 0  # rebuild reuses cached vectors
    assert len(fake_models) == calls_before
    report = json.loads((data / "processed/embeddings/_embed_report.json").read_text(encoding="utf-8"))
    assert report["count_check"]["match"]


def test_resume_from_slices(data, monkeypatch, fake_models):
    monkeypatch.setattr(embed, "SLICE", 2)
    cache = data / "processed" / "embeddings"
    ids, texts = ["x1", "x2", "x3"], ["a b", "c d", "e f"]
    first = embed.embed_in_slices(cache, "src", "en", ids, texts, embed.EN_MODEL)
    calls = len(fake_models)
    again = embed.embed_in_slices(cache, "src", "en", ids, texts, embed.EN_MODEL)
    assert len(fake_models) == calls and np.allclose(first, again)  # all slices reused


def test_export_core(data):
    embed.main(["--data-dir", str(data)])
    assert embed.main(["--data-dir", str(data), "--export-core"]) == 0
    import chromadb
    client = chromadb.PersistentClient(path=str(data / "chroma_core"))
    assert client.get_collection("agri_knowledge").count() == 1  # only core chunks
    assert client.get_collection("agri_knowledge_indic").count() == 1
    assert (data / "chroma_core.zip").exists()


def test_eval_retrieval(data, tmp_path):
    embed.main(["--data-dir", str(data)])
    qfile = tmp_path / "q.yaml"
    qfile.write_text(yaml.safe_dump([
        {"q": "brown rings on tomato leaves", "all_of": [["early blight", "alternaria"]]},
        {"q": "what is crop rotation", "all_of": [["rotation"]]},
        {"q": "धान की पत्तियाँ पीली", "collection": "agri_knowledge_indic", "all_of": [["धान"]]},
    ], allow_unicode=True), encoding="utf-8")
    assert eval_retrieval.main(["--data-dir", str(data), "--questions", str(qfile)]) == 0
    report = (data / "processed/embeddings/_eval_report.md").read_text(encoding="utf-8")
    assert "2 of 2 English questions pass" in report


def test_question_file_has_20_english():
    qs = yaml.safe_load((embed.Path(eval_retrieval.__file__).parent / "eval_questions.yaml").read_text(encoding="utf-8"))
    assert sum(q.get("collection", "agri_knowledge") == "agri_knowledge" for q in qs) == 20

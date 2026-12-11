"""Phase 4 knowledge search: crop filter, threshold, G5 re-rank, source URLs, Indic routing."""
import hashlib
import math
import re

import chromadb
import pytest

from app.services import knowledge

EN = "sentence-transformers/all-MiniLM-L6-v2"
INDIC = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DIM = 128


def fake_embed(texts):
    """Bag of words hashed into DIM buckets, unit length: shared words -> high cosine."""
    out = []
    for t in texts:
        v = [0.0] * DIM
        for w in re.findall(r"\w+", t.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % DIM] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        out.append([x / n for x in v])
    return out


CHUNKS = [
    ("c1", "Tomato early blight shows brown rings on leaves. Remove infected leaves and rotate crops.",
     {"crop": "tomato", "disease": "early_blight", "source": "ixrbhii/crop-disease-qa", "official": False}),
    ("c2", "Early blight on tomato leaves: spray mancozeb fungicide as per label.",
     {"crop": "tomato", "disease": "early_blight", "source": "AI71ai/agrillm-train-146k", "official": False,
      "may_contain_dose": True}),
    ("c3", "Early blight tomato leaves control: neem oil and Trichoderma are organic options.",
     {"crop": "tomato", "source": "KisanVaani/agriculture-qa-english-only", "official": False}),
    ("c4", "Product: Trichoderma viride. Tomato early blight leaves. Registered biopesticide control.",
     {"crop": "tomato", "source": "Central Insecticides Board & Registration Committee (PPQS, Govt. of India)",
      "official": True, "page": 12}),
    ("c5", "Early blight on potato leaves with brown rings. Control early blight in potato.",
     {"crop": "potato", "source": "AI71ai/agrillm-train-146k", "official": False}),
    ("c6", "Brown rings on tomato leaves are early blight in the African highlands.",
     {"crop": "tomato", "source": "vancouverevs/adaption-afriadapt-agri-qa", "official": False}),
    ("c7", "Crop water need: reference evapotranspiration times crop coefficient.",
     {"crop": "general", "topic": "irrigation",
      "source": "FAO Irrigation and Drainage Paper 56 - Crop evapotranspiration", "official": False}),
    ("c8", "Rotate tomato with legumes to break disease cycles.", {"source": "Jainamshahhh/agriground"}),
]


@pytest.fixture(scope="module")
def kb():
    client = chromadb.EphemeralClient()
    for name in ("agri_knowledge", "agri_knowledge_indic"):
        try:
            client.delete_collection(name)
        except Exception:
            pass
    en = client.create_collection("agri_knowledge", configuration={"hnsw": {"space": "cosine"}},
                                  embedding_function=None)
    ids, docs, metas = zip(*CHUNKS)
    en.add(ids=list(ids), documents=list(docs), metadatas=list(metas), embeddings=fake_embed(list(docs)))
    indic = client.create_collection("agri_knowledge_indic", configuration={"hnsw": {"space": "cosine"}},
                                     embedding_function=None)
    hi = "धान में पत्ती झुलसा रोग का नियंत्रण"
    indic.add(ids=["h1"], documents=[hi], embeddings=fake_embed([hi]),
              metadatas=[{"crop": "rice", "language": "hi", "source": "vinod-anbalagan/indian-agri-advice-multilingual"}])
    knowledge.set_client(client)
    knowledge.set_embedder(EN, fake_embed)
    knowledge.set_embedder(INDIC, fake_embed)
    yield client
    knowledge.set_client(None)
    knowledge.set_embedder(EN, None)
    knowledge.set_embedder(INDIC, None)


def test_every_result_has_source_and_url(kb):
    res = knowledge.search("brown rings on tomato leaves", crop="Tomato")
    assert res["found"] and 1 <= len(res["results"]) <= 5
    for r in res["results"]:
        assert r["source"] and r["url"].startswith("https://")
    urls = {r["source"]: r["url"] for r in res["results"]}
    assert urls.get("ixrbhii/crop-disease-qa") == "https://huggingface.co/datasets/ixrbhii/crop-disease-qa"


def test_unlicensed_source_is_never_returned(kb):
    res = knowledge.search("brown rings on tomato leaves african highlands", k=20)
    assert "c6" not in {r["chunk_id"] for r in res["results"]}


def test_crop_filter_prefers_plot_crop(kb):
    res = knowledge.search("early blight brown rings leaves", crop="Tomato")
    assert res["results"][0]["crop"] == "tomato"
    assert res["crop"] == "tomato"


def test_low_relevance_returns_not_found(kb):
    res = knowledge.search("tomato smartphone price comparison")  # farming word, but nothing similar
    assert res["found"] is False and res["results"] == [] and res["message"]


@pytest.mark.parametrize("q", ["who won the cricket world cup in 2011", "how to bake a chocolate cake",
                               "python list comprehension syntax", "best smartphone under 20000 rupees"])
def test_off_topic_questions_are_not_found(kb, q):
    res = knowledge.search(q)
    assert res["found"] is False and "farming" in res["message"]


@pytest.mark.parametrize("q", ["brown rings on tomato leaves", "my soil is too acidic, how do I correct the pH",
                               "how much water does a crop need, reference evapotranspiration",
                               "when is wheat ready to harvest", "how to prepare vermicompost at home",
                               "what is crop rotation", "pink bollworm in cotton"])
def test_farming_questions_pass_the_domain_check(q):
    assert knowledge.is_farming_question(q)


def test_treatment_questions_put_official_and_organic_first(kb):
    res = knowledge.search("how to control early blight on tomato leaves", crop="Tomato")
    assert res["treatment_question"] is True
    top = res["results"][0]
    assert top["official"] or top["organic"]
    order = [r["chunk_id"] for r in res["results"]]
    assert order.index("c2") > order.index("c4") and order.index("c2") > order.index("c3")
    assert res.get("dose_note")


def test_indic_question_uses_indic_collection(kb):
    res = knowledge.search("धान में पत्ती झुलसा रोग का नियंत्रण कैसे करें")
    assert res["collection"] == "agri_knowledge_indic"
    assert res["results"][0]["chunk_id"] == "h1"


def test_topic_filter_and_general_crop(kb):
    res = knowledge.search("crop water need evapotranspiration coefficient", crop="Tomato", topic="irrigation")
    assert res["results"][0]["chunk_id"] == "c7"
    assert res["results"][0]["url"] == "https://www.fao.org/3/X0490E/x0490e00.htm"


def test_search_endpoint_uses_plot_crop(client, seeded, kb):
    r = client.post("/api/knowledge/search", json={"question": "early blight brown rings leaves", "plot_id": "PLOT-001"})
    assert r.status_code == 200
    body = r.json()
    assert body["crop"] == "tomato" and body["results"][0]["crop"] == "tomato"
    assert client.post("/api/knowledge/search", json={"question": "x", "plot_id": "PLOT-001"}).status_code == 422


def test_crop_search_skips_domain_check_and_demotes_other_crops(kb):
    res = knowledge.search("early blight brown rings control", crop="Tomato", k=10)
    assert res["found"]
    order = [r["chunk_id"] for r in res["results"]]
    potato = next(r for r in res["results"] if r["chunk_id"] == "c5")
    assert order.index("c1") < order.index("c5")  # potato advice ranks below tomato advice on a tomato plot
    assert potato["rank_score"] < potato["score"]
    assert knowledge.is_farming_question("fall armyworm control")

import json
from pathlib import Path

from ingest import dataset_chunks, external_chunks, may_contain_dose


def write_dataset(data_dir: Path, repo: str, rows: list[dict]) -> None:
    folder = data_dir / repo.replace("/", "__") / "data"
    folder.mkdir(parents=True)
    (folder / "train.jsonl").write_text("\n".join(json.dumps(r) for r in rows))


def test_qa_rows_become_chunks_with_source_and_license(tmp_path):
    write_dataset(tmp_path, "ixrbhii/crop-disease-qa", [
        {"crop": "Tomato", "disease": "Early Blight", "category": "disease_management",
         "question": "How to manage early blight?", "answer": "Spray mancozeb 75% WP at 2 g per litre."},
        {"crop": "Tomato", "disease": "Early Blight", "category": "disease_identification",
         "question": "What does it look like?", "answer": "Target-like brown rings on old leaves."},
        {"crop": "Tomato", "disease": "x", "category": "y", "question": "", "answer": "dropped"},
    ])
    spec = {"repo_id": "ixrbhii/crop-disease-qa", "license": "CC-BY-4.0", "question": "question",
            "answer": "answer", "crop_column": "crop", "disease_column": "disease",
            "topic_column": "category",
            "topic_map": {"disease_management": "treatment", "disease_identification": "symptoms"}}
    chunks = dataset_chunks(spec, tmp_path)
    assert len(chunks) == 2
    first, second = chunks
    assert first.text.startswith("Q: How to manage early blight?")
    assert first.metadata["topic"] == "treatment" and second.metadata["topic"] == "symptoms"
    assert first.metadata["crop"] == "tomato"
    assert first.metadata["source_url"] == "https://huggingface.co/datasets/ixrbhii/crop-disease-qa"
    assert first.metadata["license"] == "CC-BY-4.0"
    assert first.metadata["may_contain_dose"] is True
    assert second.metadata["may_contain_dose"] is False


def test_missing_dataset_is_skipped(tmp_path):
    assert dataset_chunks({"repo_id": "a/b", "license": "x", "question": "q", "answer": "a"}, tmp_path) == []


def test_non_commercial_sources_need_opt_in(tmp_path):
    write_dataset(tmp_path, "Jainamshahhh/agriground", [{"question": "q1", "answer": "a1"}])
    without = external_chunks(tmp_path, include_nc=False)
    with_nc = external_chunks(tmp_path, include_nc=True)
    assert not any(c.metadata["source"] == "Jainamshahhh/agriground" for c in without)
    assert any(c.metadata["source"] == "Jainamshahhh/agriground" for c in with_nc)


def test_dose_detection():
    assert may_contain_dose("Use 2 ml/litre of water")
    assert may_contain_dose("Apply 25 kg per acre")
    assert may_contain_dose("imidacloprid 17.8% SL")
    assert not may_contain_dose("Remove infected leaves and rotate crops for 2 years")

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from fetch_leaf_images import row_label, save, select  # noqa: E402

from agrisense_sim.units import CameraUnit  # noqa: E402


class FakeImage:
    def convert(self, mode):
        return self

    def save(self, path, fmt, quality):
        Path(path).write_bytes(b"jpeg")


def test_labels_from_both_sources():
    assert row_label({"label": "Tomato___Early_blight", "crop": "Tomato"}) == ("Tomato___Early_blight", "Tomato", False)
    assert row_label({"label": "Tomato___healthy"})[2] is True
    assert row_label({"class_label": "Tomato leaf", "host": "Tomato", "is_healthy": True}) == ("Tomato leaf", "Tomato", True)


def test_select_limits_per_class_and_filters_crops():
    rows = [{"label": lab, "image": FakeImage()} for lab in
            ["Tomato___Early_blight"] * 5 + ["Tomato___healthy"] * 5 + ["Apple___Black_rot"] * 5]
    picks = list(select(rows, "plantvillage", per_class=2, crops={"tomato"}))
    assert [p.label for p in picks].count("Tomato___Early_blight") == 2
    assert [p.label for p in picks].count("Tomato___healthy") == 2
    assert not any("Apple" in p.label for p in picks)
    assert {p.subfolder for p in picks} == {"healthy", "diseased"}


def test_save_writes_images_and_labels(tmp_path):
    rows = [{"label": "Tomato___Late_blight", "image": FakeImage()}]
    assert save(select(rows, "plantvillage", 1, None), tmp_path) == 1
    assert (tmp_path / "diseased" / "pv_tomato_late_blight_1.jpg").exists()
    with (tmp_path / "labels.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["license"] == "CC BY-SA 3.0"


def test_camera_prefers_real_photos_over_placeholders(tmp_path):
    (tmp_path / "diseased").mkdir()
    (tmp_path / "diseased" / "placeholder_spots_1.png").write_bytes(b"x")
    cam = CameraUnit("DEV-C001", "PLOT-001", "tok", tmp_path)
    assert [p.name for p in cam.images()] == ["placeholder_spots_1.png"]
    (tmp_path / "diseased" / "pv_tomato_early_blight_1.jpg").write_bytes(b"x")
    assert [p.name for p in cam.images()] == ["pv_tomato_early_blight_1.jpg"]

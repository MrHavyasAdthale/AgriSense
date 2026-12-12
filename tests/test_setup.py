"""Quick Phase 0 setup check (P0.6): run with `pytest` from the repo root."""
import importlib
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent


def git_ignored(path: str) -> bool:
    return subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0


def test_ec_sec_01_env_file_is_git_ignored():
    assert git_ignored(".env")
    assert git_ignored(".env.local")
    assert not git_ignored(".env.example")


def test_data_folders_exist_and_are_ignored():
    for folder in ["data/raw", "data/processed"]:
        assert (ROOT / folder).is_dir(), f"missing {folder}"
    assert git_ignored("data/processed/anything.parquet")
    assert not git_ignored("data/README.md")


@pytest.mark.parametrize("folder", ["backend", "simulator", "knowledge", "datasets", "mobile", "docs"])
def test_project_folders_exist(folder):
    assert (ROOT / folder).is_dir()


@pytest.mark.parametrize("module", [
    "fastapi", "sqlalchemy", "geoalchemy2", "psycopg", "paho.mqtt.client", "shapely",
    "yaml", "pandas", "pyarrow", "pypdf", "huggingface_hub", "chromadb", "requests",
])
def test_requirements_are_installed(module):
    importlib.import_module(module)


def test_config_files_parse():
    for path in (ROOT / "backend" / "config").glob("*.yaml"):
        assert yaml.safe_load(path.read_text()), path.name
    assert yaml.safe_load((ROOT / "knowledge" / "sources.yaml").read_text())["datasets"]


def test_env_example_has_no_real_secrets():
    text = (ROOT / ".env.example").read_text()
    assert "change-me" in text
    assert "AGMARKNET_API_KEY=\n" in text

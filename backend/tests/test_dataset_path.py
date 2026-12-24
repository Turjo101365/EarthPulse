"""Clients may only load dataset files from backend/data/."""
import pytest
from fastapi.testclient import TestClient

from backend import data_generator


@pytest.fixture()
def data_dir(tmp_path, monkeypatch):
    folder = tmp_path / "data"
    folder.mkdir()
    (folder / "fires.csv").write_text("latitude,longitude,frp\n23.7,90.4,12\n", encoding="utf-8")
    (folder / "broken.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "secret.csv").write_text("latitude,longitude\n1,1\n", encoding="utf-8")
    (folder / "notes.txt").write_text("x", encoding="utf-8")
    monkeypatch.setattr(data_generator, "DATA_DIR", folder)
    return folder


@pytest.mark.parametrize("name", ["../secret.csv", "notes.txt", "missing.csv", "", "/etc/passwd"])
def test_other_paths_are_not_found(data_dir, name):
    with pytest.raises(FileNotFoundError):
        data_generator.dataset_path(name)


def test_absolute_paths_outside_the_folder_are_not_found(data_dir):
    with pytest.raises(FileNotFoundError):
        data_generator.dataset_path(str(data_dir.parent / "secret.csv"))


def test_files_in_the_folder_resolve_by_name_or_full_path(data_dir):
    expected = (data_dir / "fires.csv").resolve()
    assert data_generator.dataset_path("fires.csv") == expected
    assert data_generator.dataset_path(str(expected)) == expected


def test_endpoint_answers_without_details(data_dir):
    from backend.main import app

    client = TestClient(app)  # no lifespan: only the route is needed
    missing = client.post("/api/dataset/load", json={"file_path": str(data_dir.parent / "secret.csv")})
    assert missing.status_code == 404 and str(data_dir.parent) not in missing.text
    broken = client.post("/api/dataset/load", json={"file_path": "broken.json"})
    assert broken.status_code == 400 and "Expecting" not in broken.text

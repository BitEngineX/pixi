import json
from datetime import date
from pathlib import Path

import pytest

from pixi_matrix import storage
from pixi_matrix.storage import DataError, Store


def test_pixi_data_dir_wins(data_dir):
    assert storage.data_dir() == data_dir


def test_old_data_next_to_the_code_is_still_used(tmp_path, monkeypatch):
    monkeypatch.delenv("PIXI_DATA_DIR")
    monkeypatch.setattr(storage, "legacy_data_dir", lambda: tmp_path)
    assert storage.data_dir() == storage.user_data_dir()
    (tmp_path / "tasks.json").write_text("[]", encoding="utf-8")
    assert storage.data_dir() == tmp_path


@pytest.mark.parametrize(
    ("platform", "variable", "tail"),
    [
        ("linux", "XDG_DATA_HOME", "pixi"),
        ("win32", "APPDATA", "pixi"),
    ],
)
def test_user_data_dir(monkeypatch, tmp_path, platform, variable, tail):
    monkeypatch.setenv(variable, str(tmp_path))
    assert storage.user_data_dir(platform) == tmp_path / tail


def test_user_data_dir_on_macos():
    assert storage.user_data_dir("darwin") == Path.home() / "Library" / "Application Support" / "pixi"


def test_persian_text_is_saved_as_utf8(store):
    store.save_tasks([{"label": "[T] تماس با مشتری"}])
    assert "تماس با مشتری" in store.tasks_path.read_bytes().decode("utf-8")
    assert store.load_tasks()[0]["label"] == "[T] تماس با مشتری"
    assert list(store.root.glob("*.tmp")) == []


def test_missing_files_mean_empty_data(store):
    assert store.load_tasks() == []
    assert store.load_logs() == []
    assert store.score_history() == []


@pytest.mark.parametrize("content", ["{ not json", '{"a": 1}'])
def test_broken_tasks_file_is_reported_and_left_alone(store, content):
    store.tasks_path.write_text(content, encoding="utf-8")
    with pytest.raises(DataError):
        store.load_tasks()
    assert store.tasks_path.read_text(encoding="utf-8") == content


def test_broken_log_file_is_kept_as_backup(store):
    store.logs_path.write_text("{ not json", encoding="utf-8")
    store.add_log("hello")
    assert len(store.load_logs()) == 1
    assert (store.root / "logs.json.bak").read_text(encoding="utf-8") == "{ not json"


def test_log_keeps_the_last_500_entries(store):
    store.logs_path.write_text(json.dumps([f"old {i}" for i in range(500)]), encoding="utf-8")
    store.add_log("new")
    logs = store.load_logs()
    assert len(logs) == 500
    assert logs[0] == "old 1"
    assert logs[-1].endswith("new")


def test_day_rollover_archives_the_score_once(store):
    store.state_path.write_text('{"day_score": 120, "last_date": "2026-01-01"}', encoding="utf-8")
    state, archived = store.roll_over_day(today=date(2026, 1, 3))
    assert archived == (date(2026, 1, 1), 120)
    assert state["day_score"] == 0
    assert store.roll_over_day(today=date(2026, 1, 3))[1] is None
    assert store.score_history() == ["2026-01-01: 120.00"]


def test_clock_going_backwards_does_not_archive(store):
    store.state_path.write_text('{"day_score": 5, "last_date": "2026-01-03"}', encoding="utf-8")
    state, archived = store.roll_over_day(today=date(2026, 1, 2))
    assert archived is None
    assert state["day_score"] == 5


def test_nan_left_by_version_1_0_is_reset(store):
    store.state_path.write_text('{"day_score": NaN, "last_date": "2026-01-01"}', encoding="utf-8")
    assert store.load_state()["day_score"] == 0


def test_store_defaults_to_the_data_dir(data_dir):
    assert Store().root == data_dir

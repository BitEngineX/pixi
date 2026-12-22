import json
import os
import subprocess
import sys

import pytest

from pixi_matrix import __version__, cli, tasks


def run(*args):
    return cli.main(list(args))


def load(store):
    return {tasks.display_name(t["label"]): t for t in tasks.walk(store.load_tasks())}


def test_first_add_creates_the_inbox(store, capsys):
    assert run("add", "Write report") == 0
    assert run("add", "Second") == 0
    items = store.load_tasks()
    assert [i["label"] for i in items] == ["[F] Inbox"]
    assert [t["label"] for t in items[0]["children"]] == ["[T] Write report", "[T] Second"]
    assert "added to Inbox" in capsys.readouterr().out


def test_add_matches_the_folder_name_exactly(store):
    store.save_tasks([tasks.new_node("Homework", "folder"), tasks.new_node("Work", "folder")])
    assert run("add", "a", "--folder", "work") == 0
    homework, work = store.load_tasks()
    assert homework["children"] == []
    assert len(work["children"]) == 1
    assert run("add", "b", "--folder", "Wor") == 1


def test_add_rejects_an_empty_name(store):
    assert run("add", "   ") == 1
    assert store.load_tasks() == []


def test_complete_scores_and_logs(store, capsys):
    run("add", "a")
    uid = load(store)["a"]["uid"]
    assert run("move", uid[:8], "q1") == 0
    assert run("complete", uid[:8], "--value", "2") == 0
    assert "Added score: 300.00" in capsys.readouterr().out
    task = load(store)["a"]
    assert task["completed"] and task["quadrant"] is None
    assert store.load_state()["day_score"] == 300
    assert any("Completed task" in line for line in store.load_logs())


@pytest.mark.parametrize("value", ["0", "nan", "-3"])
def test_bad_value_changes_nothing(store, value):
    run("add", "a")
    uid = load(store)["a"]["uid"]
    run("move", uid, "Q1")
    assert run("complete", uid, "--value", value) == 1
    assert not load(store)["a"]["completed"]
    assert store.load_state()["day_score"] == 0


def test_complete_needs_a_quadrant(store, capsys):
    run("add", "a")
    assert run("complete", load(store)["a"]["uid"]) == 1
    assert "no quadrant" in capsys.readouterr().out


def test_list_shows_full_uids(store, capsys):
    run("add", "a")
    capsys.readouterr()
    run("list")
    assert load(store)["a"]["uid"] in capsys.readouterr().out


def test_inbox_hides_completed_tasks(store, capsys):
    run("add", "open task")
    run("add", "done task")
    uid = load(store)["done task"]["uid"]
    run("move", uid, "Q2")
    run("complete", uid)
    capsys.readouterr()
    run("list", "--inbox")
    out = capsys.readouterr().out
    assert "open task" in out
    assert "done task" not in out


def test_folders_cannot_be_moved_or_completed(store):
    run("add", "a")
    folder = load(store)["Inbox"]["uid"]
    assert run("move", folder, "Q1") == 1
    assert run("complete", folder) == 1
    assert load(store)["Inbox"]["quadrant"] is None


def test_move_rejects_unknown_quadrant(store):
    run("add", "a")
    assert run("move", load(store)["a"]["uid"], "Q5") == 1


def test_priorities_follow_the_order_of_moves(store):
    for name in ("a", "b"):
        run("add", name)
        run("move", load(store)[name]["uid"], "Q1")
    run("move", load(store)["a"]["uid"], "Q1")
    assert load(store)["b"]["priority"] == 2
    assert load(store)["a"]["priority"] == 3


def test_ambiguous_prefix_is_refused(store, capsys):
    first, second = tasks.new_node("a", "task"), tasks.new_node("b", "task")
    first["uid"], second["uid"] = "abc-1", "abc-2"
    store.save_tasks([first, second])
    assert run("delete", "abc") == 1
    assert "matches 2 items" in capsys.readouterr().out
    assert run("delete", "abc-2") == 0
    assert list(load(store)) == ["a"]


def test_unknown_id(store):
    assert run("delete", "nope") == 1


def test_stats_does_not_show_an_old_score_as_today(store, capsys):
    store.state_path.write_text('{"day_score": 999, "last_date": "2000-01-01"}', encoding="utf-8")
    assert run("stats") == 0
    out = capsys.readouterr().out
    assert "Today's Score: 0.00" in out
    assert store.score_history() == ["2000-01-01: 999.00"]


def test_report_and_log(store, capsys):
    store.scores_path.write_text("2026-01-01: 5.00\n2026-01-02: 7.00\n", encoding="utf-8")
    assert run("report", "--date", "2026-01-02") == 0
    out = capsys.readouterr().out
    assert "7.00" in out and "5.00" not in out
    store.add_log("one")
    store.add_log("two")
    assert run("log", "--limit", "1") == 0
    out = capsys.readouterr().out
    assert "two" in out and "one" not in out


def test_broken_tasks_file_gives_a_message(store, capsys):
    store.tasks_path.write_text("{ not json", encoding="utf-8")
    assert run("list") == 1
    assert "Could not read" in capsys.readouterr().out


def test_help_and_version(capsys):
    assert run() == 0
    assert "usage: pixi" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        run("--version")
    assert __version__ in capsys.readouterr().out


def test_legacy_console_encoding_does_not_crash(data_dir):
    (data_dir / "tasks.json").write_text(
        json.dumps([{"label": "[T] خرید نان", "type": "task", "uid": "u1", "children": []}]), encoding="utf-8"
    )
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    for command in ("list", "stats"):
        done = subprocess.run([sys.executable, "-m", "pixi_matrix", command], env=env, capture_output=True)
        assert done.returncode == 0, done.stderr.decode(errors="replace")

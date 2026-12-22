"""Drive the real app with Textual's test pilot."""

import asyncio
import json

from textual.widgets import Label

from pixi_matrix import tasks
from pixi_matrix.tui import MainApp


def drive(scenario):
    async def main():
        app = MainApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await scenario(app, pilot)

    asyncio.run(main())


def texts(listview):
    return [str(item.query_one(Label).render()) for item in listview.children]


def saved(store):
    return {tasks.display_name(t["label"]): t for t in tasks.walk(store.load_tasks())}


def one_task(store, name, quadrant="Q1"):
    task = tasks.new_node(name, "task")
    task.update(quadrant=quadrant, priority=1, uid="t1")
    folder = tasks.new_node("Work", "folder")
    folder["children"].append(task)
    store.save_tasks([folder])


def test_first_start_saves_the_sample_tasks(store):
    async def scenario(app, pilot):
        assert set(saved(store)) == {"Work", "Personal", "Complete report", "Team meeting", "Buy groceries"}
        assert texts(app.q1_list) == ["Complete report", "Team meeting"]
        assert all(not node.allow_expand for node in app.collect_all_task_nodes())
        assert all(child.is_expanded for child in app.main_tree.root.children)

    drive(scenario)


def test_every_quadrant_has_room_at_120x40(store):
    async def scenario(app, pilot):
        for listview in (app.q1_list, app.q2_list, app.q3_list, app.q4_list):
            assert listview.content_region.height >= 3
        assert app.query_one("#status").region.y < app.query_one("Footer").region.y

    drive(scenario)


def test_opening_on_a_new_day_keeps_the_history(store):
    store.logs_path.write_text(json.dumps([f"old {i}" for i in range(20)]), encoding="utf-8")
    store.state_path.write_text('{"day_score": 10, "last_date": "2000-01-01"}', encoding="utf-8")

    async def scenario(app, pilot):
        logs = store.load_logs()
        assert logs[:20] == [f"old {i}" for i in range(20)]
        assert "Day ended. Final score: 10.00" in logs[20]
        assert store.score_history() == ["2000-01-01: 10.00"]

    drive(scenario)


def test_square_brackets_in_names_are_kept(store):
    one_task(store, "Review [draft] and fix a [/] b")

    async def scenario(app, pilot):
        assert texts(app.q1_list) == ["Review [draft] and fix a [/] b"]
        app.save_tasks()
        assert "Review [draft] and fix a [/] b" in saved(store)

    drive(scenario)


def test_add_a_task_with_the_keyboard(store):
    async def scenario(app, pilot):
        await pilot.press("n")
        await pilot.press(*"walk", "enter")
        await pilot.pause()
        assert saved(store)["walk"]["quadrant"] is None

    drive(scenario)


def test_complete_from_the_matrix(store):
    one_task(store, "report")

    async def scenario(app, pilot):
        app.q1_list.focus()
        app.q1_list.index = 0
        await pilot.press("c")
        await pilot.press("2", "enter")
        await pilot.pause()
        assert app.day_score == 300
        assert saved(store)["report"]["completed"]
        assert store.load_state()["day_score"] == 300
        assert texts(app.q1_list) == []

    drive(scenario)


def test_zero_value_keeps_the_q1_task_open(store):
    one_task(store, "report")

    async def scenario(app, pilot):
        app.q1_list.focus()
        app.q1_list.index = 0
        await pilot.press("c", "0", "enter")
        await pilot.pause()
        assert app.day_score == 0
        assert not saved(store)["report"]["completed"]

    drive(scenario)


def test_reorder_with_arrow_keys(store):
    async def scenario(app, pilot):
        app.q1_list.focus()
        app.q1_list.index = 0
        await pilot.press("right")
        await pilot.pause()
        assert texts(app.q1_list) == ["Team meeting", "Complete report"]
        assert app.q1_list.index == 1
        assert saved(store)["Team meeting"]["priority"] == 1

    drive(scenario)


def test_change_quadrant_with_the_keyboard(store):
    one_task(store, "report")

    async def scenario(app, pilot):
        app.todo_list.focus()
        app.todo_list.index = 0
        await pilot.press("s", "2")
        await pilot.pause()
        assert saved(store)["report"]["quadrant"] == "Q2"
        assert texts(app.q2_list) == ["report"]

    drive(scenario)


def test_delete_acts_on_the_highlighted_item_not_the_last_selected(store):
    async def scenario(app, pilot):
        await pilot.press("down", "enter")  # select the Work folder in the tree
        app.q1_list.focus()
        app.q1_list.index = 1
        await pilot.press("d", "y")
        await pilot.pause()
        assert "Work" in saved(store)
        assert "Team meeting" not in saved(store)

    drive(scenario)


def test_new_task_goes_to_the_highlighted_folder(store):
    async def scenario(app, pilot):
        await pilot.press("down")  # highlight Work without pressing Enter
        await pilot.press("n")
        await pilot.press(*"walk", "enter")
        await pilot.pause()
        work = tasks.find_folder(store.load_tasks(), "Work")
        assert "[T] walk" in [child["label"] for child in work["children"]]

    drive(scenario)


def test_keys_do_nothing_when_no_list_or_tree_has_focus(store):
    async def scenario(app, pilot):
        app.set_focus(None)
        await pilot.press("d")
        await pilot.pause()
        assert app.screen is app.screen_stack[0]

    drive(scenario)

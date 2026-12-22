"""Command line interface. Run ``pixi --help`` for the list of commands."""

from __future__ import annotations

import argparse
import sys

from . import __version__, scoring, tasks
from .storage import DataError, Store

EXAMPLES = """
Examples:
    pixi add "Write report" --folder Work
    pixi list --inbox
    pixi move 3f2a9c1e Q1
    pixi complete 3f2a9c1e --value 2.5
    pixi delete 3f2a9c1e
    pixi stats
    pixi report
    pixi log --limit 20
    pixi gui

A task ID can be shortened to any prefix that matches only one task.
"""


def fail(message: str) -> int:
    print(f"❌ {message}")
    return 1


def cmd_add(store: Store, args) -> int:
    name = args.task.strip()
    if not name:
        return fail("Task name is empty")
    items = store.load_tasks()
    if args.folder:
        target = tasks.find_folder(items, args.folder)
        if target is None:
            return fail(f"Folder '{args.folder}' not found")
    else:
        target = tasks.inbox_folder(items)
    node = tasks.new_node(name, "task")
    target.setdefault("children", []).append(node)
    store.save_tasks(items)
    store.add_log(f"Added task '{name}' under '{target.get('label', 'folder')}'")
    print(f"✅ Task '{name}' added to {tasks.display_name(target.get('label', 'folder'))}")
    print(f"   UID: {node['uid']}")
    return 0


def cmd_list(store: Store, args) -> int:
    rows = list(tasks.walk(store.load_tasks()))
    if args.inbox:
        rows = [
            t for t in rows
            if not tasks.is_folder(t) and not t.get("completed") and not t.get("quadrant")
        ]
    if not rows:
        print("📭 No tasks found")
        return 0

    print("\n" + "=" * 92)
    print(f"{'Status':<8} {'UID':<36} {'Task':<35} {'Quadrant':<10}")
    print("=" * 92)
    for item in rows:
        if tasks.is_folder(item):
            status = "📁"
        else:
            status = "[✓]" if item.get("completed") else "[ ]"
        label = item.get("label", "Unknown")[:33]
        print(f"{status:<8} {item.get('uid', 'no-uid'):<36} {label:<35} {item.get('quadrant') or '-':<10}")
    print("=" * 92)
    return 0


def cmd_complete(store: Store, args) -> int:
    items = store.load_tasks()
    task, _ = tasks.find_by_id(items, args.task_id)
    if tasks.is_folder(task):
        return fail("That is a folder, not a task")
    if task.get("completed"):
        print("⚠️ Task already completed")
        return 1
    quadrant = task.get("quadrant")
    if quadrant not in scoring.QUADRANTS:
        return fail(f"Task has no quadrant. Use 'pixi move {args.task_id} Q1' first")
    try:
        points = scoring.score(quadrant, args.value, tasks.pending_counts(items))
    except ValueError as exc:
        return fail(str(exc))

    total = store.add_score(points)
    task.update(completed=True, quadrant=None, priority=0)
    store.save_tasks(items)
    store.add_log(f"Completed task '{task.get('label')}' in {quadrant}, added {points:.2f} to score")

    print("✅ Task completed!")
    print(f"   Added score: {points:.2f}")
    print(f"   Daily score: {total:.2f}")
    return 0


def cmd_move(store: Store, args) -> int:
    quadrant = args.quadrant.upper()
    if quadrant not in scoring.QUADRANTS:
        return fail("Invalid quadrant. Use Q1, Q2, Q3, or Q4")
    items = store.load_tasks()
    task, _ = tasks.find_by_id(items, args.task_id)
    if tasks.is_folder(task):
        return fail("Folders cannot go into the matrix, only tasks")

    old = task.get("quadrant")
    task["quadrant"] = None  # so it does not count towards the priority it gets
    task["priority"] = tasks.next_priority(items, quadrant)
    task["quadrant"] = quadrant
    task["completed"] = False
    store.save_tasks(items)
    store.add_log(f"Moved task '{task.get('label')}' from {old or 'None'} to {quadrant}")
    print(f"✅ Task moved to {quadrant}")
    return 0


def cmd_delete(store: Store, args) -> int:
    items = store.load_tasks()
    task, siblings = tasks.find_by_id(items, args.task_id)
    name = task.get("label")
    siblings.remove(task)
    store.save_tasks(items)
    store.add_log(f"Deleted task '{name}'")
    print(f"✅ Task '{name}' deleted")
    return 0


def cmd_report(store: Store, args) -> int:
    store.roll_over_day()
    lines = store.score_history()
    if args.date:
        lines = [line for line in lines if args.date in line]
    if not lines:
        print("📭 No reports found")
        return 0
    print("\n" + "=" * 40)
    print("Daily Scores Report")
    print("=" * 40)
    for line in lines[-30:]:
        print(line)
    print("=" * 40)
    return 0


def cmd_log(store: Store, args) -> int:
    logs = store.load_logs()
    if not logs:
        print("📭 No logs found")
        return 0
    limit = args.limit if args.limit > 0 else 30
    print("\n" + "=" * 80)
    print(f"Activity Logs (last {limit})")
    print("=" * 80)
    for entry in logs[-limit:]:
        print(entry)
    print("=" * 80)
    return 0


def cmd_stats(store: Store, args) -> int:
    items = store.load_tasks()
    rows = [t for t in tasks.walk(items) if not tasks.is_folder(t)]
    completed = sum(1 for t in rows if t.get("completed"))
    inbox = sum(1 for t in rows if not t.get("completed") and not t.get("quadrant"))
    counts = tasks.pending_counts(items)
    state, _ = store.roll_over_day()

    print("\n" + "=" * 50)
    print("📊 Eisenhower Matrix Statistics")
    print("=" * 50)
    print(f"🔴 Q1 (Important & Urgent):         {counts['Q1']} tasks")
    print(f"🟡 Q2 (Important & Not Urgent):     {counts['Q2']} tasks")
    print(f"🟠 Q3 (Not Important & Urgent):     {counts['Q3']} tasks")
    print(f"⚪ Q4 (Not Important & Not Urgent): {counts['Q4']} tasks")
    print(f"📥 Inbox (No quadrant):             {inbox} tasks")
    print(f"✅ Completed:                       {completed} tasks")
    print("-" * 50)
    print(f"⭐ Today's Score: {state['day_score']:.2f}")
    print("=" * 50)
    return 0


def cmd_gui(store: Store, args) -> int:
    from .tui import run

    return run(store)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pixi",
        description="Eisenhower Matrix task manager (CLI and TUI)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=EXAMPLES,
    )
    parser.add_argument("--version", action="version", version=f"pixi {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="command")

    p = sub.add_parser("add", help="Add a new task (to Inbox unless --folder is given)")
    p.add_argument("task", help="Task name")
    p.add_argument("--folder", "-f", help="Existing folder, matched by exact name")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("list", help="List all tasks")
    p.add_argument("--inbox", "-i", action="store_true", help="Only open tasks without a quadrant")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("complete", help="Complete a task and score it")
    p.add_argument("task_id", help="Task UID or a unique prefix")
    p.add_argument("--value", "-v", type=float, default=1.0, help="Size of the task (default: 1)")
    p.set_defaults(func=cmd_complete)

    p = sub.add_parser("move", help="Move a task to a quadrant")
    p.add_argument("task_id", help="Task UID or a unique prefix")
    p.add_argument("quadrant", help="Q1, Q2, Q3 or Q4")
    p.set_defaults(func=cmd_move)

    p = sub.add_parser("delete", help="Delete a task or folder")
    p.add_argument("task_id", help="UID or a unique prefix")
    p.set_defaults(func=cmd_delete)

    p = sub.add_parser("report", help="Show daily scores")
    p.add_argument("--date", "-d", help="Filter by date (YYYY-MM-DD)")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("log", help="Show activity log")
    p.add_argument("--limit", "-n", type=int, default=30, help="Number of entries (default: 30)")
    p.set_defaults(func=cmd_log)

    p = sub.add_parser("stats", help="Show matrix statistics")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("gui", help="Open the terminal UI")
    p.set_defaults(func=cmd_gui)
    return parser


def main(argv=None) -> int:
    # A redirected Windows console uses a legacy code page that has no emoji.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    try:
        return args.func(Store(), args)
    except (DataError, LookupError) as exc:
        return fail(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())

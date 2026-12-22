"""Helpers for the task tree stored in tasks.json."""

from __future__ import annotations

import uuid

from .scoring import QUADRANTS

INBOX = "Inbox"


def walk(items: list):
    """Yield every folder and task, depth first."""
    for item in items:
        yield item
        yield from walk(item.get("children", []))


def is_folder(item: dict) -> bool:
    return item.get("type") == "folder"


def display_name(label: str) -> str:
    for prefix in ("[F] ", "[T] "):
        if label.startswith(prefix):
            return label[len(prefix):]
    return label


def new_node(name: str, kind: str) -> dict:
    node = {
        "label": f"[{'F' if kind == 'folder' else 'T'}] {name}",
        "type": kind,
        "quadrant": None,
        "priority": 0,
        "uid": str(uuid.uuid4()),
        "completed": False,
        "children": [],
    }
    return node


def find_folder(items: list, name: str):
    """Find a folder by its exact name, ignoring case."""
    wanted = display_name(name.strip()).casefold()
    for item in walk(items):
        if is_folder(item) and display_name(item.get("label", "")).casefold() == wanted:
            return item
    return None


def inbox_folder(items: list) -> dict:
    folder = find_folder(items, INBOX)
    if folder is None:
        folder = new_node(INBOX, "folder")
        items.append(folder)
    return folder


def find_by_id(items: list, task_id: str):
    """Return ``(item, siblings)`` for a full UID or an unambiguous prefix of one."""
    matches = []

    def search(siblings: list) -> None:
        for item in siblings:
            uid = item.get("uid", "")
            if uid == task_id:
                matches.insert(0, (item, siblings))
            elif task_id and uid.startswith(task_id):
                matches.append((item, siblings))
            search(item.get("children", []))

    search(items)
    if matches and (matches[0][0].get("uid") == task_id or len(matches) == 1):
        return matches[0]
    if matches:
        raise LookupError(f"'{task_id}' matches {len(matches)} items. Use more characters of the UID.")
    raise LookupError(f"No task with ID '{task_id}'")


def pending_counts(items: list) -> dict:
    counts = dict.fromkeys(QUADRANTS, 0)
    for item in walk(items):
        if not is_folder(item) and not item.get("completed") and item.get("quadrant") in counts:
            counts[item["quadrant"]] += 1
    return counts


def next_priority(items: list, quadrant: str) -> int:
    return 1 + max(
        (
            item.get("priority", 0)
            for item in walk(items)
            if item.get("quadrant") == quadrant and not item.get("completed")
        ),
        default=0,
    )

"""Terminal UI: task tree, Eisenhower Matrix, todo list and daily score."""

from __future__ import annotations

import uuid
from datetime import datetime

from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    Digits,
    Footer,
    Header,
    Input,
    Label,
    ListItem,
    ListView,
    TabbedContent,
    TabPane,
    Tree,
)

from . import scoring, tasks
from .storage import DataError, Store

QUADRANT_NAMES = {
    "Q1": "Important & Urgent",
    "Q2": "Important & Not Urgent",
    "Q3": "Not Important & Urgent",
    "Q4": "Not Important & Not Urgent",
}

# Task and folder names are user text. They are always shown as plain text
# (Text objects or markup=False), so "[draft]" is not read as a style tag.


class NameDialog(ModalScreen):
    """Ask for a name. Dismisses with the text, or None on Escape."""

    def __init__(self, prompt: str, initial: str = "") -> None:
        super().__init__()
        self._prompt = prompt
        self._initial = initial

    def compose(self) -> ComposeResult:
        yield Label(self._prompt, markup=False)
        yield Input(self._initial, placeholder="Enter name...", id="name")
        yield Label("Press Enter to confirm, Esc to cancel")

    def on_mount(self) -> None:
        self.query_one(Input).focus()

    def on_input_submitted(self, event) -> None:
        if event.value.strip():
            self.dismiss(event.value.strip())

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.dismiss(None)


class ConfirmDialog(ModalScreen):
    def __init__(self, question: str) -> None:
        super().__init__()
        self._question = question

    def compose(self) -> ComposeResult:
        yield Label(self._question, markup=False)
        yield Label("Press y to confirm, n to cancel")

    def on_key(self, event) -> None:
        self.dismiss(event.key == "y")


class ValueDialog(ModalScreen):
    """Ask for a task's value. Dismisses with a float, or None on cancel."""

    CSS = """
    ValueDialog { background: $surface; padding: 1 2; }
    ValueDialog Input { margin: 1 0; }
    """

    def __init__(self, prompt: str) -> None:
        super().__init__()
        self._prompt = prompt

    def compose(self) -> ComposeResult:
        yield Label(self._prompt, markup=False)
        yield Input(placeholder="Enter a number (decimal allowed)", id="value")
        yield Label("Press Enter to confirm, Esc to cancel")

    def on_mount(self) -> None:
        self.query_one(Input).focus()

    def on_input_submitted(self, event) -> None:
        text = event.value.strip()
        if not text:
            self.dismiss(None)
            return
        try:
            value = float(text)
        except ValueError:
            value = float("nan")  # rejected with a message by the score rules
        self.dismiss(value)

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.dismiss(None)


class QuadrantDialog(ModalScreen):
    """Pick a quadrant. Dismisses with "Q1".."Q4", "remove", or None on cancel."""

    CSS = """
    QuadrantDialog { background: $surface; padding: 0 2; }
    QuadrantDialog Button { margin: 1 0 0 0; width: 50; }
    """

    def __init__(self, title: str, hint: str, allow_remove: bool = False) -> None:
        super().__init__()
        self._title = title
        self._hint = hint
        self._allow_remove = allow_remove

    def compose(self) -> ComposeResult:
        yield Label(self._title, markup=False)
        yield Label(self._hint, markup=False)
        for number, (quadrant, name) in enumerate(QUADRANT_NAMES.items(), 1):
            yield Button(f"{number}. {quadrant}: {name}", id=quadrant.lower(), variant="primary")
        if self._allow_remove:
            yield Button("0. Remove from matrix", id="remove")
        yield Button("Cancel", id="cancel")

    def on_key(self, event) -> None:
        if event.key in ("1", "2", "3", "4"):
            self.dismiss(f"Q{event.key}")
        elif event.key == "0" and self._allow_remove:
            self.dismiss("remove")
        elif event.key == "escape":
            self.dismiss(None)

    def on_button_pressed(self, event) -> None:
        if event.button.id == "cancel":
            self.dismiss(None)
        elif event.button.id == "remove":
            self.dismiss("remove")
        else:
            self.dismiss(event.button.id.upper())


class MainApp(App):
    TITLE = "Pixi"
    SUB_TITLE = "Eisenhower Matrix"

    CSS = """
    Screen { layout: vertical; }
    TabbedContent { height: 1fr; }
    #tree-panel { border: solid $primary; margin: 0 1; padding: 0 1; }
    #matrix-panel { border: solid $secondary; margin: 0 1; padding: 0 1; }
    #todo-panel { border: solid $success; margin: 0 1; padding: 0 1; }
    Tree { height: 1fr; border: none; }
    #search-box { margin: 0 0 1 0; }
    #status { height: 1; background: $surface; padding: 0 1; }
    .quadrant { height: 1fr; border: solid $panel; padding: 0 1; }
    .q1 { border: solid $error; }
    .q2 { border: solid $warning; }
    .q3 { border: solid $success; }
    .q4 { border: solid $primary; }
    .task-list { height: 1fr; }
    ListItem { padding: 0 1; }
    ListItem:focus { background: $primary 30%; }
    Digits { width: auto; text-align: center; color: $text; }
    """

    BINDINGS = [
        ("n", "add_task", "New task"),
        ("f", "add_folder", "Folder"),
        ("r", "rename", "Rename"),
        ("d", "delete", "Delete"),
        ("c", "complete_task", "Complete"),
        ("s", "change_quadrant", "Quadrant"),
        ("left", "move_left", "Up"),
        ("right", "move_right", "Down"),
        ("e", "expand_all", "Expand"),
        ("w", "collapse_all", "Collapse"),
        ("q", "quit", "Quit"),
    ]

    def __init__(self, store: Store | None = None) -> None:
        super().__init__()
        self.store = store or Store()
        self.day_score = 0.0

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent():
            with TabPane("Dashboard", id="dashboard"):
                with Horizontal():
                    with Vertical(id="tree-panel"):
                        yield Input(placeholder="Search tasks...", id="search-box")
                        self.main_tree = Tree("My Tasks")
                        yield self.main_tree
                        self.score_digits = Digits("0.00")
                        yield self.score_digits

                    with Vertical(id="matrix-panel"):
                        yield Label("Matrix (←/→ reorder, s quadrant)")
                        lists = []
                        for quadrant, name in QUADRANT_NAMES.items():
                            with Vertical(classes=f"quadrant {quadrant.lower()}"):
                                yield Label(f"{quadrant}: {name}")
                                lists.append(ListView(classes="task-list"))
                                yield lists[-1]
                        self.q1_list, self.q2_list, self.q3_list, self.q4_list = lists

                    with Vertical(id="todo-panel"):
                        yield Label("Todo List (c to complete)")
                        self.todo_list = ListView(classes="task-list")
                        yield self.todo_list
                        self.clock_digits = Digits("")
                        yield self.clock_digits

            with TabPane("Reports", id="reports"):
                self.report_list = ListView()
                yield self.report_list

            with TabPane("Logs", id="logs"):
                self.log_list = ListView()
                yield self.log_list

        yield Label("Status: Ready", id="status", markup=False)
        yield Footer()

    def on_mount(self) -> None:
        if self.store.tasks_path.exists():
            self.load_tasks()
        else:
            self.create_default_tasks()
            self.save_tasks()
        self.main_tree.root.expand_all()
        self.main_tree.focus()
        self.check_and_reset_day()
        self.refresh_matrix()
        self.refresh_todo_list()
        self.update_status(f"Daily score: {self.day_score:.2f}")
        self.update_clock()
        self.set_interval(1, self.update_clock)
        self.refresh_report_panel()
        self.add_log("Application started")

    # Clock, score, log and reports

    def update_clock(self) -> None:
        self.clock_digits.update(f"{datetime.now():%H:%M:%S}")

    def check_and_reset_day(self) -> None:
        state, archived = self.store.roll_over_day()
        self.day_score = state["day_score"]
        self.update_score_display()
        if archived:
            self.add_log(f"Day ended. Final score: {archived[1]:.2f}. Reset to 0.")
            self.update_status("New day! Daily score reset to 0.00")
            self.refresh_report_panel()

    def update_score_display(self) -> None:
        self.score_digits.update(f"{self.day_score:.2f}")

    def add_log(self, message: str) -> None:
        self.store.add_log(message)
        self.refresh_log_panel()

    def refresh_log_panel(self) -> None:
        entries = self.store.load_logs()[-100:]
        self.log_list.clear()
        for entry in entries or ["No logs yet."]:
            self.log_list.append(ListItem(Label(entry, markup=False)))

    def refresh_report_panel(self) -> None:
        lines = self.store.score_history()
        self.report_list.clear()
        for line in lines or ["No reports yet."]:
            self.report_list.append(ListItem(Label(line, markup=False)))

    def update_status(self, message: str) -> None:
        self.query_one("#status", Label).update(message)

    # Task tree

    def load_tasks(self) -> None:
        def build(parent, items):
            for item in items:
                data = {key: value for key, value in item.items() if key != "children"}
                children = item.get("children", [])
                label = Text(item.get("label", ""))
                if tasks.is_folder(data) or children:
                    node = parent.add(label, data=data, expand=True)
                else:
                    node = parent.add_leaf(label, data=data)
                build(node, children)

        build(self.main_tree.root, self.store.load_tasks())

    def save_tasks(self) -> None:
        def serialize(node):
            return [
                {
                    "label": str(child.label),
                    "type": child.data.get("type"),
                    "quadrant": child.data.get("quadrant"),
                    "priority": child.data.get("priority", 0),
                    "uid": child.data.get("uid"),
                    "completed": child.data.get("completed", False),
                    "children": serialize(child),
                }
                for child in node.children
            ]

        self.store.save_tasks(serialize(self.main_tree.root))

    def create_default_tasks(self) -> None:
        def add(parent, name, kind, quadrant=None, priority=0):
            data = tasks.new_node(name, kind)
            del data["children"]
            data.update(quadrant=quadrant, priority=priority)
            label = Text(data.pop("label"))
            if kind == "folder":
                return parent.add(label, data=data, expand=True)
            return parent.add_leaf(label, data=data)

        work = add(self.main_tree.root, "Work", "folder")
        personal = add(self.main_tree.root, "Personal", "folder")
        add(work, "Complete report", "task", "Q1", 1)
        add(work, "Team meeting", "task", "Q1", 2)
        add(personal, "Buy groceries", "task", "Q2", 1)

    def get_node_text(self, node) -> str:
        return tasks.display_name(str(node.label))

    def collect_all_task_nodes(self) -> list:
        found = []

        def collect(node):
            for child in node.children:
                if child.data and child.data.get("type") == "task":
                    found.append(child)
                collect(child)

        collect(self.main_tree.root)
        return found

    def count_pending_by_quadrant(self) -> dict:
        counts = dict.fromkeys(scoring.QUADRANTS, 0)
        for node in self.collect_all_task_nodes():
            if not node.data.get("completed") and node.data.get("quadrant") in counts:
                counts[node.data["quadrant"]] += 1
        return counts

    # Matrix and todo list

    def open_matrix_nodes(self) -> list:
        nodes = [
            node
            for node in self.collect_all_task_nodes()
            if not node.data.get("completed") and node.data.get("quadrant") in scoring.QUADRANTS
        ]
        return sorted(nodes, key=lambda n: (n.data["quadrant"], n.data.get("priority", 0)))

    def refresh_matrix(self) -> None:
        lists = dict(zip(scoring.QUADRANTS, (self.q1_list, self.q2_list, self.q3_list, self.q4_list)))
        for listview in lists.values():
            listview.clear()
        for node in self.open_matrix_nodes():
            item = ListItem(Label(self.get_node_text(node), markup=False))
            item.task_node = node
            lists[node.data["quadrant"]].append(item)

    def refresh_todo_list(self) -> None:
        self.todo_list.clear()
        for node in self.open_matrix_nodes():
            text = f"[{node.data['quadrant']}-{node.data.get('priority', 0)}] {self.get_node_text(node)}"
            item = ListItem(Label(text, markup=False))
            item.task_node = node
            self.todo_list.append(item)

    def save_and_refresh(self) -> None:
        self.save_tasks()
        self.refresh_matrix()
        self.refresh_todo_list()

    def get_focused_listview(self):
        for listview in (self.q1_list, self.q2_list, self.q3_list, self.q4_list, self.todo_list):
            if listview.has_focus:
                return listview
        return None

    def target_node(self):
        """What a key press acts on: the highlighted item of the focused list or of the tree."""
        listview = self.get_focused_listview()
        if listview is not None:
            return getattr(listview.highlighted_child, "task_node", None)
        if self.main_tree.has_focus:
            return self.main_tree.cursor_node
        return None

    def target_task(self):
        node = self.target_node()
        if node is not None and node.data and node.data.get("type") == "task":
            return node
        return None

    def target_folder(self):
        """Where n and f create items: the highlighted folder, or the one holding the highlighted task."""
        node = self.main_tree.cursor_node or self.main_tree.root
        while node is not self.main_tree.root and node.data.get("type") != "folder":
            node = node.parent
        return node

    def assign_quadrant(self, node, quadrant: str) -> None:
        node.data["quadrant"] = None  # so it does not count towards its own priority
        priorities = [
            n.data.get("priority", 0)
            for n in self.collect_all_task_nodes()
            if n.data.get("quadrant") == quadrant and not n.data.get("completed")
        ]
        node.data.update(quadrant=quadrant, completed=False, priority=max(priorities, default=0) + 1)
        self.save_and_refresh()

    # Reorder with the arrow keys

    def action_move_left(self) -> None:
        self._move(-1)

    def action_move_right(self) -> None:
        self._move(1)

    def _move(self, step: int) -> None:
        listview = self.get_focused_listview()
        if listview is not None and listview.index is not None:
            target = listview.index + step
            if 0 <= target < len(listview.children):
                if listview is not self.todo_list:
                    self._swap_items(listview, listview.index, target)
                return
        node = self.main_tree.cursor_node
        if self.main_tree.has_focus and node and node.data and node.data.get("type") == "folder":
            if step > 0:
                node.expand()
            else:
                node.collapse()

    def _swap_items(self, listview, index: int, target: int) -> None:
        nodes = [item.task_node for item in listview.children]
        nodes[index], nodes[target] = nodes[target], nodes[index]
        for priority, node in enumerate(nodes, 1):
            node.data["priority"] = priority
        quadrant = nodes[target].data["quadrant"]
        self.save_and_refresh()
        listview.focus()
        # The list is rebuilt asynchronously, so restore the highlight afterwards.
        self.call_after_refresh(setattr, listview, "index", target)
        self.update_status("Priority updated")
        self.add_log(f"Reordered tasks in {quadrant}")

    # Search

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search-box":
            self.apply_search(event.value.strip())

    def apply_search(self, query: str) -> None:
        if not query:
            return
        query = query.lower()
        for node in self.collect_all_task_nodes():
            if query in self.get_node_text(node).lower():
                parent = node.parent
                while parent:
                    parent.expand()
                    parent = parent.parent

    # Quadrants and completion

    def action_change_quadrant(self) -> None:
        node = self.target_task()
        if not node:
            self.update_status("No task selected. Highlight a task in the tree, matrix or todo list.")
            return
        name = self.get_node_text(node)
        current = node.data.get("quadrant")
        completed = node.data.get("completed", False)
        if completed:
            hint = "Task is completed. Select a quadrant to reactivate it."
        else:
            hint = f"Current quadrant: {current or 'None'}"

        def apply(choice):
            if choice is None:
                self.update_status("Cancelled")
            elif choice == "remove":
                node.data.update(quadrant=None, priority=0)
                self.save_and_refresh()
                self.update_status(f"Task '{name}' removed from matrix")
                self.add_log(f"Removed task '{name}' from matrix")
            else:
                self.assign_quadrant(node, choice)
                self.update_status(f"Task '{name}' moved to {choice}")
                self.add_log(f"Task '{name}' moved to {choice}")

        dialog = QuadrantDialog(f"Task: {name}", hint, allow_remove=bool(current) and not completed)
        self.push_screen(dialog, apply)

    def prompt_quadrant(self, node) -> None:
        name = self.get_node_text(node)

        def apply(choice):
            if choice:
                self.assign_quadrant(node, choice)
                self.update_status(f"Task '{name}' added to {choice}")
                self.add_log(f"Task '{name}' assigned to {choice}")

        self.push_screen(QuadrantDialog(f"Task: {name}", "Select Quadrant (1-4):"), apply)

    def action_complete_task(self) -> None:
        self.check_and_reset_day()
        node = self.target_task()
        if not node:
            self.update_status("No task selected. Highlight a task in the matrix or todo list.")
            return
        if node.data.get("completed"):
            self.update_status("Task already completed.")
            return
        name = self.get_node_text(node)
        quadrant = node.data.get("quadrant")
        if quadrant not in scoring.QUADRANTS:
            self.update_status("Task is not in any quadrant. Please assign a quadrant first (using 's').")
            return
        pending = self.count_pending_by_quadrant()

        def finish(value):
            try:
                points = scoring.score(quadrant, value, pending)
            except ValueError as exc:
                self.update_status(f"{exc}. Task not completed.")
                return
            self.day_score = self.store.add_score(points)
            self.update_score_display()
            node.data.update(completed=True, quadrant=None, priority=0)
            self.save_and_refresh()
            self.update_status(
                f"Task '{name}' completed. Added {points:.2f} to daily score. New score: {self.day_score:.2f}"
            )
            self.add_log(
                f"Completed task '{name}' in {quadrant}, added {points:.2f} to score. Total: {self.day_score:.2f}"
            )

        if quadrant == "Q3":
            finish(0.0)
            return

        base = scoring.effective_base(quadrant, pending)
        formula = f"{base:.2f} / value" if quadrant == "Q1" else f"value × {base:.2f}"

        def on_value(value):
            if value is None:
                self.update_status("Cancelled. Task not completed.")
            else:
                finish(value)

        self.push_screen(ValueDialog(f"Enter value for {quadrant} task '{name}' (Score = {formula}):"), on_value)

    # Tree actions

    def action_add_task(self) -> None:
        folder = self.target_folder()

        def add(name):
            if not name:
                return
            data = tasks.new_node(name, "task")
            del data["children"]
            data["priority"] = 1 + max(
                (n.data.get("priority", 0) for n in self.collect_all_task_nodes()), default=0
            )
            folder.add_leaf(Text(data.pop("label")), data=data)
            folder.expand()
            self.save_and_refresh()
            self.update_status(f"Task '{name}' added")
            self.add_log(f"Added task '{name}' under '{self.get_node_text(folder)}'")

        self.push_screen(NameDialog("Task name:"), add)

    def action_add_folder(self) -> None:
        folder = self.target_folder()

        def add(name):
            if not name:
                return
            data = {"type": "folder", "uid": str(uuid.uuid4())}
            folder.add(Text(f"[F] {name}"), data=data, expand=True)
            folder.expand()
            self.save_tasks()
            self.update_status(f"Folder '{name}' added")
            self.add_log(f"Added folder '{name}' under '{self.get_node_text(folder)}'")

        self.push_screen(NameDialog("Folder name:"), add)

    def action_rename(self) -> None:
        node = self.target_node()
        if node is None or node is self.main_tree.root:
            self.update_status("Select an item to rename")
            return
        old_name = self.get_node_text(node)
        prefix = "[F]" if node.data.get("type") == "folder" else "[T]"

        def rename(new_name):
            if new_name and new_name != old_name:
                node.label = Text(f"{prefix} {new_name}")
                self.save_and_refresh()
                self.update_status(f"Renamed to '{new_name}'")
                self.add_log(f"Renamed '{old_name}' to '{new_name}'")

        self.push_screen(NameDialog("New name:", old_name), rename)

    def action_delete(self) -> None:
        node = self.target_node()
        if node is None or node is self.main_tree.root:
            self.update_status("Highlight a task or folder to delete")
            return
        name = self.get_node_text(node)
        question = f"Delete '{name}'?"
        if node.data.get("type") == "folder":
            question = f"Delete folder '{name}' and everything in it?"

        def delete(confirmed):
            if confirmed:
                node.remove()
                self.save_and_refresh()
                self.update_status(f"Deleted '{name}'")
                self.add_log(f"Deleted '{name}'")

        self.push_screen(ConfirmDialog(question), delete)

    def action_expand_all(self) -> None:
        self.main_tree.root.expand_all()
        self.update_status("Expanded all")
        self.add_log("Expanded all nodes")

    def action_collapse_all(self) -> None:
        for child in self.main_tree.root.children:
            child.collapse_all()
        self.update_status("Collapsed all")
        self.add_log("Collapsed all nodes")

    def on_tree_node_selected(self, event) -> None:
        node = event.node
        kind = "folder" if node == self.main_tree.root or (node.data or {}).get("type") == "folder" else "task"
        self.update_status(f"Selected: {self.get_node_text(node)} ({kind})")
        data = node.data or {}
        if data.get("type") == "task" and not data.get("quadrant") and not data.get("completed"):
            self.prompt_quadrant(node)

    def action_quit(self) -> None:
        self.save_tasks()
        self.add_log("Application closed")
        self.exit()


def run(store: Store | None = None) -> int:
    store = store or Store()
    try:
        store.load_tasks()
    except DataError as exc:
        print(f"❌ {exc}")
        return 1
    MainApp(store).run()
    return 0

"""Where Pixi keeps its data, and how it reads and writes it.

All files are UTF-8. JSON files are replaced atomically, so closing the
program in the middle of a save cannot leave a half-written file behind.
"""

from __future__ import annotations

import json
import math
import os
import sys
from datetime import date, datetime
from pathlib import Path

MAX_LOG_ENTRIES = 500


class DataError(Exception):
    """A data file exists but cannot be read."""


def legacy_data_dir() -> Path:
    """The folder next to the code, where Pixi 1.0 stored its files."""
    return Path(__file__).resolve().parent.parent


def user_data_dir(platform: str = sys.platform) -> Path:
    home = Path.home()
    if platform == "win32":
        base = os.environ.get("APPDATA") or home / "AppData" / "Roaming"
    elif platform == "darwin":
        base = home / "Library" / "Application Support"
    else:
        base = os.environ.get("XDG_DATA_HOME") or home / ".local" / "share"
    return Path(base) / "pixi"


def data_dir() -> Path:
    """PIXI_DATA_DIR, else an existing 1.0 data folder, else the user data folder."""
    override = os.environ.get("PIXI_DATA_DIR")
    if override:
        return Path(override)
    legacy = legacy_data_dir()
    if (legacy / "tasks.json").is_file():
        return legacy
    return user_data_dir()


def write_json(path: Path, data: object) -> None:
    path = Path(os.path.realpath(path))  # write through symlinks
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def read_json(path: Path, default):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return default
    except (OSError, ValueError) as exc:
        raise DataError(f"Could not read {path}: {exc}") from exc
    if not isinstance(data, type(default)):
        raise DataError(f"Unexpected content in {path}")
    return data


class Store:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else data_dir()
        self.tasks_path = self.root / "tasks.json"
        self.state_path = self.root / "daily_state.json"
        self.logs_path = self.root / "logs.json"
        self.scores_path = self.root / "daily_scores.log"

    def _read_or_set_aside(self, path: Path, default):
        """For non-essential files: keep a .bak copy of a broken file and start over."""
        try:
            return read_json(path, default)
        except DataError:
            os.replace(path, path.with_name(path.name + ".bak"))
            return default

    # Tasks. A broken tasks.json is never overwritten: the error is reported instead.
    def load_tasks(self) -> list:
        return read_json(self.tasks_path, [])

    def save_tasks(self, tasks: list) -> None:
        write_json(self.tasks_path, tasks)

    # Daily score
    def load_state(self) -> dict:
        state = self._read_or_set_aside(self.state_path, {})
        try:
            day_score = float(state.get("day_score", 0.0))
        except (TypeError, ValueError):
            day_score = 0.0
        if not math.isfinite(day_score):
            day_score = 0.0
        return {"day_score": day_score, "last_date": state.get("last_date")}

    def roll_over_day(self, today: date | None = None):
        """Archive the previous day's score once the date has changed.

        Returns ``(state, archived)``; ``archived`` is ``(date, score)`` or None.
        """
        today = today or date.today()
        state = self.load_state()
        try:
            last = date.fromisoformat(str(state["last_date"])[:10])
        except ValueError:
            last = None
        if last is not None and last >= today:
            return state, None
        archived = None
        if last is not None:
            archived = (last, state["day_score"])
            self.root.mkdir(parents=True, exist_ok=True)
            with open(self.scores_path, "a", encoding="utf-8") as f:
                f.write(f"{last.isoformat()}: {state['day_score']:.2f}\n")
            state["day_score"] = 0.0
        state["last_date"] = today.isoformat()
        write_json(self.state_path, state)
        return state, archived

    def add_score(self, points: float) -> float:
        state, _ = self.roll_over_day()
        state["day_score"] += points
        write_json(self.state_path, state)
        return state["day_score"]

    def score_history(self) -> list:
        try:
            with open(self.scores_path, encoding="utf-8") as f:
                return [line.strip() for line in f if line.strip()]
        except FileNotFoundError:
            return []

    # Activity log
    def load_logs(self) -> list:
        return self._read_or_set_aside(self.logs_path, [])

    def add_log(self, message: str) -> None:
        logs = self.load_logs()
        logs.append(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}")
        write_json(self.logs_path, logs[-MAX_LOG_ENTRIES:])

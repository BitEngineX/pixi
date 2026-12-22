# Changelog

## 1.1.0 - 2026-12-22

### Fixed
- `pixi gui` works after a normal `pip install`. The terminal UI was missing from the package.
- `pixi add` works on a fresh install. Tasks go to an `Inbox` folder, created if needed.
- `d` and `r` act on the highlighted item. Before, `d` could offer to delete a folder selected earlier.
- Opening the UI on a new day no longer replaces the activity log with one entry.
- Task names with square brackets are kept. Before, `[draft]` disappeared and `[/]` crashed the UI.
- `--folder` needs the exact folder name (any letter case). Before, part of a name matched.
- `list --inbox` no longer shows completed tasks.
- `list` shows full IDs, and a unique prefix works as an ID.
- `stats` no longer shows an earlier day's score as today's.
- `move` refuses folders.
- Negative and `nan` values are rejected, and so is `0` for Q1. Before, `0` counted as `1`.
- Printing no longer crashes when output uses a legacy Windows encoding.
- The status line is no longer hidden behind the footer.
- At 40 terminal lines every quadrant has room for its tasks, not just one.
- Sample tasks are saved on first start, folders open on start, and tasks have no folder arrow.

### Changed
- Data lives in the user data folder instead of next to the code. An existing `tasks.json` next to the code is still used.
- Files are written atomically in UTF-8.
- The code is now the `pixi_matrix` package. `python main.py` and `python pixi.py` are replaced by
  `pixi gui` and `python -m pixi_matrix`. If you installed with `pip install -e .`, run it again.

### Added
- `pixi --version`, and `pixi-matrix` as a second command name.
- Tests, run in CI on Linux, Windows and macOS.

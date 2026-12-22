# Pixi

An Eisenhower Matrix task manager for the terminal, with a daily score. It has a full-screen interface built with [Textual](https://textual.textualize.io/) and a command line for quick capture and scripts.

[![CI](https://github.com/BitEngineX/pixi/actions/workflows/ci.yml/badge.svg)](https://github.com/BitEngineX/pixi/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

English | [فارسی](docs/tutorial-fa.md)

![Pixi dashboard: task tree, the four quadrants and the todo list](docs/images/screenshot-dashboard.png)

## How it works

Every task goes into one of four quadrants by importance and urgency. When you complete a task, Pixi asks for a `value`: how big the task was. The points depend on the quadrant:

| Quadrant | Meaning | Points | With value 2 |
|----------|---------|--------|--------------|
| Q1 | Important and urgent | 600 ÷ value | +300 |
| Q2 | Important, not urgent | 350 × value | +700 |
| Q3 | Not important, urgent | 0 | 0 |
| Q4 | Neither | −150 × value | −300 |

Q1 divides by the value, so a small urgent task scores more than a big one. Two more rules:

- Q2 earns half while any Q1 task is open.
- The Q4 penalty doubles while any Q1, Q2 or Q3 task is open.

The day's total has no limit and can go below zero. When the date changes, the total is saved to the report (`pixi report`) and starts again at 0.

## Install

You need Python 3.9 or newer. With [pipx](https://pipx.pypa.io/):

```bash
pipx install git+https://github.com/BitEngineX/pixi.git
pixi gui
```

Or in a virtual environment:

```bash
git clone https://github.com/BitEngineX/pixi.git
cd pixi
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install .
pixi gui
```

[prefix.dev](https://pixi.sh) makes a package manager that is also called `pixi`. If you have both, use `pixi-matrix`, which this package installs as a second name for the same command.

## Terminal UI

`pixi gui` opens the dashboard shown above. The first start creates a few sample tasks. Each key acts on the highlighted item.

| Key | Action |
|-----|--------|
| `n` | New task in the highlighted folder |
| `f` | New folder |
| `r` | Rename |
| `d` | Delete (asks first) |
| `s` | Set or change the quadrant |
| `c` | Complete the task and score it |
| `←` `→` | In a matrix list: move the task up or down. In the tree: close or open a folder |
| `e` `w` | Open or close all folders |
| `q` | Quit |

A new task has no quadrant. Press `s` on it, or press Enter on it in the tree.

## Command line

```console
$ pixi add "Ship the quarterly report"
✅ Task 'Ship the quarterly report' added to Inbox
   UID: 869956bf-15ad-4cab-a849-1ecc39b9aa6b
$ pixi move 869956bf q1
✅ Task moved to Q1
$ pixi complete 869956bf --value 2
✅ Task completed!
   Added score: 300.00
   Daily score: 300.00
```

A task ID can be shortened to any prefix that matches only one task.

| Command | What it does |
|---------|--------------|
| `pixi add NAME [--folder FOLDER]` | Add a task. Without `--folder` it goes to `Inbox`, which is created if needed |
| `pixi list [--inbox]` | List everything, or only open tasks without a quadrant |
| `pixi move ID Q1` | Put a task in a quadrant |
| `pixi complete ID [--value N]` | Complete and score a task (value defaults to 1) |
| `pixi delete ID` | Delete a task, or a folder with everything in it |
| `pixi stats` | Open tasks per quadrant and today's score |
| `pixi report [--date YYYY-MM-DD]` | Score of past days |
| `pixi log [--limit N]` | Recent activity |
| `pixi gui` | Open the terminal UI |

## Your data

Pixi stores plain UTF-8 files and never sends anything anywhere:

| File | Content |
|------|---------|
| `tasks.json` | Folders and tasks |
| `daily_state.json` | Today's score |
| `daily_scores.log` | One line per past day |
| `logs.json` | The last 500 actions |

They are in:

- Linux: `~/.local/share/pixi` (or `$XDG_DATA_HOME/pixi`)
- macOS: `~/Library/Application Support/pixi`
- Windows: `%APPDATA%\pixi`

Set `PIXI_DATA_DIR` to use another folder, for example one you sync between computers. If you used Pixi 1.0 and have a `tasks.json` next to the code, Pixi keeps using it.

To try Pixi with more sample data without touching your own:

```bash
mkdir /tmp/pixi-demo
cp examples/sample_tasks.json /tmp/pixi-demo/tasks.json
PIXI_DATA_DIR=/tmp/pixi-demo pixi gui
```

## Known limits

- Close the terminal UI before changing tasks from the command line. The UI does not reload `tasks.json`, so its next save overwrites those changes.
- The score is only as honest as the values you type.
- Search opens the folders that contain a match. It does not hide the other tasks.
- Delete has no undo.
- Not on PyPI yet.

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check .
```

The code is in `pixi_matrix/`: `scoring.py` (the rules above), `storage.py` (files), `tasks.py` (the task tree), `cli.py` and `tui.py`. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)

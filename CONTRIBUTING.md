# Contributing

Bug reports and pull requests are welcome.

## Set up

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Before you open a pull request

```bash
pytest
ruff check .
```

- One change per pull request. A bug fix comes with a test that fails without it.
- Score rules live in `pixi_matrix/scoring.py`. If you change them, update the table in the README.
- Tests use a temporary data folder, so they never touch your tasks.

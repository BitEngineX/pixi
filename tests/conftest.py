import pytest

from pixi_matrix.storage import Store


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    """Every test gets its own data folder, never the real one."""
    monkeypatch.setenv("PIXI_DATA_DIR", str(tmp_path))
    return tmp_path


@pytest.fixture
def store(data_dir):
    return Store(data_dir)

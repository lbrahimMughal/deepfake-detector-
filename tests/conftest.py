from pathlib import Path

import pytest
from app.config import ROOT, Settings


def pytest_addoption(parser):
    parser.addoption("--run-integration", action="store_true", default=False)
    parser.addoption("--run-queue", action="store_true", default=False)


def pytest_collection_modifyitems(config, items):
    marker = pytest.mark.skip(reason="Use --run-integration for actual pretrained inference.")
    for item in items:
        if "integration" in item.keywords and not config.getoption("--run-integration"):
            item.add_marker(marker)
        if "queue_integration" in item.keywords and not config.getoption("--run-queue"):
            item.add_marker(
                pytest.mark.skip(reason="Use --run-queue with a real local Redis server.")
            )


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(output_dir=tmp_path / "jobs")


@pytest.fixture(scope="session")
def portrait() -> Path:
    image = ROOT / "data" / "demo" / "astronaut.png"
    if not image.is_file():
        pytest.fail("Run python scripts/prepare_demo.py before integration tests.")
    return image

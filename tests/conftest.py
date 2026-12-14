from pathlib import Path

import pytest


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def _kernel_free_default_app(monkeypatch: pytest.MonkeyPatch) -> None:
    # Default-app tests stay fast: no gate, no kernel warm-up. The VERIFY-011 tests switch the gate on.
    monkeypatch.setenv("TIMBER_VERIFY", "off")
    monkeypatch.setenv("TIMBER_WARMUP", "off")


@pytest.fixture(autouse=True)
def _no_developer_dotenv(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # A developer's real .env must never leak into a test; tests that exercise .env set their own file.
    monkeypatch.setenv("TIMBER_ENV_FILE", str(tmp_path / "no-such.env"))


@pytest.fixture(autouse=True)
def _no_ambient_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    # The developer's shell must not pick the provider or supply keys; tests that need them set them.
    for name in ("TIMBER_PROVIDER", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(name, raising=False)

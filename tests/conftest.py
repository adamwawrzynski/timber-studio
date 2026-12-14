import pytest


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def _kernel_free_default_app(monkeypatch: pytest.MonkeyPatch) -> None:
    # Default-app tests stay fast: no gate, no kernel warm-up. The VERIFY-011 tests switch the gate on.
    monkeypatch.setenv("TIMBER_VERIFY", "off")
    monkeypatch.setenv("TIMBER_WARMUP", "off")

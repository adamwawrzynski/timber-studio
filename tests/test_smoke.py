import pytest

import src


@pytest.mark.spec_requirement
def test_package_imports() -> None:
    # Placeholder so the pytest hooks have something to run; replace with real tests.
    assert src.__name__ == "src"

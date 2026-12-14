import importlib.util
import pathlib
from types import ModuleType

import pytest

SCRIPT = (
    pathlib.Path(__file__).parent.parent / "scripts" / "check_requirement_coverage.py"
)


def _load_script(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> tuple[ModuleType, pathlib.Path]:
    spec = importlib.util.spec_from_file_location("check_requirement_coverage", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    py_tests, ts_tests = tmp_path / "py", tmp_path / "web" / "src"
    py_tests.mkdir()
    ts_tests.mkdir(parents=True)
    monkeypatch.setattr(
        module, "TESTS_DIR", py_tests
    )  # keep the repo's own pytest markers out
    monkeypatch.setattr(module, "TS_TESTS_DIR", ts_tests)
    return module, ts_tests


@pytest.mark.requirement("WEB-FRONTEND-019.S1")
def test_tagged_vitest_test_is_counted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    module, ts_tests = _load_script(monkeypatch, tmp_path)
    test_file = ts_tests / "a.test.tsx"
    test_file.write_text('it("[WEB-FRONTEND-004.S2] resumes", () => {})\n')

    assert module.find_all_tested_ids() == {
        "WEB-FRONTEND-004.S2": [f"{test_file}::[WEB-FRONTEND-004.S2] resumes"]
    }


@pytest.mark.requirement("WEB-FRONTEND-019.S2")
def test_untagged_tests_and_other_files_are_ignored(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    module, ts_tests = _load_script(monkeypatch, tmp_path)
    (ts_tests / "a.test.tsx").write_text('it("renders", () => {})\n')
    (ts_tests / "helper.ts").write_text('const tag = "[WEB-FRONTEND-004.S2]"\n')

    assert module.find_all_tested_ids() == {}

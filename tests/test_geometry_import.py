import json
import subprocess
import sys

import pytest


@pytest.mark.requirement("GEOMETRY-001.S1")
def test_importing_geometry_loads_no_cad_agent_or_api_code() -> None:
    code = (
        "import json, sys, src.geometry;"
        "print(json.dumps(sorted(m for m in sys.modules"
        " if m.split('.')[0] in {'cadquery', 'OCP'}"
        " or m.startswith(('src.agent', 'src.api')))))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert json.loads(out.stdout) == []

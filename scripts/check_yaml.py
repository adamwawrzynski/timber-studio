#!/usr/bin/env python3
"""Check YAML syntax for all .yml/.yaml files in the repository.

Matches the check in .github/workflows/ci.yml to ensure
pre-commit and CI validate the same way.
"""

import pathlib
import sys

import yaml

skip = {".git", ".venv", "node_modules"}
errors = []

for p in pathlib.Path(".").rglob("*.y*ml"):
    if any(s in p.parts for s in skip):
        continue
    try:
        list(yaml.safe_load_all(p.read_text()))
    except yaml.YAMLError as e:
        errors.append(f"{p}: {e}")

if errors:
    print("\n".join(errors))
    sys.exit(1)

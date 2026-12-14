"""Fail unless the pyproject.toml version was bumped by one valid SemVer step relative to the PR base.

A PR into the release branch carries every bump made on the integration branch since the last release, so it only has to
be greater than the base (API-VERSION-002.S5).
"""

import argparse
import subprocess
import sys
import tomllib
from pathlib import Path

Version = tuple[int, int, int]

RELEASE_BRANCH = "main"


def parse_version(text: str) -> Version:
    major, minor, patch = (int(part) for part in text.split("."))
    return major, minor, patch


def next_versions(base: str) -> list[str]:
    major, minor, patch = parse_version(base)
    return [
        f"{major}.{minor}.{patch + 1}",
        f"{major}.{minor + 1}.0",
        f"{major + 1}.0.0",
    ]


def is_valid_bump(base: str, head: str, *, release: bool = False) -> bool:
    if release:
        return parse_version(head) > parse_version(base)
    return head in next_versions(base)


def _read_version(pyproject_text: str) -> str:
    return str(tomllib.loads(pyproject_text)["project"]["version"])


def _base_text(args: argparse.Namespace) -> str:
    if args.base_file:
        return Path(args.base_file).read_text()
    return subprocess.run(
        ["git", "show", f"{args.base_ref}:pyproject.toml"],
        cwd=args.repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-ref", help="git ref holding the PR base, e.g. origin/dev"
    )
    parser.add_argument(
        "--base-file", help="pyproject.toml of the base (alternative to --base-ref)"
    )
    parser.add_argument("--head-file", default="pyproject.toml")
    parser.add_argument("--repo", default=".")
    args = parser.parse_args(argv)
    if not (args.base_ref or args.base_file):
        parser.error("one of --base-ref or --base-file is required")

    base = _read_version(_base_text(args))
    head = _read_version(Path(args.head_file).read_text())
    release = bool(args.base_ref) and args.base_ref.rsplit("/", 1)[-1] == RELEASE_BRANCH
    if is_valid_bump(base, head, release=release):
        print(f"OK: version bumped {base} -> {head}")
        return 0
    print(f"ERROR: pyproject.toml version is {head}, base is {base}.")
    if release:
        print(f"A PR into {RELEASE_BRANCH} needs a version greater than {base}.")
        return 1
    print(
        f"Bump it to one of: {', '.join(next_versions(base))} (patch +1 | minor +1, patch 0 | major +1, minor/patch 0)."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())

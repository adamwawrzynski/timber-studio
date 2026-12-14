#!/usr/bin/env python3
"""Detect drift between OpenSpec-linked tests and their spec text across a git ref.

Compares the working tree (uncommitted changes included) against the merge-base of a base ref
(e.g. `origin/dev`) and `HEAD`. For every requirement/scenario ID that has a
`@pytest.mark.requirement("<ID>")` test both at the base and now, it checks whether the source of
those tests changed and whether the spec block of the ID (the text under its `### Requirement:` or
`#### Scenario:` heading in openspec/specs/**/spec.md) changed, and reports one kind per ID:

  both-changed       test and spec changed together: needs a careful human look
  test-only-changed  the verified behaviour changed without the spec describing it
  spec-only-changed  the spec promises something different but the test was not updated
  test-removed       the marked test disappeared

A changed spec.md that is not the archive of the PR's own change (no added
openspec/changes/archive/*/specs/<capability>/spec.md for it) is reported separately.

It does not check that a test verifies its requirement (see check_requirement_coverage.py and review);
a change to a helper or fixture used by a test is not seen, only the text of the test function.

Usage:
    uv run python scripts/check_requirement_test_drift.py --base origin/dev
    uv run python scripts/check_requirement_test_drift.py --base origin/dev --json report.json --markdown comment.md
    uv run python scripts/check_requirement_test_drift.py --base origin/dev --ack "AGG-CORE-002.S1"

--ack is only for the repository owner's explicit acknowledgement written in the PR.

Exit code: 0 if no unacknowledged finding, 1 otherwise, 2 if the base ref or repository is invalid.
Reports given with --json and --markdown are written in both 0 and 1 cases.
"""

import argparse
import ast
import itertools
import json
import pathlib
import re
import subprocess
import sys
import textwrap

TESTS_DIR = "tests"
SPECS_DIR = "openspec/specs"
REPORT_MARKER = "<!-- spec-drift-report -->"
DECISION_STATEMENT = (
    "**This PR changes how the system is meant to behave.** Merging it, and in future auto-merging it, "
    "requires an explicit human decision."
)

BOTH = "both-changed"
TEST_ONLY = "test-only-changed"
SPEC_ONLY = "spec-only-changed"
REMOVED = "test-removed"
SPEC_CHANGING_KINDS = {BOTH, SPEC_ONLY}
KIND_ORDER = [BOTH, TEST_ONLY, SPEC_ONLY, REMOVED]
KIND_HELP = {
    BOTH: "test and spec changed together, check that the new test verifies the new spec",
    TEST_ONLY: "the verified behaviour changed but the spec did not, possible regression",
    SPEC_ONLY: "the spec changed but the test did not, possibly a stale test",
    REMOVED: "a test linked to a requirement no longer exists",
}

HEADING = re.compile(r"^#{1,4}\s", re.MULTILINE)
ID_HEADING = re.compile(
    r"^(?:### Requirement|#### Scenario):\s*([\w.-]+)\s*—", re.MULTILINE
)
SPEC_PATH = re.compile(rf"^{SPECS_DIR}/([\w.-]+)/spec\.md$")
ARCHIVED_DELTA_PATH = re.compile(
    r"^openspec/changes/archive/[^/]+/specs/([\w.-]+)/spec\.md$"
)


class RepoError(Exception):
    pass


def git(root: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def repo_root() -> pathlib.Path:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RepoError("not inside a git repository")
    return pathlib.Path(result.stdout.strip())


def resolve_base_commit(root: pathlib.Path, ref: str) -> str:
    """The merge-base of `ref` and HEAD, so later changes on the base branch are not reported as drift."""
    verified = git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if verified.returncode != 0:
        raise RepoError(f"'{ref}' is not a valid git ref in this repository")
    merge_base = git(root, "merge-base", ref, "HEAD")
    return (
        merge_base.stdout if merge_base.returncode == 0 else verified.stdout
    ).strip()


def files_containing(
    root: pathlib.Path, commit: str | None, subdir: str, needle: str
) -> dict[str, str]:
    """Path -> text of the files under `subdir` that contain `needle`, at `commit` or (None) in the working tree."""
    options, tree = (["-lzF"], [commit]) if commit else (["-lzF", "--untracked"], [])
    listing = git(root, "grep", *options, "-e", needle, *tree, "--", subdir)
    prefix = f"{commit}:" if commit else ""
    files: dict[str, str] = {}
    for entry in filter(None, listing.stdout.split("\0")):
        path = entry.removeprefix(prefix)
        if commit:
            files[path] = git(root, "show", f"{commit}:{path}").stdout
        elif (root / path).is_file():
            files[path] = (root / path).read_text(encoding="utf-8", errors="replace")
    return files


def requirement_ids(node: ast.expr) -> list[str]:
    nodes = node.elts if isinstance(node, (ast.List, ast.Tuple)) else [node]
    return [
        n.args[0].value
        for n in nodes
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr == "requirement"
        and n.args
        and isinstance(n.args[0], ast.Constant)
        and isinstance(n.args[0].value, str)
    ]


def pytestmark_ids(body: list[ast.stmt]) -> list[str]:
    return [
        rid
        for stmt in body
        if isinstance(stmt, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in stmt.targets)
        for rid in requirement_ids(stmt.value)
    ]


def normalize(text: str) -> str:
    return "\n".join(
        line.rstrip() for line in textwrap.dedent(text).strip().splitlines()
    )


def extract_marked_tests(source: str) -> dict[str, list[str]]:
    """Map ID -> normalized source (decorators included) of every test function carrying it.

    A `pytestmark` marker of a module or class, or a class decorator, applies to the `test*` functions inside."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    lines = source.splitlines()
    result: dict[str, list[str]] = {}

    def walk(body: list[ast.stmt], inherited: list[str]) -> None:
        for node in body:
            if isinstance(node, ast.ClassDef):
                own = [
                    rid for dec in node.decorator_list for rid in requirement_ids(dec)
                ]
                walk(node.body, inherited + own + pytestmark_ids(node.body))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                own = [
                    rid for dec in node.decorator_list for rid in requirement_ids(dec)
                ]
                ids = set(own + (inherited if node.name.startswith("test") else []))
                if not ids:
                    continue
                start = min([dec.lineno for dec in node.decorator_list] + [node.lineno])
                segment = normalize("\n".join(lines[start - 1 : node.end_lineno]))
                for rid in ids:
                    result.setdefault(rid, []).append(segment)

    walk(tree.body, pytestmark_ids(tree.body))
    return result


def extract_spec_blocks(text: str) -> dict[str, str]:
    """Map requirement and scenario ID -> text under its heading up to the next heading of level 1 to 4."""
    starts = [m.start() for m in HEADING.finditer(text)] + [len(text)]
    blocks: dict[str, str] = {}
    for start, end in itertools.pairwise(starts):
        match = ID_HEADING.match(text, start)
        if match:
            blocks[match.group(1)] = text[start:end]
    return blocks


def collect_tests(root: pathlib.Path, commit: str | None) -> dict[str, list[str]]:
    merged: dict[str, list[str]] = {}
    for path, source in sorted(
        files_containing(root, commit, TESTS_DIR, "requirement(").items()
    ):
        if path.endswith(".py"):
            for rid, sources in extract_marked_tests(source).items():
                merged.setdefault(rid, []).extend(sources)
    return {rid: sorted(sources) for rid, sources in merged.items()}


def collect_specs(root: pathlib.Path, commit: str | None) -> dict[str, str]:
    blocks: dict[str, str] = {}
    for path, text in sorted(
        files_containing(root, commit, SPECS_DIR, "Requirement:").items()
    ):
        if path.endswith("spec.md"):
            blocks.update(extract_spec_blocks(text))
    return blocks


def find_drift(root: pathlib.Path, base_commit: str) -> list[tuple[str, str]]:
    base_tests, current_tests = (
        collect_tests(root, base_commit),
        collect_tests(root, None),
    )
    base_specs, current_specs = (
        collect_specs(root, base_commit),
        collect_specs(root, None),
    )
    findings: list[tuple[str, str]] = []
    for rid in sorted(base_tests):
        if rid not in current_tests:
            findings.append((rid, REMOVED))
            continue
        test_changed = base_tests[rid] != current_tests[rid]
        # A spec block that did not exist at the base is new spec, not drift.
        spec_changed = rid in base_specs and normalize(base_specs[rid]) != normalize(
            current_specs.get(rid, "")
        )
        if test_changed and spec_changed:
            findings.append((rid, BOTH))
        elif test_changed:
            findings.append((rid, TEST_ONLY))
        elif spec_changed:
            findings.append((rid, SPEC_ONLY))
    return findings


def find_specs_changed_outside_archive(
    root: pathlib.Path, base_commit: str
) -> list[str]:
    diff = git(
        root,
        "diff",
        "--no-renames",
        "--name-status",
        "-z",
        base_commit,
        "--",
        SPECS_DIR,
        "openspec/changes/archive",
    )
    tokens = diff.stdout.split("\0")
    changes = list(zip(tokens[0::2], tokens[1::2]))
    untracked = git(
        root,
        "ls-files",
        "-z",
        "--others",
        "--exclude-standard",
        "--",
        SPECS_DIR,
        "openspec/changes/archive",
    )
    changes += [("A", path) for path in untracked.stdout.split("\0") if path]
    changed = {m.group(1) for _, path in changes if (m := SPEC_PATH.match(path))}
    archived = {
        m.group(1)
        for status, path in changes
        if status == "A" and (m := ARCHIVED_DELTA_PATH.match(path))
    }
    return sorted(changed - archived)


def render_text(base: str, findings: list[dict], outside_archive: list[str]) -> str:
    lines = [f"Comparing the working tree against '{base}'", ""]
    for kind in KIND_ORDER:
        group = [f for f in findings if f["kind"] == kind]
        if group:
            lines.append(f"{kind}: {KIND_HELP[kind]}")
            lines += [
                f"  - {f['id']}{' [ACKNOWLEDGED]' if f['acknowledged'] else ''}"
                for f in group
            ]
            lines.append("")
    if outside_archive:
        lines.append(
            "spec changed outside the archive of this change: "
            + ", ".join(outside_archive)
        )
        lines.append("")
    if not findings and not outside_archive:
        lines.append(
            "No drift detected: every requirement/scenario test present at the base is unchanged."
        )
    return "\n".join(lines)


def render_markdown(
    base_commit: str,
    findings: list[dict],
    outside_archive: list[str],
    spec_change: bool,
) -> str:
    lines = [REPORT_MARKER, "## Spec/test drift report", ""]
    if spec_change:
        lines += [f"> {DECISION_STATEMENT}", ""]
    lines.append(f"Compared with the merge-base `{base_commit[:10]}`.")
    lines.append("")
    if findings:
        lines += ["| ID | Finding | Acknowledged |", "|---|---|---|"]
        lines += [
            f"| `{f['id']}` | {f['kind']} | {'yes' if f['acknowledged'] else 'no'} |"
            for f in sorted(
                findings, key=lambda f: (KIND_ORDER.index(f["kind"]), f["id"])
            )
        ]
        lines += ["", "How to read the findings:"]
        lines += [
            f"- `{kind}`: {KIND_HELP[kind]}"
            for kind in KIND_ORDER
            if any(f["kind"] == kind for f in findings)
        ]
        lines.append("")
    if outside_archive:
        lines.append(
            "Specs changed outside the archive of this PR's own change: "
            + ", ".join(f"`{c}`" for c in outside_archive)
        )
        lines.append("")
    if not findings and not outside_archive:
        lines.append("No spec/test drift detected.")
    return "\n".join(lines) + "\n"


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--base", default="main", help="Git ref to compare against (default: main)"
    )
    parser.add_argument(
        "--ack",
        default="",
        help="Comma-separated IDs acknowledged by the repository owner. Still reported, but do not fail the exit code.",
    )
    parser.add_argument(
        "--json", type=pathlib.Path, help="Write the findings as JSON to this path"
    )
    parser.add_argument(
        "--markdown", type=pathlib.Path, help="Write the PR comment body to this path"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        root = repo_root()
        base_commit = resolve_base_commit(root, args.base)
    except RepoError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    acked = {x.strip() for x in args.ack.split(",") if x.strip()}
    findings = [
        {"id": rid, "kind": kind, "acknowledged": rid in acked}
        for rid, kind in find_drift(root, base_commit)
    ]
    outside_archive = find_specs_changed_outside_archive(root, base_commit)
    spec_change = bool(outside_archive) or any(
        f["kind"] in SPEC_CHANGING_KINDS for f in findings
    )

    print(render_text(args.base, findings, outside_archive))
    if args.json:
        report = {
            "base_commit": base_commit,
            "findings": findings,
            "specs_changed_outside_archive": outside_archive,
            "spec_change": spec_change,
        }
        args.json.write_text(json.dumps(report, indent=2) + "\n")
    if args.markdown:
        args.markdown.write_text(
            render_markdown(base_commit, findings, outside_archive, spec_change)
        )

    unacknowledged = [f for f in findings if not f["acknowledged"]]
    if unacknowledged:
        print(
            f"{len(unacknowledged)} unacknowledged finding(s) out of {len(findings)}. "
            'Only the owner may acknowledge them, with --ack "ID1,ID2".'
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Check that every OpenSpec requirement/scenario has exactly one test.

Reads every requirement ID (`### Requirement: <ID> — <title>`) and every scenario ID
(`#### Scenario: <ID> — <title>`, e.g. `OCR-POSTPROC-005.S1`) from spec.md files, then
checks coverage against @pytest.mark.requirement("<ID>") markers somewhere under tests/.

By default this checks the approved specs under openspec/specs/. Pass --change <name> to
instead check the in-progress draft specs under openspec/changes/<name>/specs/.

A requirement whose every scenario heading carries an ID is "scenario-tracked": each of
its scenario IDs must be covered by EXACTLY ONE test -- zero is a gap, two or more is an
ambiguous/duplicated mapping, and both are errors. A requirement with no ID'd scenarios
(a spec not yet migrated to per-scenario IDs) falls back to the coarser legacy check: at
least one test somewhere covering the requirement ID itself. The scenario coverage ratio's
denominator is always the TOTAL number of `#### Scenario:` headings found (ID'd or not) --
legacy (not yet ID'd) scenarios count toward the total but can't individually pass, since
there's no per-scenario ID to check them against yet.

Vitest tests under web/src (*.test.ts / *.test.tsx) also count: a test whose title, written on the same
line as `it(` / `test(`, contains the ID in square brackets (e.g. `it("[WEB-FRONTEND-004.S2] resumes", ...)`)
covers that ID. Limitation: the title must be on the same line as `it(`/`test(`; `it.each` titles are not expanded.

Does not verify a test actually exercises the described behavior -- only that a marker
with the matching ID exists, and that its cardinality is exactly right.
"""

import argparse
import pathlib
import re
import sys

REQUIREMENT_HEADING = re.compile(r"^### Requirement:\s*(\S+)\s*—", re.MULTILINE)
# A delta spec's own top-level sections (## ADDED/MODIFIED/REMOVED Requirements) -- used to
# exclude a REMOVED requirement's heading (and any scenarios nested under it) from coverage
# entirely, since removing a requirement removes its test obligation along with it.
SECTION_HEADING = re.compile(r"^## (.+)$", re.MULTILINE)
# An ID'd scenario looks like "#### Scenario: OCR-POSTPROC-005.S1 — <title>". A legacy
# (not yet migrated) scenario has no ID token before the em-dash: "#### Scenario: <title>".
SCENARIO_HEADING = re.compile(
    r"^#### Scenario:\s*(?:(\S+\.S\d+)\s*—\s*)?(.+)$", re.MULTILINE
)
MARKER_LINE = re.compile(r"""@pytest\.mark\.requirement\(\s*["']([^"']+)["']\s*\)""")
CLASS_LINE = re.compile(r"^class\s+(\w+)")
DEF_LINE = re.compile(r"^(\s*)(?:async\s+)?def\s+(test_\w+)")

APPROVED_SPECS_DIR = pathlib.Path("openspec/specs")
CHANGES_DIR = pathlib.Path("openspec/changes")
TESTS_DIR = pathlib.Path("tests")
TS_TESTS_DIR = pathlib.Path("web/src")
TS_TITLE = re.compile(r"""^\s*(?:it|test)(?:\.\w+)?\(\s*(["'`])(.*?)\1""")
TS_ID = re.compile(r"\[([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+(?:\.S\d+)?)\]")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--change",
        default=None,
        help=(
            "Check the in-progress draft specs under openspec/changes/<name>/specs/ instead of "
            "the approved openspec/specs/ specs."
        ),
    )
    return parser.parse_args()


def find_spec_ids(
    specs_dir: pathlib.Path,
) -> tuple[dict[str, str], dict[str, str], set[str], int]:
    """Map requirement ID -> spec file, scenario ID -> spec file, which requirement IDs
    are "legacy" (have scenario headings but none of them carry an ID, or have no scenario
    headings at all) and so must be checked at the coarser requirement level, and the total
    count of `#### Scenario:` headings across every spec under specs_dir (ID'd or not) --
    this is the full scenario surface to test, and always the denominator for scenario
    coverage, even for the legacy scenarios that can't yet be checked individually by ID."""
    requirements: dict[str, str] = {}
    scenarios: dict[str, str] = {}
    legacy_requirements: set[str] = set()
    total_scenario_headings = 0

    for spec_path in sorted(specs_dir.rglob("spec.md")):
        text = spec_path.read_text()
        section_positions = [
            (m.start(), m.group(1).strip()) for m in SECTION_HEADING.finditer(text)
        ]
        req_positions = [
            (m.start(), m.group(1)) for m in REQUIREMENT_HEADING.finditer(text)
        ]

        def section_at(position: int, positions=section_positions) -> str | None:
            """The nearest '## <name>' section heading at or before position, or None if
            position comes before any section heading (e.g. a schema with no ## sections at
            all -- every requirement in that case is treated as not-removed)."""
            containing = None
            for section_start, name in positions:
                if section_start <= position:
                    containing = name
                else:
                    break
            return containing

        req_positions = [
            (req_start, requirement_id)
            for req_start, requirement_id in req_positions
            if section_at(req_start) != "REMOVED Requirements"
        ]
        for match in req_positions:
            requirements[match[1]] = str(spec_path)

        scenario_matches = [
            m
            for m in SCENARIO_HEADING.finditer(text)
            if section_at(m.start()) != "REMOVED Requirements"
        ]
        total_scenario_headings += len(scenario_matches)

        for i, (req_start, requirement_id) in enumerate(req_positions):
            req_end = (
                req_positions[i + 1][0] if i + 1 < len(req_positions) else len(text)
            )
            has_ided_scenario = False
            for scenario_match in scenario_matches:
                if not (req_start <= scenario_match.start() < req_end):
                    continue
                scenario_id = scenario_match.group(1)
                if scenario_id:
                    has_ided_scenario = True
                    scenarios[scenario_id] = str(spec_path)
            if not has_ided_scenario:
                legacy_requirements.add(requirement_id)

    return requirements, scenarios, legacy_requirements, total_scenario_headings


def find_tested_ids(test_path: pathlib.Path) -> dict[str, list[str]]:
    """Map requirement-or-scenario ID -> list of pytest node IDs (file::[Class::]test_name)
    in this file. A test with multiple stacked @pytest.mark.requirement(...) decorators
    contributes its node ID under each ID."""
    lines = test_path.read_text().splitlines()
    by_id: dict[str, list[str]] = {}
    current_class: str | None = None

    for i, line in enumerate(lines):
        class_match = CLASS_LINE.match(line)
        if class_match:
            current_class = class_match.group(1)
            continue

        marker_match = MARKER_LINE.search(line)
        if not marker_match:
            continue

        marker_id = marker_match.group(1)
        # Scan forward past any other decorators to the def line this marker applies to.
        # A decorator may itself be a multi-line call (e.g. a multi-line
        # @pytest.mark.parametrize(...) with its argument list spread across several
        # lines) -- track paren balance so those continuation lines, which don't start
        # with "@", aren't mistaken for "not a decorator and not a def".
        j = i + 1
        while j < len(lines):
            stripped = lines[j].lstrip()
            if stripped.startswith("@"):
                depth = lines[j].count("(") - lines[j].count(")")
                while depth > 0 and j + 1 < len(lines):
                    j += 1
                    depth += lines[j].count("(") - lines[j].count(")")
                j += 1
                continue
            def_match = DEF_LINE.match(lines[j])
            if def_match:
                indent, test_name = def_match.groups()
                node_id = (
                    f"{test_path}::{test_name}"
                    if len(indent) == 0
                    else f"{test_path}::{current_class}::{test_name}"
                )
                by_id.setdefault(marker_id, []).append(node_id)
                break
            if stripped:
                break  # not a decorator and not a def -- marker wasn't directly above a test
            j += 1

    return by_id


def find_tested_ids_ts(test_path: pathlib.Path) -> dict[str, list[str]]:
    """Map ID -> ["<file>::<title>"] for Vitest tests whose same-line title carries a [ID] tag."""
    by_id: dict[str, list[str]] = {}
    for line in test_path.read_text().splitlines():
        title_match = TS_TITLE.match(line)
        if not title_match:
            continue
        title = title_match.group(2)
        for tag in TS_ID.findall(title):
            by_id.setdefault(tag, []).append(f"{test_path}::{title}")
    return by_id


def find_all_tested_ids() -> dict[str, list[str]]:
    all_tested: dict[str, list[str]] = {}
    for test_path in sorted(TESTS_DIR.rglob("*.py")):
        for marker_id, node_ids in find_tested_ids(test_path).items():
            all_tested.setdefault(marker_id, []).extend(node_ids)
    for pattern in ("*.test.ts", "*.test.tsx"):
        for test_path in sorted(TS_TESTS_DIR.rglob(pattern)):
            for tag, node_ids in find_tested_ids_ts(test_path).items():
                all_tested.setdefault(tag, []).extend(node_ids)
    return all_tested


def main() -> int:
    args = parse_args()

    if args.change:
        specs_dir = CHANGES_DIR / args.change / "specs"
        label = f"openspec/changes/{args.change}/specs/ (in-progress draft)"
    else:
        specs_dir = APPROVED_SPECS_DIR
        label = "openspec/specs/ (approved)"

    if not specs_dir.is_dir():
        print(f"No {specs_dir} directory found -- nothing to check.")
        return 0

    requirements, scenarios, legacy_requirements, total_scenario_headings = (
        find_spec_ids(specs_dir)
    )
    if not requirements:
        print(f"No requirement IDs found under {specs_dir} -- nothing to check.")
        return 0

    tested = find_all_tested_ids()

    print(f"Checking: {label}\n")

    missing: list[str] = []
    duplicated: list[tuple[str, list[str]]] = []

    if scenarios:
        print(
            "======================== OpenSpec scenario coverage (static) ========================"
        )
        for scenario_id in sorted(scenarios):
            node_ids = sorted(tested.get(scenario_id, []))
            if len(node_ids) == 1:
                print(f"{scenario_id}: 1 test [OK]")
                print(f"└── {node_ids[0]}")
            elif len(node_ids) == 0:
                print(f"{scenario_id}: 0 test(s) [FAIL] ({scenarios[scenario_id]})")
                missing.append(scenario_id)
            else:
                print(
                    f"{scenario_id}: {len(node_ids)} test(s) [FAIL: expected exactly 1] ({scenarios[scenario_id]})"
                )
                for i, node_id in enumerate(node_ids):
                    connector = "└── " if i == len(node_ids) - 1 else "├── "
                    print(f"{connector}{node_id}")
                duplicated.append((scenario_id, node_ids))
        print()

    print(
        "======================== OpenSpec requirement coverage (legacy, static) ========================"
    )
    legacy_missing: list[str] = []
    if not legacy_requirements:
        print(
            "(no legacy requirements -- every requirement's scenarios are fully ID-tracked above)"
        )
    for requirement_id in sorted(legacy_requirements):
        node_ids = sorted(tested.get(requirement_id, []))
        if node_ids:
            print(f"{requirement_id}: {len(node_ids)} test(s) [OK]")
            for i, node_id in enumerate(node_ids):
                connector = "└── " if i == len(node_ids) - 1 else "├── "
                print(f"{connector}{node_id}")
        else:
            print(
                f"{requirement_id}: 0 test(s) [FAIL] ({requirements[requirement_id]})"
            )
            legacy_missing.append(requirement_id)

    # Denominator is always the TOTAL scenario heading count (ID'd + not-yet-ID'd), so the
    # ratio reflects the full scenario surface, not just the part already migrated to IDs.
    not_ided = total_scenario_headings - len(scenarios)
    ok_scenarios = len(scenarios) - len(missing) - len(duplicated)
    total_legacy = len(legacy_requirements)
    ok_legacy = total_legacy - len(legacy_missing)

    print(
        "\n=========================================== Summary ==========================================="
    )
    print(
        f"Scenarios: {ok_scenarios}/{total_scenario_headings} have exactly one test "
        f"({len(missing)} missing, {len(duplicated)} with more than one, {not_ided} not yet scenario-ID-tracked)"
    )
    print(
        f"Legacy requirements: {ok_legacy}/{total_legacy} have at least one test ({len(legacy_missing)} missing)"
    )

    if missing:
        print(f"\n{len(missing)} scenario(s) with no covering test:")
        for scenario_id in missing:
            print(f"  - {scenario_id} ({scenarios[scenario_id]})")
    if duplicated:
        print(
            f"\n{len(duplicated)} scenario(s) covered by more than one test (expected exactly 1):"
        )
        for scenario_id, node_ids in duplicated:
            print(f"  - {scenario_id}: {', '.join(node_ids)}")
    if legacy_missing:
        print(f"\n{len(legacy_missing)} legacy requirement(s) with no covering test:")
        for requirement_id in legacy_missing:
            print(f"  - {requirement_id} ({requirements[requirement_id]})")

    if missing or duplicated or legacy_missing:
        print(
            '\nEnsure each scenario ID is covered by exactly one @pytest.mark.requirement("<ID>") test, '
            "and each legacy requirement by at least one, per CLAUDE.md."
        )
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())

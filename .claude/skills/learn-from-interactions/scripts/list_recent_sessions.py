#!/usr/bin/env python3
"""List Claude Code session transcripts touched within a recent time window, across all projects."""

import argparse
import json
import time
from pathlib import Path


def decode_project_dir(dirname: str) -> str:
    return dirname.replace("-", "/", 1) if dirname.startswith("-") else dirname


def scan_session(path: Path) -> dict:
    first_ts, last_ts = None, None
    user_turns, assistant_turns, tool_calls = 0, 0, 0
    cwd, git_branch = None, None
    try:
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                ts = rec.get("timestamp")
                if ts:
                    first_ts = first_ts or ts
                    last_ts = ts
                cwd = cwd or rec.get("cwd")
                git_branch = git_branch or rec.get("gitBranch")
                rtype = rec.get("type")
                if rtype == "user":
                    user_turns += 1
                elif rtype == "assistant":
                    assistant_turns += 1
                    content = rec.get("message", {}).get("content", [])
                    if isinstance(content, list):
                        tool_calls += sum(1 for c in content if isinstance(c, dict) and c.get("type") == "tool_use")
    except OSError:
        pass
    return {
        "first_timestamp": first_ts,
        "last_timestamp": last_ts,
        "user_turns": user_turns,
        "assistant_turns": assistant_turns,
        "tool_calls": tool_calls,
        "cwd": cwd,
        "git_branch": git_branch,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours", type=float, default=24.0, help="Look-back window in hours (default: 24)")
    parser.add_argument(
        "--projects-dir",
        default=str(Path.home() / ".claude" / "projects"),
        help="Path to ~/.claude/projects",
    )
    args = parser.parse_args()

    cutoff = time.time() - args.hours * 3600
    projects_dir = Path(args.projects_dir)
    results = []

    for project_dir in sorted(projects_dir.iterdir()):
        if not project_dir.is_dir():
            continue
        for jsonl_file in sorted(project_dir.glob("*.jsonl")):
            try:
                mtime = jsonl_file.stat().st_mtime
            except OSError:
                continue
            if mtime < cutoff:
                continue
            info = scan_session(jsonl_file)
            results.append(
                {
                    "project_dir": decode_project_dir(project_dir.name),
                    "session_file": str(jsonl_file),
                    "session_id": jsonl_file.stem,
                    "mtime": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(mtime)),
                    **info,
                }
            )

    results.sort(key=lambda r: r["last_timestamp"] or "", reverse=True)
    print(json.dumps(results, indent=2))
    print(f"\n# {len(results)} session(s) touched in the last {args.hours}h", flush=True)


if __name__ == "__main__":
    main()

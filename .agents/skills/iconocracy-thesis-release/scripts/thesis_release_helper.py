#!/usr/bin/env python3
"""Stdlib-only helper CLI for the iconocracy-thesis-release skill.

Run with `uv run scripts/thesis_release_helper.py <subcommand> ...`.
All subcommands write structured JSON (indent=2) to --output and print
only a short status line to stdout.
"""
import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

PR_FIELDS = (
    "number,title,headRefName,isDraft,mergeable,mergeStateStatus,"
    "changedFiles,additions,deletions,updatedAt,url"
)
CONFLICT_MARKERS = ("<<<<<<<", "=======", ">>>>>>>")
COUNT_PATTERNS = {
    "count_336": re.compile(r"\b336\b"),
    "count_331": re.compile(r"\b331\b"),
    "count_286": re.compile(r"\b286\b"),
    "four_regimes": re.compile(r"\b(quatro\s+regimes|4\s+regimes|quarto\s+regime)\b", re.IGNORECASE),
}


def write_json(path_str: str, payload: dict) -> Path:
    out = Path(path_str)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def cmd_pr_snapshot(args: argparse.Namespace) -> int:
    if args.limit <= 0:
        print("Error: --limit must be a positive integer.", file=sys.stderr)
        return 1
    cmd = [
        "gh", "pr", "list",
        "--repo", args.repo,
        "--state", args.state,
        "--limit", str(args.limit),
        "--json", PR_FIELDS,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(
            f"Error running gh pr list (exit {proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}",
            file=sys.stderr,
        )
        return 1
    try:
        prs = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        print(f"Error parsing gh JSON output: {exc}", file=sys.stderr)
        return 1

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repo": args.repo,
        "state": args.state,
        "limit": args.limit,
        "count": len(prs),
        "truncated_warning": len(prs) >= args.limit,
        "pull_requests": prs,
    }
    out = write_json(args.output, payload)
    print(f"Success! Captured {len(prs)} PR(s) to: {out}")
    return 0


def scan_markdown_dir(root: Path, rel_dir: str) -> list[dict]:
    target = root / rel_dir
    if not target.exists():
        return []
    hits: list[dict] = []
    for md in sorted(target.rglob("*.md")):
        rel_path = md.relative_to(root).as_posix()
        try:
            lines = md.read_text(encoding="utf-8").splitlines()
        except Exception as exc:
            hits.append({"file": rel_path, "line": 0, "category": "read_error", "excerpt": str(exc)})
            continue
        for lineno, text in enumerate(lines, start=1):
            for category, regex in COUNT_PATTERNS.items():
                if regex.search(text):
                    hits.append({
                        "file": rel_path,
                        "line": lineno,
                        "category": category,
                        "excerpt": text.strip()[:220],
                    })
    return hits


def cmd_audit_counts(args: argparse.Namespace) -> int:
    root = Path(args.repo_root).resolve()
    if not root.is_dir():
        print(f"Error: repo root not found: {root}", file=sys.stderr)
        return 1

    records_path = root / "data/processed/records.jsonl"
    purif_path = root / "data/processed/purification.jsonl"
    stats_path = root / "site/data/stats.json"

    live: dict = {}
    if records_path.is_file():
        live["records_jsonl_lines"] = sum(
            1 for line in records_path.read_text(encoding="utf-8").splitlines() if line.strip()
        )
    if purif_path.is_file():
        live["purification_jsonl_lines"] = sum(
            1 for line in purif_path.read_text(encoding="utf-8").splitlines() if line.strip()
        )
    if stats_path.is_file():
        try:
            live["site_stats"] = json.loads(stats_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            live["site_stats_error"] = str(exc)

    manuscrito_hits = scan_markdown_dir(root, args.manuscrito_dir)
    vault_hits = scan_markdown_dir(root, "vault/tese")

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repo_root": str(root),
        "live_counts": live,
        "manuscrito_dir": args.manuscrito_dir,
        "manuscrito_hit_count": len(manuscrito_hits),
        "manuscrito_hits": manuscrito_hits,
        "vault_mirror_hit_count": len(vault_hits),
        "vault_mirror_hits": vault_hits,
    }
    out = write_json(args.output, payload)
    print(
        f"Success! Live records={live.get('records_jsonl_lines')}, "
        f"manuscrito_hits={len(manuscrito_hits)}, vault_hits={len(vault_hits)} -> {out}"
    )
    return 0


def cmd_verify_jsonl(args: argparse.Namespace) -> int:
    path = Path(args.jsonl).resolve()
    if not path.is_file():
        print(f"Error: JSONL file not found: {path}", file=sys.stderr)
        return 1

    lines = path.read_text(encoding="utf-8").splitlines()
    conflict_lines: list[int] = []
    parse_errors: list[dict] = []
    missing_id_lines: list[int] = []
    duplicate_ids: list[dict] = []
    seen_ids: dict[str, int] = {}
    valid_count = 0

    for lineno, raw in enumerate(lines, start=1):
        if any(raw.startswith(m) for m in CONFLICT_MARKERS):
            conflict_lines.append(lineno)
            continue
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as exc:
            parse_errors.append({"line": lineno, "error": str(exc)})
            continue
        valid_count += 1
        if args.id_field:
            val = obj.get(args.id_field) if isinstance(obj, dict) else None
            if not val:
                missing_id_lines.append(lineno)
            elif val in seen_ids:
                duplicate_ids.append({"id": val, "first_line": seen_ids[val], "dup_line": lineno})
            else:
                seen_ids[val] = lineno

    count_ok = True if args.expected_count is None else (valid_count == args.expected_count)
    passed = (
        not conflict_lines
        and not parse_errors
        and not missing_id_lines
        and not duplicate_ids
        and count_ok
    )

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "jsonl": str(path),
        "total_lines": len(lines),
        "valid_records": valid_count,
        "unique_ids": len(seen_ids),
        "expected_count": args.expected_count,
        "count_ok": count_ok,
        "conflict_lines": conflict_lines,
        "parse_errors": parse_errors[:50],
        "missing_id_lines": missing_id_lines[:50],
        "duplicate_ids": duplicate_ids[:50],
        "passed": passed,
    }
    out = write_json(args.output, payload)
    status = "PASS" if passed else "FAIL"
    print(f"{status}: {valid_count} valid records ({len(seen_ids)} unique IDs) -> {out}")
    return 0 if passed else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Helper CLI for iconocracy-thesis-release.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_pr = sub.add_parser("pr-snapshot", help="Capture open PR metadata via gh CLI to JSON.")
    p_pr.add_argument("--repo", required=True, help="GitHub repo in OWNER/REPO format.")
    p_pr.add_argument("--limit", required=True, type=int, help="Max PRs to fetch (required, no silent cap).")
    p_pr.add_argument("--state", default="open", choices=("open", "closed", "merged", "all"))
    p_pr.add_argument("--output", required=True, help="Output JSON file path.")
    p_pr.set_defaults(func=cmd_pr_snapshot)

    p_cnt = sub.add_parser("audit-counts", help="Audit live corpus counts vs. manuscript and vault mirrors.")
    p_cnt.add_argument("--repo-root", required=True, help="Path to iconocracy-corpus checkout.")
    p_cnt.add_argument("--manuscrito-dir", default="tese/manuscrito", help="Relative path to canonical manuscript dir.")
    p_cnt.add_argument("--output", required=True, help="Output JSON file path.")
    p_cnt.set_defaults(func=cmd_audit_counts)

    p_js = sub.add_parser("verify-jsonl", help="Validate JSONL parsing, conflict markers, and ID uniqueness.")
    p_js.add_argument("--jsonl", required=True, help="Path to JSONL file.")
    p_js.add_argument("--id-field", default="item_id", help="Unique ID field name (empty string to skip).")
    p_js.add_argument("--expected-count", type=int, help="Optional expected valid record count.")
    p_js.add_argument("--output", required=True, help="Output JSON file path.")
    p_js.set_defaults(func=cmd_verify_jsonl)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

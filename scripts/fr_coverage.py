#!/usr/bin/env python3
"""
fr_coverage.py — FR ↔ test tracking for Lean-SDD.

Each FR contract block may declare a `tests:` list of Go test function names that
cover it (see schema/fr-contract-schema.json). This script runs `go test -json
./...` once, maps every declared test to its actual outcome (pass / fail / skip /
not-found), and prints a per-FR matrix:

    FR file → # declared tests → status (PASS / FAIL / MISSING / NO TEST)

- PASS    : all declared tests ran and passed
- FAIL    : at least one declared test failed
- MISSING : a declared test name wasn't found in the run (stale mapping)
- NO TEST : the FR declares no tests (coverage gap)

Advisory by default (exit 0). `--strict` exits 1 when any FR is FAIL or MISSING
(a declared test that fails or has gone missing is a real regression); NO TEST
stays advisory so unfinished coverage never blocks the gate on its own.

Reuse an existing run instead of shelling out with `--json-file <path>` (feed it
the output of `go test -json ./...`).

Run from the project root:
  python3 scripts/leansdd/fr_coverage.py             # advisory (exit 0)
  python3 scripts/leansdd/fr_coverage.py --strict     # exit 1 on FAIL/MISSING
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import yaml

import leansdd_common as lc


def go_test_results(json_file: str | None) -> tuple[dict[str, str], str | None]:
    """Return {test_name: worst_outcome} and an optional build-error string."""
    if json_file:
        stream = Path(json_file).read_text().splitlines()
    else:
        proc = subprocess.run(
            ["go", "test", "-json", "./..."],
            capture_output=True, text=True,
        )
        stream = proc.stdout.splitlines()
        # A build failure prints to stderr and yields no per-test events.
        if proc.returncode != 0 and not any('"Test"' in ln for ln in stream):
            return {}, (proc.stderr.strip() or "go test failed to build")

    rank = {"skip": 0, "pass": 1, "fail": 2}  # worst wins
    results: dict[str, str] = {}
    for line in stream:
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        name, action = ev.get("Test"), ev.get("Action")
        if not name or action not in rank:
            continue
        if name not in results or rank[action] > rank[results[name]]:
            results[name] = action
    return results, None


def fr_status(declared: list[str], results: dict[str, str]) -> tuple[str, list[str]]:
    """Return (status, notes) for one FR's declared tests."""
    if not declared:
        return "NO TEST", []
    failed = [t for t in declared if results.get(t) == "fail"]
    missing = [t for t in declared if t not in results]
    if failed:
        return "FAIL", [f"fail: {t}" for t in failed] + [f"missing: {t}" for t in missing]
    if missing:
        return "MISSING", [f"missing: {t}" for t in missing]
    return "PASS", []


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--strict", action="store_true", help="exit 1 on any FAIL or MISSING FR")
    ap.add_argument("--json-file", help="reuse `go test -json` output from a file instead of running it")
    args = ap.parse_args()

    r = lc.root()
    cfg = lc.load_config(r)
    results, build_err = go_test_results(args.json_file)
    if build_err:
        print("fr-coverage: cannot evaluate — go test did not build:\n" + build_err)
        return 1 if args.strict else 0

    rows, n_fail, n_missing, n_notest, n_tested = [], 0, 0, 0, 0
    for f in lc.fr_files(r, cfg):
        raw = lc.extract_contract(f.read_text())
        if not raw:
            continue
        c = yaml.safe_load(raw) or {}
        declared = c.get("tests") or []
        covers = c.get("covers") or []
        status, notes = fr_status(declared, results)
        if status == "FAIL":
            n_fail += 1
        elif status == "MISSING":
            n_missing += 1
        elif status == "NO TEST":
            n_notest += 1
        else:
            n_tested += 1
        rows.append((f.name, covers, len(declared), status, notes))

    icon = {"PASS": "✓", "FAIL": "✗", "MISSING": "?", "NO TEST": "·"}
    print("Lean-SDD FR test coverage\n")
    print(f"  {'FR file':<34}{'cover':>6}{'tests':>7}  status")
    print(f"  {'-'*34}{'-'*6}{'-'*7}  {'-'*8}")
    for name, covers, ntests, status, notes in rows:
        print(f"  {name:<34}{len(covers):>6}{ntests:>7}  {icon[status]} {status}")
        for note in notes:
            print(f"  {'':<47}↳ {note}")
    total = len(rows)
    print(
        f"\nSummary: {total} FRs | {n_tested} passing | {n_notest} without tests | "
        f"{n_fail} failing | {n_missing} missing"
    )

    if args.strict and (n_fail or n_missing):
        print("fr-coverage: FAIL (declared tests failing or missing)")
        return 1
    print("fr-coverage: OK" + ("" if not n_notest else f" (advisory: {n_notest} FR without tests)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

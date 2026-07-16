#!/usr/bin/env python3
"""
coverage_gate.py — statement coverage ratchet: a tracked package's coverage may
only go UP.

A machine-checkable "new behaviour must be tested" gate: adding an untested code
path to a tracked package lowers its % and turns the gate red — exactly the
"shipped code with no test" miss we want to catch at the moment of change, not as
a periodic audit that accrues debt.

Two tiers (scripts/leansdd/coverage.baseline.json, path configurable via
`coverage_baseline` in leansdd.config.json):
  - "packages"  : LOAD-BEARING floors (the domain/service + auth layers).
                  STRICT — any drop below the recorded floor fails the build.
                  NO EPSILON: the whole point of a ratchet is that it cannot
                  quietly decay one hundredth of a percent at a time.
  - "advisory"  : HOLLOW floors (thin wiring / DB-only packages) where a coverage
                  percentage is noise (e.g. cmd/* tool wiring, a DB package only
                  exercised under //go:build integration). Reported for
                  visibility and a soft warning on regression, but it does NOT
                  gate — so the teeth stay on the logic layer instead of
                  pretending a 0%-ish floor is meaningful.

Baselines = state on the day a floor is blessed (no retroactive debt); the gate
catches *new* regressions. Lock in a gain — or re-bless after moving a package
between tiers — with `--update`.

Only packages that HAVE *_test.go files are tracked (see tested_pkgs): the default
`go test` run skips //go:build integration files, so this ratchet is DB-free and
runs inside `make check` without Postgres/MySQL/etc. Gate the integration tier
separately if your project has one.

The Go module name is parsed from `go.mod` at runtime (not hardcoded) so this
script works unmodified in any Go repo it's installed into.

Run from the project root:
  python3 scripts/leansdd/coverage_gate.py            # check (exit 1 on a hard regression)
  python3 scripts/leansdd/coverage_gate.py --update   # bless current numbers as the new floors
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import leansdd_common as lc


def go_module(r: Path) -> str:
    gomod = r / "go.mod"
    if not gomod.is_file():
        sys.exit(f"coverage_gate: no go.mod found at {gomod} — this gate requires a Go module")
    m = re.search(r"^module\s+(\S+)", gomod.read_text(), re.MULTILINE)
    if not m:
        sys.exit(f"coverage_gate: could not parse a `module` line from {gomod}")
    return m.group(1)


def tested_pkgs(r: Path, module: str) -> list[str]:
    out = subprocess.run(
        ["go", "list", "./..."], cwd=r, capture_output=True, text=True, check=True
    ).stdout.split()
    prefix = module + "/"
    pkgs = []
    for imp in out:
        rel = imp[len(prefix):] if imp.startswith(prefix) else imp
        if list((r / rel).glob("*_test.go")):
            pkgs.append("./" + rel)
    return sorted(pkgs)


def measure(r: Path, module: str, pkgs: list[str]) -> dict[str, float]:
    if not pkgs:
        return {}
    prefix = re.escape(module + "/")
    cov_re = re.compile(prefix + r"(\S+)\s+\S+\s+coverage:\s+([\d.]+)% of statements")
    nocov_re = re.compile(prefix + r"(\S+)\s+\S+\s+coverage:\s+\[no statements\]")
    res = subprocess.run(
        ["go", "test", "-short", "-cover", "-count=1", *pkgs],
        cwd=r,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        sys.stdout.write(res.stdout)
        sys.stderr.write(res.stderr)
        sys.exit("coverage_gate: `go test` failed — fix tests before the coverage gate")
    cov = {}
    for line in res.stdout.splitlines():
        m = cov_re.search(line)
        if m:
            cov["./" + m.group(1)] = float(m.group(2))
            continue
        m = nocov_re.search(line)
        if m:
            cov["./" + m.group(1)] = 0.0
    return cov


def baseline_path(r: Path, cfg: dict) -> Path:
    return r / cfg["coverage_baseline"]


def load_baseline(path: Path) -> dict:
    if not path.is_file():
        return {"packages": {}, "advisory": {}}
    data = json.loads(path.read_text())
    data.setdefault("packages", {})
    data.setdefault("advisory", {})
    return data


def do_update(r: Path, module: str, path: Path, base: dict) -> None:
    hard, soft = base["packages"], base["advisory"]
    cov = measure(r, module, tested_pkgs(r, module))
    # Re-bless the floors of packages already assigned to a tier; leave the tier
    # assignment (which package is load-bearing vs advisory) to a human edit.
    new_hard = {p: cov.get(p, hard[p]) for p in hard}
    new_soft = {p: cov.get(p, soft[p]) for p in soft}
    payload = {
        "_comment": base.get("_comment", ""),
        "packages": new_hard,
        "advisory": new_soft,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(f"coverage_gate: baselines re-blessed ({len(new_hard)} hard, {len(new_soft)} advisory)")
    untracked = sorted(set(cov) - set(hard) - set(soft))
    if untracked:
        print("  untracked (assign to a tier in coverage.baseline.json to track):")
        for p in untracked:
            print(f"    {cov[p]:5.1f}%  {p}")


def main() -> int:
    r = lc.root()
    cfg = lc.load_config(r)
    module = go_module(r)
    path = baseline_path(r, cfg)
    base = load_baseline(path)

    if "--update" in sys.argv:
        do_update(r, module, path, base)
        return 0

    hard, soft = base["packages"], base["advisory"]
    cov = measure(r, module, tested_pkgs(r, module))

    failures = []
    print("== coverage ratchet — load-bearing (strict, no epsilon) ==")
    for pkg in sorted(hard):
        floor = hard[pkg]
        now = cov.get(pkg)
        if now is None:
            failures.append(f"  MISSING  {pkg}: floor {floor:.1f}% but not measured (renamed/removed?)")
            print(f"  ✗  {pkg}: MISSING (floor {floor:.1f}%)")
            continue
        if now < floor:
            failures.append(f"  {pkg}: {now:.1f}% < floor {floor:.1f}%")
            print(f"  ✗  {pkg}: {now:.1f}% < floor {floor:.1f}%")
        else:
            print(f"  ✓  {pkg}: {now:.1f}% (floor {floor:.1f}%)")

    if soft:
        print("== advisory — reported only (not gated) ==")
        for pkg in sorted(soft):
            floor = soft[pkg]
            now = cov.get(pkg)
            if now is None:
                print(f"  ?  {pkg}: MISSING (was {floor:.1f}%)")
                continue
            note = "  ↓ regressed (advisory)" if now < floor else ""
            flag = "warn" if now < floor else "ok  "
            print(f"  {flag} {pkg}: {now:.1f}% (was {floor:.1f}%){note}")

    # Surface tested packages not tracked in either tier, so a new tested package
    # can't slip in untracked and silently accrue debt.
    untracked = sorted(set(cov) - set(hard) - set(soft))
    if untracked:
        print("== untracked tested packages (assign a tier + `make cover-update`) ==")
        for pkg in untracked:
            print(f"  +  {pkg}: {cov[pkg]:.1f}%")

    if failures:
        print(
            "\ncoverage_gate: FAIL — load-bearing coverage regressed; add a test for "
            "the new behaviour (or `make cover-update` if the drop is intentional):"
        )
        print("\n".join(failures))
        return 1
    print("\ncoverage_gate: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())

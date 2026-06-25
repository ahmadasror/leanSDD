#!/usr/bin/env python3
"""
spec_drift.py — advisory FR↔code drift check.

  1. endpoints[] — every FR-declared endpoint must be registered in the routes
     file(s). The default extractor understands Go + Gin groups; override
     `routes_files` / regexes in leansdd.config.json for another framework.
  2. db.writes[] — every FR-declared table must exist in a migration.

Exit code is ALWAYS 0 (advisory, not a gate).

Run from the project root:  python3 scripts/leansdd/spec_drift.py
"""
import re
import sys

import yaml

import leansdd_common as lc

GROUP_RE = re.compile(r'(\w+)\s*:?=\s*(\w+)\.Group\("([^"]*)"\)')
ROUTE_RE = re.compile(r'(\w+)\.(GET|POST|PUT|PATCH|DELETE)\(\s*"([^"]*)"')
CREATE_TABLE_RE = re.compile(r"CREATE TABLE\s+(?:IF NOT EXISTS\s+)?[\"`]?(\w+)", re.I)


def norm(p: str) -> str:
    p = re.sub(r"\{[^}]+\}", "*", p)  # {id} -> *
    p = re.sub(r":[^/]+", "*", p)      # :id  -> *
    return p.rstrip("/") if len(p) > 1 else p


def registered_routes(r, cfg) -> set[tuple[str, str]]:
    routes: set[tuple[str, str]] = set()
    for rf in cfg["routes_files"]:
        f = r / rf
        if not f.is_file():
            continue
        src = f.read_text()
        prefix = {cfg["engine_var"]: ""}
        groups = GROUP_RE.findall(src)
        for _ in range(len(groups) + 1):  # resolve nested groups
            for child, parent, arg in groups:
                if parent in prefix and child not in prefix:
                    prefix[child] = prefix[parent] + arg
        for var, method, frag in ROUTE_RE.findall(src):
            routes.add((method, norm(prefix.get(var, "") + frag)))
    return routes


def migration_tables(r, cfg) -> set[str]:
    out: set[str] = set()
    for sql in r.glob(cfg["migrations_glob"]):
        out |= set(CREATE_TABLE_RE.findall(sql.read_text()))
    return out


def declared(r, cfg):
    endpoints, tables = [], []
    for fr in lc.fr_files(r, cfg):
        yaml_text = lc.extract_contract(fr.read_text())
        if not yaml_text:
            continue
        data = yaml.safe_load(yaml_text) or {}
        for ep in data.get("endpoints", []) or []:
            endpoints.append((fr.name, ep["method"], ep["path"]))
        for w in (data.get("db", {}) or {}).get("writes", []) or []:
            tables.append((fr.name, w["table"]))
    return endpoints, tables


def main() -> int:
    r = lc.root()
    cfg = lc.load_config(r)
    routes = registered_routes(r, cfg)
    endpoints, tables = declared(r, cfg)
    mtables = migration_tables(r, cfg)

    print(f"Routes registered: {len(routes)} | FR endpoints: {len(endpoints)} | FR tables: {len(tables)}\n")

    missing_ep = [(f, m, p) for f, m, p in endpoints if (m, norm(p)) not in routes]
    if missing_ep:
        print("⚠ endpoints declared in an FR but NOT found in the routes file:")
        for f, m, p in missing_ep:
            print(f"    {m:6} {p}   ({f})")
    elif endpoints:
        print("✓ every FR endpoint resolves to a registered route")

    missing_tbl = [(f, t) for f, t in tables if t not in mtables]
    if missing_tbl:
        print("\n⚠ tables declared in an FR but NOT found in any migration:")
        for f, t in missing_tbl:
            print(f"    {t}   ({f})")
    elif tables:
        print("✓ every FR table exists in a migration")

    covered = {(m, norm(p)) for _, m, p in endpoints}
    orphans = sorted(rt for rt in routes if rt not in covered and "/auth/" not in rt[1])
    if orphans:
        print(f"\nℹ {len(orphans)} registered route(s) not referenced by any FR (spec backlog):")
        for m, p in orphans:
            print(f"    {m:6} {p}")

    print("\n(advisory — exit 0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

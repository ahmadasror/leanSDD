#!/usr/bin/env python3
"""
validate_fr_contracts.py — hard gate.

Extract the `## Contract (machine-readable)` YAML block from every FR and validate
it against the contract schema. Exit non-zero on any schema violation.

Run from the project root:  python3 scripts/leansdd/validate_fr_contracts.py
"""
import json
import sys

import yaml
from jsonschema import Draft202012Validator

import leansdd_common as lc


def main() -> int:
    r = lc.root()
    cfg = lc.load_config(r)
    schema_path = r / cfg["schema"]
    if not schema_path.is_file():
        print(f"ERROR: schema not found at {schema_path}", file=sys.stderr)
        return 2
    validator = Draft202012Validator(json.loads(schema_path.read_text()))

    total = valid = invalid = no_block = 0
    for fr in lc.fr_files(r, cfg):
        total += 1
        rel = fr.relative_to(r).as_posix()
        yaml_text = lc.extract_contract(fr.read_text())
        if yaml_text is None:
            print(f"  - {rel} — no contract block")
            no_block += 1
            continue
        try:
            data = yaml.safe_load(yaml_text)
        except yaml.YAMLError as e:
            print(f"  ✗ {rel} — YAML error: {e}")
            invalid += 1
            continue
        errs = sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path))
        if not errs:
            print(f"  ✓ {rel}")
            valid += 1
        else:
            print(f"  ✗ {rel} — {len(errs)} schema error(s):")
            for e in errs[:6]:
                loc = ".".join(str(p) for p in e.absolute_path) or "<root>"
                print(f"      {loc}: {e.message}")
            invalid += 1

    print(f"\nSummary: total={total} valid={valid} invalid={invalid} no_block={no_block}")
    return 0 if invalid == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

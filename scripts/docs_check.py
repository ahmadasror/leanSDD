#!/usr/bin/env python3
"""
docs_check.py — docs coherence sentinel (language-agnostic).

ERRORS (fail the gate):
  - each FR contract block's `fr_file` matches its real path
  - each cross_links.adr_refs[] / sisters[] points to a file that exists
  - the ADR index (adr_dir/README.md) links resolve, and every NNN-*.md ADR file
    is listed (no missing, no dangling)
WARNINGS (informational):
  - FRs not listed in the docs README
  - ADR files referenced by no FR (orphan decisions)

Run from the project root:  python3 scripts/leansdd/docs_check.py
"""
import re
import sys

import yaml

import leansdd_common as lc

ADR_LINK_RE = re.compile(r"\(([0-9]{3,}-[^)]+\.md)\)")


def main() -> int:
    r = lc.root()
    cfg = lc.load_config(r)
    errors: list[str] = []
    warns: list[str] = []

    frs = lc.fr_files(r, cfg)

    # --- per-FR cross-link integrity ---
    referenced_adrs: set[str] = set()
    for fr in frs:
        rel = fr.relative_to(r).as_posix()
        yaml_text = lc.extract_contract(fr.read_text())
        if yaml_text is None:
            errors.append(f"{rel}: no contract block")
            continue
        try:
            data = yaml.safe_load(yaml_text) or {}
        except yaml.YAMLError as e:
            errors.append(f"{rel}: YAML error: {e}")
            continue
        if data.get("fr_file") != rel:
            errors.append(f"{rel}: contract fr_file='{data.get('fr_file')}' != actual '{rel}'")
        links = data.get("cross_links", {}) or {}
        for adr in links.get("adr_refs", []) or []:
            referenced_adrs.add(adr.split("/")[-1])
            if not (r / adr).is_file():
                errors.append(f"{rel}: adr_ref points to missing file '{adr}'")
        for sis in links.get("sisters", []) or []:
            if not (r / sis).is_file():
                errors.append(f"{rel}: sister points to missing file '{sis}'")

    # --- ADR index <-> files ---
    adr_dir = r / cfg["adr_dir"]
    if adr_dir.is_dir():
        adr_files = {p.name for p in adr_dir.glob("[0-9]*.md")}
        index = adr_dir / "README.md"
        if not index.is_file():
            errors.append(f"{cfg['adr_dir']}/README.md (ADR index) is missing")
        else:
            linked = set(ADR_LINK_RE.findall(index.read_text()))
            for f in sorted(adr_files - linked):
                errors.append(f"ADR {f} exists but is not listed in the ADR index")
            for f in sorted(linked - adr_files):
                errors.append(f"ADR index links to {f}, which does not exist")
        for f in sorted(adr_files - referenced_adrs):
            warns.append(f"ADR {f} is referenced by no FR")

    # --- docs README lists the FRs ---
    readme = r / cfg["docs_readme"]
    if readme.is_file():
        text = readme.read_text()
        for fr in frs:
            if fr.name not in text:
                warns.append(f"FR {fr.name} not listed in {cfg['docs_readme']}")

    if errors:
        print("✗ docs coherence — ERRORS:")
        for e in errors:
            print(f"    {e}")
    else:
        print("✓ docs coherence — cross-links + ADR index aligned")
    if warns:
        print("\nℹ warnings:")
        for w in warns:
            print(f"    {w}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

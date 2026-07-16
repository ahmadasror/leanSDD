"""
leansdd_common.py — shared helpers for the Lean-SDD checkers.

Config: an optional `leansdd.config.json` at the project root overrides the
defaults below. Paths are relative to the project root (CWD, or $LEANSDD_ROOT).
Modules auto-detect as the subdirectories of `fr_root` unless listed explicitly.
"""
import json
import os
import re
from pathlib import Path

DEFAULTS = {
    "fr_root": "docs/fr",
    "schema": "docs/fr/_contract-schema.json",
    "adr_dir": "docs/architecture/adr",
    "docs_readme": "docs/README.md",
    "modules": None,  # None = auto-detect subdirs of fr_root
    # Drift extraction (defaults assume a Go + Gin backend — override per project):
    "routes_files": ["internal/router/routes.go"],
    "migrations_glob": "internal/database/migrations/*.up.sql",
    "engine_var": "r",  # the *gin.Engine variable name in the routes file
    # Coverage ratchet (scripts/leansdd/coverage_gate.py) baseline location:
    "coverage_baseline": "scripts/leansdd/coverage.baseline.json",
}

# Matches a `## Contract (machine-readable)` heading (optionally numbered),
# any preamble lines, then the first ```yaml fenced block.
CONTRACT_RE = re.compile(
    r"^##\s+(?:\d+\.\s+)?Contract\s+\(machine-readable\)[^\n]*\n"
    r"(?:[^\n]*\n)*?```yaml\n(.*?)\n```",
    re.IGNORECASE | re.MULTILINE | re.DOTALL,
)

SKIP_NAMES = ("README.md", "index.md")


def root() -> Path:
    return Path(os.environ.get("LEANSDD_ROOT", ".")).resolve()


def load_config(r: Path) -> dict:
    cfg = dict(DEFAULTS)
    f = r / "leansdd.config.json"
    if f.is_file():
        cfg.update(json.loads(f.read_text()))
    return cfg


def modules(r: Path, cfg: dict) -> list[str]:
    if cfg.get("modules"):
        return list(cfg["modules"])
    fr = r / cfg["fr_root"]
    if not fr.is_dir():
        return []
    return sorted(p.name for p in fr.iterdir() if p.is_dir())


def fr_files(r: Path, cfg: dict) -> list[Path]:
    out: list[Path] = []
    fr = r / cfg["fr_root"]
    for m in modules(r, cfg):
        d = fr / m
        if d.is_dir():
            out += [f for f in sorted(d.glob("**/*.md")) if f.name not in SKIP_NAMES]
    return out


def extract_contract(text: str) -> str | None:
    m = CONTRACT_RE.search(text)
    return m.group(1) if m else None

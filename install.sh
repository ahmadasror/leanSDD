#!/usr/bin/env bash
# Bootstrap Lean-SDD into a target project.
#
#   ./install.sh <target-project-dir> [module-name]
#
# Copies the checkers, schema, templates, and the method doc into the target,
# without overwriting anything that already exists. Prints the Makefile targets
# to paste and the next steps. Idempotent.
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${1:?usage: ./install.sh <target-project-dir> [module-name]}"
MODULE="${2:-}"

cp_safe() { # cp_safe <src> <dest>
  if [ -e "$2" ]; then echo "  skip  $2 (exists)"; else mkdir -p "$(dirname "$2")"; cp "$1" "$2"; echo "  copy  $2"; fi
}

echo "Installing Lean-SDD into: $DEST"
mkdir -p "$DEST/scripts/leansdd" "$DEST/docs/fr" "$DEST/docs/architecture/adr" "$DEST/docs/templates"

for f in leansdd_common validate_fr_contracts docs_check spec_drift coverage_gate fr_coverage; do
  cp_safe "$SRC/scripts/$f.py" "$DEST/scripts/leansdd/$f.py"
done
cp_safe "$SRC/scripts/requirements.txt" "$DEST/scripts/leansdd/requirements.txt"
cp_safe "$SRC/scripts/coverage.baseline.json" "$DEST/scripts/leansdd/coverage.baseline.json"
cp_safe "$SRC/schema/fr-contract-schema.json" "$DEST/docs/fr/_contract-schema.json"
cp_safe "$SRC/templates/fr.md"  "$DEST/docs/templates/fr.md"
cp_safe "$SRC/templates/adr.md" "$DEST/docs/templates/adr.md"
cp_safe "$SRC/methodology/lean-sdd.md" "$DEST/docs/sdd-workflow.md"
cp_safe "$SRC/leansdd.config.example.json" "$DEST/leansdd.config.json"

if [ ! -e "$DEST/docs/architecture/adr/README.md" ]; then
  printf '# Architecture Decision Log\n\nOne decision per file: `NNN-<title>.md` (template: `docs/templates/adr.md`).\n\n| ADR | Title | Status |\n|---|---|---|\n' > "$DEST/docs/architecture/adr/README.md"
  echo "  init  $DEST/docs/architecture/adr/README.md"
fi

if [ -n "$MODULE" ]; then
  mkdir -p "$DEST/docs/fr/$MODULE/active" "$DEST/docs/fr/$MODULE/done" "$DEST/docs/fr/$MODULE/todo"
  touch "$DEST/docs/fr/$MODULE/done/.gitkeep" "$DEST/docs/fr/$MODULE/todo/.gitkeep"
  echo "  init  $DEST/docs/fr/$MODULE/{active,done,todo}/"
fi

cat <<EOF

Done. Next steps:
  1. pip install -r $DEST/scripts/leansdd/requirements.txt   # pyyaml + jsonschema
  2. Edit $DEST/leansdd.config.json (routes_files / migrations_glob for your stack).
  3. Paste these targets into your Makefile:

------------------------------------------------------------------
$(cat "$SRC/Makefile.snippet")
------------------------------------------------------------------

  4. Write your first FR from docs/templates/fr.md, then: make docs-check
EOF

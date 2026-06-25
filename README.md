# Lean SDD

A **lean, spec-driven development** workflow you can drop into any project in a
few minutes. It keeps the one piece of "specs" that pays for itself — a
**machine-readable contract per feature** that tooling checks against your code —
and makes everything else (PRD, formal design, API specs, test scenarios)
optional.

> Distilled from a production setup into a generic, reusable toolkit.

## The idea in 30 seconds

For a **non-trivial feature** you land 3 artifacts:

1. **FR + contract block** — a markdown file with a `## Contract (machine-readable)`
   YAML block describing the endpoints and tables the feature owns.
2. **ADR** — only when a decision is non-obvious.
3. **Tests green.**

Then three checkers keep docs and code honest:

| Check | Kind | Asserts |
|---|---|---|
| `make spec-validate` | **gate** | every contract block is schema-valid |
| `make docs-check` | **gate** | contract `fr_file` matches its path · `adr_refs`/`sisters` resolve · the ADR index ↔ ADR files are in sync (+ runs the gate above and the advisory drift below) |
| `make spec-drift` | advisory | every declared endpoint exists in your routes file · every declared table exists in a migration |

Code-first is fine — write the code, pair the FR in the same commit. Trivial
changes (copy, refactor, dep bump) skip the FR.

Read the full method: [`methodology/lean-sdd.md`](methodology/lean-sdd.md).

## Quick start

```bash
# from your project root:
git clone https://github.com/ahmadasror/leanSDD /tmp/leanSDD
/tmp/leanSDD/install.sh . <module-name>          # e.g. ./install.sh . billing
pip install -r scripts/leansdd/requirements.txt  # pyyaml + jsonschema
# edit leansdd.config.json (routes_files / migrations_glob for your stack)
make docs-check
```

`install.sh` copies the checkers (`scripts/leansdd/`), the contract schema
(`docs/fr/_contract-schema.json`), the templates (`docs/templates/`), and the
method doc (`docs/sdd-workflow.md`) into your project without overwriting
anything, and prints the Makefile targets to paste.

## Write a feature spec

Copy `docs/templates/fr.md` to `docs/fr/<module>/active/fr-<feature>.md`, fill in
the prose, and complete the contract block at the bottom:

```yaml
fr_file: docs/fr/billing/active/fr-invoices.md
covers: [FR-INV-001, FR-INV-002]
endpoints:
  - { id: AC-INV-CREATE, method: POST, path: /api/v1/invoices, auth: { mode: session } }
db:
  writes:
    - { table: invoices, columns_declared: [id, customer_id, amount, status, created_at] }
cross_links:
  adr_refs: [docs/architecture/adr/001-money-as-integer-cents.md]
```

`make docs-check` then proves the block is valid, the cross-links resolve, and
the endpoint + table actually exist in your code.

## Configuration

Defaults assume a Go + Gin backend. Override in `leansdd.config.json`:

| key | default | meaning |
|---|---|---|
| `fr_root` | `docs/fr` | where FR modules live |
| `schema` | `docs/fr/_contract-schema.json` | contract schema |
| `adr_dir` | `docs/architecture/adr` | decision log |
| `docs_readme` | `docs/README.md` | doc map (for the "FR not listed" warning) |
| `modules` | auto | restrict to specific modules (else all subdirs of `fr_root`) |
| `routes_files` | `["internal/router/routes.go"]` | files the drift check scans for routes |
| `migrations_glob` | `internal/database/migrations/*.up.sql` | SQL scanned for `CREATE TABLE` |
| `engine_var` | `r` | the Gin engine variable in the routes file |

The **schema** and **coherence** checks are language-agnostic. Only `spec_drift.py`
is framework-flavored (Gin); point `routes_files` at your router and adjust the
regexes inside it for another stack, or just rely on the two gates.

## Repository layout

```
leanSDD/
  methodology/lean-sdd.md          # the method
  schema/fr-contract-schema.json   # the contract block schema
  templates/{fr,adr}.md            # FR + ADR templates
  scripts/
    leansdd_common.py              # config + shared helpers
    validate_fr_contracts.py       # schema gate
    docs_check.py                  # coherence gate
    spec_drift.py                  # advisory FR↔code drift
  leansdd.config.example.json
  Makefile.snippet                 # targets to paste
  install.sh                       # bootstrap into a project
  examples/txsurvey.md             # a real adoption walkthrough
```

## License

MIT — see [LICENSE](LICENSE).

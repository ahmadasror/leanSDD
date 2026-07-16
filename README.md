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
| `make cover-check` | **gate** | tracked Go packages' statement coverage only ever goes up (ratchet, no epsilon) |
| `make fr-coverage` | advisory (`STRICT=1` to gate) | every FR's declared `tests:` actually pass in `go test -json ./...` |
| `make check` | **umbrella** | chains all of the above (rc-accumulated — one failure doesn't hide another) |

Code-first is fine — write the code, pair the FR in the same commit. Trivial
changes (copy, refactor, dep bump) skip the FR.

### Coverage ratchet (`cover-check` / `cover-update`)

`scripts/leansdd/coverage_gate.py` runs `go test -short -cover` on every Go
package that has a `*_test.go` file and checks its statement coverage against a
floor recorded in `scripts/leansdd/coverage.baseline.json`. Two tiers:

- `packages` — load-bearing (domain/service/auth layers): **strict**, no
  epsilon, coverage may only go up. A drop fails `cover-check`.
- `advisory` — thin wiring / DB-only packages where a % is noise: reported, not
  gated.

Bootstrap: the shipped baseline is an empty scaffold
(`{"packages": {}, "advisory": {}}`). After you have some tests, run
`make cover-update` to bless the current numbers as floors, then hand-move each
package into `packages` (load-bearing) or `advisory` (noise) in the JSON. Any
tested package left unassigned shows up under "untracked tested packages" in
`cover-check`'s output as a nudge to file it into a tier. Re-run
`make cover-update` any time you intentionally raise (or accept lowering, after
moving a package to `advisory`) a floor.

The Go module name is read from `go.mod` at runtime, so the script needs no
per-project edits.

### FR ↔ test traceability (`fr-coverage`)

`scripts/leansdd/fr_coverage.py` runs `go test -json ./...` once and cross-checks
every FR contract's `tests:` array (Go test function names, an optional sibling
of `covers:` — see the schema) against the actual PASS/FAIL/skip outcome,
printing a per-FR matrix with a `PASS` / `FAIL` / `MISSING` (declared test not
found — stale mapping) / `NO TEST` (no `tests:` declared) status.

Advisory by default (exit 0) — `NO TEST` never blocks the gate, since coverage is
expected to be incremental. Pass `--strict` (or `make fr-coverage STRICT=1`) to
fail on `FAIL`/`MISSING`, which are real regressions (a test that used to pass
now fails, or was renamed/deleted without updating the FR). Reuse an existing
`go test -json` run with `--json-file <path>` instead of shelling out again.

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
tests:
  - TestCreateInvoice_ValidAmount_Created
  - TestCreateInvoice_NegativeAmount_Rejected
```

`tests:` is optional — declare the Go test function names that exercise this FR
and `make fr-coverage` will track them against real `go test` results.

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
| `coverage_baseline` | `scripts/leansdd/coverage.baseline.json` | ratchet floors read/written by `coverage_gate.py` |

The **schema** and **coherence** checks are language-agnostic. Only `spec_drift.py`
is framework-flavored (Gin); point `routes_files` at your router and adjust the
regexes inside it for another stack, or just rely on the two gates.
`coverage_gate.py` and `fr_coverage.py` are Go-specific (they shell out to
`go test`) but not framework-flavored — no config beyond the baseline path.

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
    coverage_gate.py               # coverage ratchet gate (Go)
    coverage.baseline.json         # empty scaffold — populate with `make cover-update`
    fr_coverage.py                 # FR↔test traceability (Go)
  leansdd.config.example.json
  Makefile.snippet                 # targets to paste
  install.sh                       # bootstrap into a project
  examples/txsurvey.md             # a real adoption walkthrough
```

## License

MIT — see [LICENSE](LICENSE).

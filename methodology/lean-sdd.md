# Lean SDD — the method

A solo-/small-team cut of spec-driven development. The premise: a heavyweight
spec pipeline (PRD → architecture → FR → API spec → test scenarios → blocking
drift gates → status rollups) is too much ceremony for most teams, but *zero*
spec is how code and intent silently drift apart. Lean SDD keeps the one piece
that pays for itself — a **machine-readable contract per feature** — and makes
everything else optional.

## Mantra

**Document as contract · code as truth · tests as the drift detector.**

## The 3 mandatory artifacts (per non-trivial feature)

1. **FR with a machine-readable contract block** — a markdown file under
   `docs/fr/<module>/<partition>/fr-<feature>.md` ending in a
   `## Contract (machine-readable)` YAML block (validated against
   `docs/fr/_contract-schema.json`). The prose is for humans; the YAML block is
   for the drift checker.
2. **ADR** for any non-obvious decision — `docs/architecture/adr/NNN-<title>.md`.
3. **Tests green** — your project's test command.

PRD, formal architecture docs, API specs, and exhaustive test-scenario docs are
**on-demand**, not gated. Trivial changes (copy tweaks, refactors, dep bumps)
skip the FR entirely.

## Authoring direction: code-first is fine

Write the code, then land the **FR + contract block in the same commit (or the
immediate follow-up)**. The drift checker verifies *that pairing* — it does not
demand spec-before-code.

## The contract block

It is the only part the tooling parses. Minimum useful shape:

```yaml
fr_file: docs/fr/<module>/active/fr-<feature>.md   # must match this file's path
covers: [FR-XXX-001, FR-XXX-002]                   # the requirement ids
endpoints:                                          # checked against the routes file
  - { id: AC-XXX-CREATE, method: POST, path: /api/v1/..., auth: { mode: session } }
db:
  writes:                                           # checked against migrations
    - { table: <table>, columns_declared: [id, ...] }
cross_links:
  adr_refs: [docs/architecture/adr/NNN-*.md]        # must resolve
  sisters:  [docs/fr/<module>/active/fr-*.md]       # must resolve
```

> **YAML gotcha**: write each endpoint in **block style** (as the template does) so
> a `path` containing `{param}` is a plain scalar. If you use inline-flow
> (`- { ... }`), **quote** any path with braces — `path: "/api/v1/x/{id}"` — because
> a bare `{` opens a flow mapping and won't parse.

## Partitions (lean compaction)

Each module's FRs live in `active/`, `done/`, `todo/`. Move a file between them
with a plain `git mv` — no tooling required.

- **active/** — the FR is the contract for live code. Drift here matters.
- **done/** — shipped and stable; kept for traceability.
- **todo/** — a stub or draft; not yet a contract.

(A flat `docs/fr/<module>/*.md` layout works too — the checkers glob recursively.)

## The three checks

| Command | Kind | What it asserts |
|---|---|---|
| `validate_fr_contracts.py` | **gate** | every contract block is schema-valid |
| `docs_check.py` | **gate** | `fr_file` matches its path; `adr_refs`/`sisters` resolve; ADR index ↔ ADR files are in sync |
| `spec_drift.py` | advisory | every declared endpoint exists in the routes file; every declared table exists in a migration |

Wire them into your build (see `Makefile.snippet`) as `make docs-check` (runs all
three; gates fail the build, drift stays advisory).

## Definition of done (non-trivial feature)

- [ ] tests green
- [ ] FR exists with a `## Contract` block
- [ ] `make spec-validate` passes (schema)
- [ ] `make docs-check` passes (coherence)
- [ ] ADR written if a non-obvious decision was made

## When to reach for the heavy artifacts (on-demand only)

| Moment | Artifact |
|---|---|
| Fuzzy requirements / need user-flow discovery | a PRD (free-form) |
| A real architecture fork (storage, topology, security) | an ADR |
| Many test cases worth enumerating before coding | test scenarios |

If you never hit those moments for a feature, you never write those docs.

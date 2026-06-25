# Example adoption — a Go + React survey app

A real walkthrough of how Lean-SDD was applied to a small Go (Gin) + React SPA
product, code-first.

## Layout

```
docs/
  sdd-workflow.md                       # the method (from methodology/lean-sdd.md)
  README.md                             # doc map
  fr/
    _contract-schema.json
    survey/
      active/  fr-auth.md  fr-forms.md  fr-runner.md  fr-results.md
      done/    todo/
  architecture/
    adr/  README.md  001-…  002-…  003-…  004-…
  templates/  fr.md  adr.md
leansdd.config.json                     # modules:["survey"], Gin routes/migrations
```

## What the backfill looked like

The app was built first (auth, form builder, public runner, analytics), then four
FRs were written to seed traceability — one per coherent surface:

| FR | Surface | Endpoints |
|---|---|---|
| `fr-auth` | Google sign-in + session | 4 |
| `fr-forms` | forms · questions · logic-rule CRUD · publish | 15 |
| `fr-runner` | public fetch + logic-aware submit | 2 |
| `fr-results` | responses · analytics · CSV | 4 |

`make docs-check` then reported **25/25 endpoints resolved to routes**, **6/6
tables found in migrations**, and a coherence warning that one ADR ("embed SPA /
subpath deploy") was referenced by no FR — which was fixed by linking it from the
runner FR (whose public-link construction the decision governs).

## A contract block from that app

```yaml
fr_file: docs/fr/survey/active/fr-runner.md
covers:
  - FR-RUN-001
  - FR-RUN-002
endpoints:
  - { id: AC-RUN-FETCH,  method: GET,  path: "/api/v1/public/forms/{slug}",           auth: { mode: public } }
  - { id: AC-RUN-SUBMIT, method: POST, path: "/api/v1/public/forms/{slug}/responses", auth: { mode: public } }
db:
  writes:
    - { table: responses, columns_declared: [id, form_id, completed, meta, submitted_at] }
    - { table: answers,   columns_declared: [id, response_id, question_id, value, created_at] }
cross_links:
  adr_refs:
    - docs/architecture/adr/001-dual-logic-engine.md
    - docs/architecture/adr/003-spa-embed-subpath-deploy.md
    - docs/architecture/adr/004-normalized-answers-jsonb-leaf.md
```

## Takeaways

- **Backfilling is cheap and worth it** — four tight FRs gave full endpoint↔route
  traceability for an existing codebase in well under an hour.
- **The advisory drift check is the payoff** — add a route, forget the FR, and
  `make spec-drift` lists it as unspecced; rename a table and the FR's `db.writes`
  no longer resolves.
- **The coherence gate catches link rot** — moved/renamed ADRs and FRs are caught
  before they become dangling references.

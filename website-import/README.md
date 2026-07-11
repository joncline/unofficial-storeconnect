# StoreConnect Website Import

Stand up a complete StoreConnect **store from an existing external website** — a partner's
customer site with no StoreConnect data yet — reproducing its catalog, media, taxonomy,
homepage/content, and storefront styling. Driven entirely by the Salesforce CLI (`sf`) and the
bundled data-model schema; no prior tooling pipeline required.

> **Starting from scratch is the point.** You need only the `sf` CLI, an authenticated
> StoreConnect org, and the schema in this folder. Everything else is here.

> Not the same as the sibling [`../site-migration/`](../site-migration/), which moves a store
> **between Salesforce orgs** (org→org / same-org fork). This folder is for building a *new*
> store from a *live website*.

> Unofficial tooling — not affiliated with or supported by StoreConnect.

## What it covers

The end-to-end process of turning a live website into a StoreConnect storefront: extracting the
source catalog + imagery, then building — in dependency order — the store record, taxonomy,
product categories, products + PricebookEntries, product/category media, inventory + suppliers,
left-side trait filters, content blocks, the homepage, and storefront styling. Plus the
field-level considerations that otherwise cost the most time, and how changes become visible (there is
**no** store-wide "Publish" action).

The import can target a **new store on its own domain** (the default) or fold the site **into an
existing store** — either mirrored at the root or under a subpath prefix. It's the same build with
a different `Path` per record; decide the target up front (`PLAYBOOK.md` §0).

## Working with an AI assistant

This folder is written to be driven by an AI coding assistant (e.g. Claude Code) — the docs exist
so the agent can **read, not introspect**.

**Orient the agent (reading order):**

1. **`CLAUDE.md`** — the brief: prerequisites, the two `sf` commands you need, and how to read
   the schema. (Claude Code loads it automatically when you open this folder; for other tools,
   point the agent at it explicitly.)
2. **`PLAYBOOK.md`** — the step-by-step process: source-site extraction, the 14-step build order,
   the field-level considerations table, theme/styling via store-record fields, and the make-it-visible
   model.
3. **`StoreConnect Schema.dbml`** — the authoritative field-level data model (65 tables, 161
   relationships). The agent looks up each object here for exact field names, picklist options,
   defaults, and foreign keys **before** creating any record.

**A good first prompt:**

> Read `CLAUDE.md` and `PLAYBOOK.md`. I want to migrate `<website URL>` into a new StoreConnect
> store on org `<sf alias>`. Extract the catalog to `catalog.json`, summarize the plan, and walk
> the build order — but don't write anything to the org until I approve each step.

**The intended loop — extract → confirm → build step-by-step → verify:**

- The agent **relies on these docs and the DBML first**, only confirming details against the live
  org (`sf sobject describe`) when a create is rejected.
- Every write goes through the two `sf` commands in `CLAUDE.md`, **query-before-create** so
  re-runs converge (idempotent).
- **You approve before any write.** Nothing touches an org without your go-ahead.
- After each step, the agent verifies with the per-step check in the build order (SOQL for the
  record; load the `/<path>` URL for the render).

## Prerequisites

- `sf` CLI authenticated to the **target** StoreConnect org.
- The target org has the **StoreConnect managed package** installed (namespace `s_c`; package ID
  for a blank org: `04tRE000002mWvhYAE`).
- `python3` (optional — for slug-sanitizing and driving batch loads from a staged `catalog.json`).

No proprietary tooling required.

## The two commands you need

**Read** — SOQL query:

```bash
sf data query --target-org my-org --query "SELECT Id, Name FROM s_c__Store__c"
```

**Write** — REST create (POST) / update (PATCH), body in a JSON file referenced with `@`:

```bash
sf api request rest "/services/data/v62.0/sobjects/Product2" --method POST --target-org my-org --body @product.json
```

Never use `sf org display` tokens in raw `curl` — they expire mid-run; `sf api request rest` /
`sf data query` refresh auth for you. Full detail (schema-reading, considerations) is in `CLAUDE.md` and
`PLAYBOOK.md`.

## Automated import — `scripts/import_site.py`

The build side of the playbook is automated. **`scripts/import_site.py`** imports a staged
`site.json` into an **existing store** under a `/{prefix}` namespace — idempotent, dry-run by
default, prefix-identifiable for rollback:

```bash
python3 scripts/import_site.py --site site.json                    # dry run (prints the plan)
python3 scripts/import_site.py --site site.json --execute           # write (content hidden)
python3 scripts/import_site.py --site site.json --execute --go-live # write + publish + nav
python3 scripts/import_site.py --site site.json --rollback --execute # remove the import
```

The input contract is [`SITE_SCHEMA.md`](SITE_SCHEMA.md); a worked example is
[`examples/site.example.json`](examples/site.example.json). Producing `site.json` (scraping) stays a
separate, site-specific step (see `PLAYBOOK.md §1`); for a brand-new store on its own domain, follow
`PLAYBOOK.md §2` instead of this tool.

## Docs

- `CLAUDE.md` — agent brief: prerequisites, the two `sf` commands, how to read the schema.
- `PLAYBOOK.md` — the full step-by-step process and field-level considerations (§6 = the tooling).
- `docs/solution-design.md` — the *why*: architecture, design decisions, and the StoreConnect
  platform constraints that shape them (plus a worked case study).
- `SITE_SCHEMA.md` — the `site.json` input contract for `import_site.py`.
- `StoreConnect Schema.dbml` — the StoreConnect data-model schema (source of truth for fields).
- `scripts/` — `import_site.py` (orchestrator), `build_sitemap.py`, `browser/` (CDP verify helpers) + `lib.py` (vendored `sf` helpers).

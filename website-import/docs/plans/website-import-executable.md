# Plan: `website-import` executable tooling — import a website into a subdirectory of an existing store

## Context

`website-import/` (in the `unofficial-storeconnect` repo) is currently a **docs-only** playbook for
turning an external website into a StoreConnect store. Its `PLAYBOOK.md` §0 already documents three
import targets — **A** new store+domain, **B** existing store at root, **C** existing store under a
subpath — but there is **no executable tooling**; a partner/agent must hand-run every `sf` call.

This plan builds the tooling for **target C (and B/A as the same code with a different prefix)**:
a partner or agent, starting from a staged JSON of a crawled site, idempotently creates the site's
catalog + content **into an existing store under a `/{prefix}/…` namespace**, with clean URLs,
scoped styling, and no collisions with the parent store. This is the genuine gap — site-migration's
tooling is org→org and its `--suffix` covers only some keys; **no `s_c__Route_Mapping__c` automation
exists anywhere**.

## Key design decisions (evidence-based)

1. **Vendor `lib.py`, don't cross-import.** Copy `site-migration/scripts/lib.py` verbatim to
   `website-import/scripts/lib.py` (one-line provenance header: `# Vendored from
   ../site-migration/scripts/lib.py — keep in sync`). Reason: the folder's CLAUDE.md/README promise
   "everything you need is here." `lib.py` is small (~325 lines), stable, and org-agnostic. The
   higher site-migration scripts read from a *source Salesforce org*, so they can't be called on our
   JSON input — only their **patterns** transfer.

2. **Paths: set the bare segment + nest under one `{prefix}` root. Do NOT hand-write prefixed
   paths.** Verified live: `s_c__Path__c` holds a single per-level segment (e.g. `metal-fabrication`,
   not `careers/metal-fabrication`); a top-level category's `s_c__Unique_Taxonomy_Path__c` =
   `Taxonomy-<id>:Path-<segment>`, while a *child* category's is `null`. So structure comes from the
   tree, and only **top-level** records compete in the unique namespace. Creating one `{prefix}` root
   and nesting everything beneath it makes the whole import collision-safe as long as no existing
   top-level record already has `Path == prefix` (a cheap preflight check). This applies to product
   categories (via `s_c__Product_Category_Hierarchy__c`), pages (via `s_c__Parent_Id__c`), and
   article-categories (via `s_c__Parent_Category_Id__c`).

3. **Prefix only the flat, org-wide-unique keys** with the `keyed(v) → {prefix}-{v}` helper (the
   `--suffix` idea from `deploy-store-content.py`, as a leading prefix so records scan together):
   `Product2.ProductCode` + `s_c__Slug__c`, `s_c__Page__c.s_c__Slug__c`, `s_c__Article__c.s_c__Slug__c`,
   `s_c__Media__c.s_c__Identifier__c`, `s_c__Content_Block__c.s_c__Identifier__c`,
   `s_c__Menu_Item__c.s_c__Identifier__c`. The prefixed value is BOTH the written value and the
   idempotency key.

4. **Single orchestrator, phase functions.** One `import_site.py` (not five scripts) = one command
   for partners; internal phase functions mirror each reused pattern, with `--only <phase>` /
   `--from <phase>` for retrying a single step. Dry-run is the default; `--execute` required to write;
   `--go-live` gates visibility.

## Files to add (all under `website-import/`)

```
scripts/
  lib.py            # vendored copy of site-migration/scripts/lib.py (+ import-specific helpers)
  import_site.py    # THE orchestrator: store+prefix select, validate, phased build, dry-run default
examples/
  site.example.json # minimal worked example (store select + category + product + page + redirect)
SITE_SCHEMA.md      # the site.json input contract (the partner-facing "API")
```

Update `website-import/README.md` + `PLAYBOOK.md §6` ("Turning this into tooling") to point at the
now-built `import_site.py` and `SITE_SCHEMA.md` instead of the sketched script list.

## `lib.py` additions (beyond the vendored functions)

Vendored unchanged: `sf_query`, `slugify`, `_sf_rest`, `create_record`, `update_record`,
`delete_record`, `push_store_variable`. Add:
- `resolve_store(org, id_or_path)` → selects `s_c__Store__c`; returns Id, `Taxonomy_Id`,
  `Pricebook_Id`, header/footer menu Ids, `Cache_Version`, currency. **Never** writes Path/domain/Default.
- `get_or_create(org, sobject, match, create, dry_run)` → the query-then-create idempotency
  primitive; in dry-run returns a `DRY_<key>` sentinel so downstream FK wiring still exercises.
- `ensure_junction(org, sobject, left_field, left_id, right_field, right_id, extra, dry_run)` →
  idempotent junction upsert that **omits `Name`** on POST (required for `s_c__Product_Media__c`,
  featured junctions).
- `head_verify(url)` → `curl -sI` HEAD check (dependency-free), for images before import.
- `provision_picklist_values(org, sobject, field, values, dry_run)` → the Tooling-API routine from
  `provision-content-templates.py`, generalized for `s_c__Content_Block__c.s_c__Template__c`.
- Prefix helpers: `norm_prefix`, `keyed(v, prefix)`, and a `MARKER = "website-import:{prefix}"`.

## `site.json` contract (documented in SITE_SCHEMA.md)

Every entity carries a stable partner-authored **`key`** (source-natural slug); keys are the join
graph (never array order). All `path` values are **bare source segments** (the tooling nests, never
hand-composes). Top level:
`store {org, id|path}`, `prefix`, `hold_until` (future date for safety), `css?`,
`categories[] {key,name,path,parent?,position,meta?}`, `products[] {code,slug,name,description,
categories[],primary_category,purchase_type,prices[{pricebook,price,buy_button_text?}],images[],
traits?}`, `article_categories[]`, `articles[]`, `pages[] {slug,title,path,parent?,body_markdown,
blocks[]}`, `content_blocks[] {identifier,template,content,featured_product_keys?,
featured_category_keys?,image?}`, `menu {attach_to,label,target}`, `redirects[] {from,to_key,type}`.
Entrypoint asserts `site.json` currency == store pricebook currency (hard abort otherwise).

## Build order (`import_site.py` phases — each idempotent, query-then-create)

0. **select_store** — resolve existing store by id/path; capture ids; assert no identity write.
1. **namespace containers** — one root `s_c__Product_Category__c` (Path=prefix, store's Taxonomy_Id);
   one landing `s_c__Page__c` (Slug=`{prefix}-home`, Path=prefix, no Parent_Id, Store_Id=store);
   optional article-category root. Preflight: abort if a top-level record already has Path==prefix.
2. **categories** — create each category (bare-segment Path, store taxonomy), then wire
   `s_c__Product_Category_Hierarchy__c` edges (`Parent_Id`/`Child_Id`/`Position`/`Primary_Parent`);
   roots attach to the namespace root. (pattern: `provision-categories.py::provision_hierarchy`)
3. **catalog** — `Product2` (prefixed ProductCode/Slug; `Available_On = hold_until` future;
   `Charge_Subscription=false` + `Purchase_Type='buy'` for buy products); `PricebookEntry` on the
   store's pricebook (currency-matched; per-PBE buy-button text); `s_c__Products_Product_Categories__c`
   links. (pattern: `migrate-catalog.py`)
4. **media** — HEAD-verify each URL, then `s_c__Media__c` (`File_Type='image'`, `Import_Url`, prefixed
   Identifier); `s_c__Product_Media__c` (no Name; hero Position=1); category hero via `Media_Id__c`.
5. **traits (optional)** — `Trait_Category → Trait_Type(Display_As_Filter) → Trait_Value → Trait`,
   reusing existing store trait categories/types by name.
6. **article categories + articles** — nested article-categories; `s_c__Article__c` (prefixed Slug,
   `Published=false`+`Publish_On=hold_until`), placed via `s_c__Articles_Article_Categories__c`.
7. **content blocks + pages** — `provision_picklist_values` for templates first; content blocks
   (prefixed Identifier) + featured junctions (`s_c__Content_Blocks_Products__c`,
   `s_c__Content_Blocks_Product_Categories__c` — note truncated `s_c__Cntnt_Blk_Id__c`); pages
   (prefixed Slug, bare Path, Parent_Id from key→landing) with bodies referencing blocks via
   `{{ all_content_blocks['<prefixed-id>'].render }}`; page↔block via `s_c__Content_Blocks_Pages__c`.
8. **scoped theme CSS** — splice site CSS into store `s_c__Custom_Styles__c` between
   `/* BEGIN website-import:{prefix} */ … /* END */` markers, all rules under a `.{prefix}` wrapper.
   Idempotent by marker replacement; never clobbers other CSS.
9. **route mappings (NEW)** — `s_c__Route_Mapping__c` per changed URL + explicit `redirects[]`:
   `s_c__From__c`, `s_c__To__c` (resolved prefixed target), `s_c__Status_Code__c` (default `301`),
   `s_c__sObject_Type__c`, `s_c__Store_Id__c`. Idempotency via a deterministic `s_c__sC_Id__c`
   (`{prefix}-route-{slugify(from)}`, a `unique` External ID); fall back to `(Store_Id, From)`.
10. **menu + go-live (`--go-live`)** — add ONE `s_c__Menu_Item__c` to the store's header/footer
    pointing at the landing page/root category; flip products `Available_On`→past, articles
    `Published=true`; bump store `s_c__Cache_Version__c`. Without `--go-live` everything exists,
    prefix-identifiable, future-dated/unlinked — invisible to shoppers, ready for review.

## Idempotency, safety, rollback

- **Idempotent**: every create via `get_or_create`/`ensure_junction` keyed on the prefixed natural
  key / `(Store_Id, Path)` / `(left_id, right_id)` / `sC_Id`. Re-runs converge.
- **Dry-run default**; `--execute` to write; one org write at a time (serial, no batching).
- **Live-store safety**: never write store identity fields; imports stay future-dated/unpublished and
  unlinked from nav until `--go-live`; everything prefix-identifiable.
- **State**: write `orgs/<org>/import-<prefix>.json` (store id + all key→Id maps), mirroring
  `category-map.json`, enabling re-runs and rollback.
- **rollback** (`--rollback`, dry-run default): delete in reverse dependency order everything
  prefix-identifiable (products `ProductCode LIKE '{prefix}-%'`, media/blocks/menu by Identifier,
  routes by `sC_Id LIKE`, pages/articles by Slug, categories under the root, strip the marked CSS
  region). Never touches the store, taxonomy, or pricebook records.

## Verification (end-to-end)

1. **Dry-run** with no flags → phase counts; confirm store was *selected* not created and no identity
   field appears in any planned write.
2. **Isolated `--execute`** into a sandbox/test store (no `--go-live`); SOQL-verify prefixed
   keys present+unique, products future-dated, store identity unchanged (pre/post snapshot).
3. **Collision assertion**: intersection of parent-store top-level Paths with `{prefix}` is empty.
4. **Re-run** → every phase reports exists, zero creates.
5. **`--go-live`** on the test store → load `https://<domain>/{prefix}`, a nested category, a product
   (card visible ⇒ Available_On past), a page, and an old→new URL (301 honored); confirm `.{prefix}`
   CSS applies and the parent site is visually unchanged.
6. **`--rollback`** rehearsal → all prefixed records gone, parent store untouched.

## One item to live-verify during implementation

The exact storefront URL composition for a **nested** category/page under the `{prefix}` root
(whether the browse URL renders as `/{prefix}/child` from the tree, and how/when
`s_c__Unique_Taxonomy_Path__c` populates for children — observed `null` in one org, version-
dependent). The nest-under-root design is safe regardless, but a 2-level nested create in a sandbox
should be loaded in a browser to confirm the composed URL before shipping. This is the only
unresolved behavior; it does not block the architecture.

## Critical files (patterns to reuse)

- `site-migration/scripts/lib.py` — vendor verbatim.
- `site-migration/scripts/deploy-store-content.py` — `keyed()`, `existing_by()`/`ensure()`, block
  media, picklist-skip patterns.
- `site-migration/scripts/provision-categories.py` — `provision_hierarchy`, `taxonomy_for_store`.
- `site-migration/scripts/migrate-catalog.py` — product/PBE/link idempotency, Available_On, buy-vs-sub.
- `site-migration/scripts/provision-content-templates.py` — Tooling-API picklist provisioning.
- `website-import/StoreConnect Schema.dbml` — authoritative field/picklist/FK reference.

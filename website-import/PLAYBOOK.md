# Website → StoreConnect migration — PLAYBOOK

The step-by-step process. Orientation, prerequisites, the two `sf` commands, and how to read the
schema are in `CLAUDE.md` — start there. This document is the working reference you consult step
by step.

---

## 0. Import target — decide this first

Before building, answer one question: **where does the imported site live?** It changes a handful
of steps below and nothing else — the build order is the same either way.

| Target | Store record | Paths | When |
|---|---|---|---|
| **A. New store + new domain** | **Create** `s_c__Store__c` (this doc's default) | bare source paths on a fresh store | the site becomes its own StoreConnect store |
| **B. Existing store, at the root** | **Select** the existing store | mirror source paths **verbatim** at the main domain | fold the site into a live store's top level |
| **C. Existing store, under a subpath** | **Select** the existing store | **prefix** every path (`{prefix}/…`) | add the site as a section of a live store |

**The mechanism is identical across all three — only the `Path` string differs** (fresh, bare, or
prefixed), so there is no separate runbook: follow §2 and apply the "into an existing store" notes
where marked. `Path` is the router — the storefront resolves `https://<domain>/<s_c__Path__c>` for
every content record.

**The decisive consideration (B vs. C): collision.** `s_c__Unique_Store_Path__c` (pages / articles
/ article-categories) and `s_c__Unique_Taxonomy_Path__c` (product-categories) are hard unique
constraints. A **subpath prefix (C) guarantees no collisions**; **root (B) requires the source
paths be disjoint** from what the existing store already serves — any duplicate path fails the
insert. Confirm B vs. C with the requester before writing.

**Whole-site (not just catalog) mirroring.** To reproduce an entire site's information
architecture, note that each content type carries its own `Path` (the URL) *and* a separate parent
pointer (the tree) — and they differ by type:

| Source thing | SC record | URL driver | Tree driver |
|---|---|---|---|
| Static page | `s_c__Page__c` | `s_c__Path__c` | `s_c__Parent_Id__c` (self-nest) |
| Blog / news post | `s_c__Article__c` | `s_c__Path__c` | none — placed via `s_c__Articles_Article_Categories__c` |
| Blog section / topic | `s_c__Article_Category__c` | `s_c__Path__c` | `s_c__Parent_Category_Id__c` (self-nest) |
| Shop category | `s_c__Product_Category__c` | `s_c__Path__c` | `s_c__Product_Category_Hierarchy__c` junction |

Crawl the source into a URL→record map, then create records **parent-first**, writing each source
URL path into the matching record's `Path`. Use `s_c__Route_Mapping__c` (`From`→`To`, `Status_Code`
`301`/`302`/`rewrite`) only for URLs that **change** or for legacy aliases — matching paths are
already served by `Path`.

---

## 1. Source-site extraction

Getting product/content data out of the source website.

- **Fetch:** try a direct fetch first. Many sites (Cloudflare / bot walls) return 403 — fall back
  to web search for catalog facts, or a **headless Chrome** DOM scrape (drive Chrome via CDP,
  wait out the JS challenge) when you need the rendered page.
- **Capture per product:** name, description, price, category, image URL(s), and any
  **variant/option axes** (size / color / destination) — those become traits/filters (step 10).
- **Images:** prefer the source site's own imagery; fill gaps from **Openverse** or **Unsplash**.
  **Always `HEAD`-verify an image URL resolves before assigning it** — hallucinated/broken CDN
  IDs are common. StoreConnect ingests images asynchronously from `s_c__Import_Url__c`.
- **Stage as JSON** (e.g. `catalog.json`) and drive the build from it, so the scrape and the load
  are separable and re-runnable.

---

## 2. Build order (the dependency chain)

Each step depends on the previous — the order comes straight from the DBML `Ref:` graph.
Everything is idempotent (query-then-create).

```
1. Store record          s_c__Store__c              → verify: /<path> resolves (not 404)
2. Taxonomy              s_c__Taxonomy__c           → verify: store points at it (store 404s without one!)
3. Categories            s_c__Product_Category__c   → verify: hierarchy + hero image
4. Products              Product2                   → verify: Available_On is a PAST date
5. Pricebook entries     PricebookEntry             → verify: price + button label
6. Product↔Category      s_c__Products_Product_Categories__c
7. Media                 s_c__Media__c (+ s_c__Product_Media__c junction)
8. Inventory             s_c__Stock_Location__c / s_c__Stock_Level__c (+ Backorderable)
9. Suppliers (optional)  s_c__Product_Supplier__c (needs an Account)
10. Traits (filters)     Trait_Category → Trait_Type → Trait_Value → Trait
11. Content blocks        s_c__Content_Block__c (+ featured junctions)
12. Homepage / pages      s_c__Page__c              → renders blocks via {{ all_content_blocks[...] }}
13. Theme + styling       Global CSS now; theme fork optional
14. Make it visible       bump Cache_Version; let search reindex; theme assets = follow-up (§5)
```

The order above is **target A (new store)**. **Into an existing store (targets B & C)**, only these
steps change — everything else is identical:

- **1. Store → select, don't create.** Capture the existing store's `Id`, `s_c__Taxonomy_Id__c`,
  `s_c__Pricebook_Id__c`, theme, domain, and menus. Never set `Path` / domain / `s_c__Default__c`.
- **2. Taxonomy → skip (reuse the store's).** For target **C**, create one **root
  `s_c__Product_Category__c`** as the `{prefix}` namespace and nest the imported tree beneath it.
- **3–7. Products / PBEs / media →** attach to the **existing** pricebook (currency must match). For
  **C**, **prefix** every org-wide-unique key: `ProductCode` / `s_c__Slug__c`, media
  `s_c__Identifier__c`, and content-block `s_c__Identifier__c` (the #1 collision risk).
- **10. Traits →** reuse the store's existing `Trait_Category` / `Trait_Type` where present.
- **12. Pages →** for **C**, create a `{prefix}` landing page (no parent) and hang imported pages
  off it via `s_c__Parent_Id__c` with prefixed slugs; add `s_c__Route_Mapping__c` rows for clean
  URLs / source redirects.
- **13. Theme → reuse, don't fork.** Append CSS to the store's `s_c__Custom_Styles__c`
  (marker-wrapped) **scoped under a `.{prefix}` wrapper** so rules can't restyle the parent site.
- **14. Make visible →** bump the **existing** store's `s_c__Cache_Version__c` and add one
  `s_c__Menu_Item__c` to its header / footer pointing at the landing page or root category.
- **Live-store safety:** you're writing into production — keep imports at a **future
  `s_c__Available_On__c`** (or unpublished) until complete, and keep everything prefix-identifiable
  for clean rollback.
- **Shared by design:** an existing-store import inherits the store's cart, checkout, customers,
  and POS — it's a *unified* store, not an isolated one. Confirm that's what the requester wants.

This is the same `--suffix` namespacing that `../site-migration/scripts/deploy-store-content.py`
already implements for same-org copies — reference it rather than reinventing.

---

## 3. Field-level considerations (the ones that cost time)

Look each object up in the DBML for the full field set; these are the traps the schema alone
won't warn you about.

| Concern | Field / object | Consideration |
|---|---|---|
| Store URL | `s_c__Store__c.s_c__Path__c` | Package auto-derives Code/Domain/Link on create; **you** set Path. A store with **no taxonomy 404s** even with theme+home+path set — always create the taxonomy (step 2). |
| Product visibility | `Product2.s_c__Available_On__c` | Must be a **past** date or the product is invisible (no card, empty listings). Set e.g. `2025-01-01`. |
| Subscription vs buy | `Product2.s_c__Charge_Subscription__c` | **Package default is TRUE** (see the DBML note) — every new product becomes a monthly subscription with a date-picker unless you set it `false` + `s_c__Purchase_Type__c='buy'`. |
| Button label | PBE `s_c__Buy_It_Now_Text__c` / `s_c__Add_To_Cart_Text__c` | Controls "Book Now" vs "Add to Cart" **per PricebookEntry** — it is *not* a store default and *not* the subscription flag. |
| Slug | Product2 / Page slug | Must match `[a-z0-9-]`; sanitize: `re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')`. The page slug `home` is **unique org-wide** — use `<store>-home`. |
| Media | `s_c__Media__c` (`s_c__File_Type__c='image'`, `s_c__Import_Url__c`) | Import is **async**; the junction `s_c__Product_Media__c` takes **no `Name`** on POST. Category hero image = `s_c__Media_Id__c`. |
| Inventory | `Stock_Location` + `Store_Stock_Location` + `Stock_Level` | Write `s_c__Set_Quantity__c` (package computes On_Hand / Available_To_Sell), then null it out. Set `s_c__Backorderable__c=true` to allow backorder. |
| Suppliers | `s_c__Product_Supplier__c` | Requires `s_c__Account_Id__c` (create/reuse an Account first). Carries Purchase_Price / Landed_Cost / Minimum_Order_Quantity. |
| Filters (facets) | Trait_Category → Trait_Type (`s_c__Display_As_Filter__c=true`) → Trait_Value → Trait | The left-side category filters. Each `Trait` row assigns one product to one value. |
| Content blocks | `s_c__Content_Block__c.s_c__Template__c` | Restricted picklist (container, image, text, **html**, featured_products/categories/articles/pages, slideshow, image_beside_text, image_text_overlay, media). Custom template values must be added to the picklist (Tooling API) **before** a block using them can be created. |
| Featured junctions | `Content_Blocks_Products__c` / `Content_Blocks_Product_Categories__c` | Wire featured-products / featured-categories blocks to the records they show. |
| Page render | `s_c__Page__c.s_c__Body_Markdown__c` | Blocks render via `{{ all_content_blocks['identifier'].render }}`. |

---

## 4. Theme & styling

- **Theme assets (logos, fonts, images that live in the theme) cannot be created via API.** They
  must be uploaded through the StoreConnect **console UI** to get a Cloudinary CDN URL. An API
  insert of `s_c__Theme_Asset__c` only stores a dead key→URL pointer that never ingests.
  **This does not block the core migration.** Get a working, visible site first by sourcing those
  images through the automatable path instead — import them as `s_c__Media__c`
  (`s_c__File_Type__c='image'` + `s_c__Import_Url__c`, which *does* ingest to the CDN) and
  reference them from Global CSS / content blocks, or point directly at an external URL as a
  placeholder. Swapping in properly-uploaded theme assets is a **follow-up optimization task**
  once the catalog, content, and storefront are live.
- **Brand without forking a theme — style via store-record fields.** All of these live directly
  on `s_c__Store__c`, take effect after a `Cache_Version` bump (no theme build, no asset upload),
  and are the fastest way to get a presentable site live before any optimization pass:

  | Store field | Holds | Use |
  |---|---|---|
  | `s_c__Custom_Styles__c` (131072) | inline **Global CSS** (`current_store.global_css`) | brand colors, uniform category-image sizing, layout tweaks |
  | `s_c__Head_Content_Block_Id__c` | → a Head content block whose markup can carry a `<style>`/`<link>` | drop in compiled/vendor CSS, fonts, meta — the interim CSS-injection target |
  | `s_c__External_Javascripts__c` (131072) | inline/external **JS** | analytics, widgets, small behaviors |
  | `s_c__Header_` / `s_c__Footer_` / `s_c__Body_Content_Block_Id__c` | → content blocks | site chrome (header/footer) and default body without touching the theme |

  Reach for these first; fork a theme only when store-level CSS can't express the design.
- **Theme templates** (`s_c__Theme_Template__c`): the key has **no `templates/` prefix and no
  `.liquid` suffix** — pushing a raw repo path creates an orphan record and the storefront keeps
  reading the original.
- **Cloning a theme drops `s_c__Locale_Translation__c` children** — the clone copies the
  `Theme_Locale` but not its translation rows, so custom keys the theme references throw
  `missing translation: <key> for locale: en`. Re-create the missing rows (no `Name` on create).
- **No unicode in Liquid `{%# %}` comments** — em-dashes silently break snippet rendering. ASCII only.

---

## 5. Verify & make changes visible

**There is no store-wide "Publish" action.** A store is live the moment the `s_c__Store__c`
record exists with a `s_c__Path__c`. Visibility is governed by several *separate* mechanisms —
know which one applies to what you changed:

- **Verify data** with the "verify:" check in §2 (SOQL for the record; load the `/<path>` URL for
  the render).
- **Per-record visibility** — individual content has its own publish flag/date. Products only
  appear once `Product2.s_c__Available_On__c` is a past date (§3).
- **CDN / render cache** — the storefront (`*.storeconnect.app`) is edge-cached. Store-record
  edits (Global CSS, menus, logo) surface after bumping `s_c__Store__c.s_c__Cache_Version__c`.
  _(Behavior to confirm on your org: whether the bump alone reliably busts the cache, or whether
  a hard refresh / short wait is also needed — my own notes conflict, so verify live.)_
- **Search reindex** — category listings and search read from an index, not live SOQL, so
  API-created products can lag behind the record until the index refreshes (periodic; not
  something you trigger).
- **Theme custom CSS** — if you *fork a theme*, its compiled inline `<style>` CSS is generated by
  a **theme build in the console**, not by the API template push, so an API-only theme renders
  unstyled. This is the one genuinely console-side step, and only if you fork a theme — branding
  via **Global CSS** (§4) avoids it entirely.

---

## 6. Tooling — `scripts/import_site.py`

You can run this playbook by hand, but the build side (everything from §2 onward) is automated by
**`scripts/import_site.py`** — an idempotent, dry-run-by-default orchestrator that imports a staged
`site.json` into an **existing store** under a `/{prefix}` namespace (target C; target B is the same
with the site's paths at the root). It bakes in every §3 consideration by default (Available_On
hold-then-flip, `Charge_Subscription=false` for buy products, per-PBE button text, prefixed
org-wide-unique keys, `.{prefix}`-scoped CSS, and the new `s_c__Route_Mapping__c` step).

```
python3 scripts/import_site.py --site site.json                    # dry run (prints the plan)
python3 scripts/import_site.py --site site.json --execute           # write (content hidden)
python3 scripts/import_site.py --site site.json --execute --go-live # write + publish + nav
python3 scripts/import_site.py --site site.json --rollback --execute # remove the import
```

- The input contract is documented in [`SITE_SCHEMA.md`](SITE_SCHEMA.md); a worked example is in
  [`examples/site.example.json`](examples/site.example.json).
- Phases (`namespace → media → categories → catalog → traits → articles → content → pages → routes →
  theme → menu`) are each idempotent and independently runnable with `--only` / `--from`.
- Shared `sf` helpers live in [`scripts/lib.py`](scripts/lib.py) (vendored from
  `../site-migration/scripts/lib.py`).

**Still your job:** producing `site.json` (scraping is site-specific — see §1), and the one
deferrable console-side task of swapping placeholder imagery for properly-uploaded **theme assets**
(§4) as a post-launch optimization. For a brand-new store on its own domain (target A), follow §2
directly rather than this tool.

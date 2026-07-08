# Website → StoreConnect migration — PLAYBOOK

The step-by-step process. Orientation, prerequisites, the two `sf` commands, and how to read the
schema are in `CLAUDE.md` — start there. This document is the working reference you consult step
by step.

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

---

## 3. Field-level gotchas (the ones that cost time)

Look each object up in the DBML for the full field set; these are the traps the schema alone
won't warn you about.

| Concern | Field / object | Gotcha |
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

## 6. Turning this into tooling (optional)

A partner or agent can run this playbook interactively with just §1–§5. To make it repeatable at
scale, the natural scripts to build — each a thin layer over the two `sf` commands (see
`CLAUDE.md`), driven by the staged `catalog.json` — are:

- `scrape-site.py` — source URL → `catalog.json` (direct fetch, headless-Chrome fallback).
- `build-store.py` — store → taxonomy → categories → products → PBEs → junctions, applying every
  §3 gotcha by default (Available_On past, Charge_Subscription false, buy-button text, backorderable).
- `build-media.py` — import product/category imagery (HEAD-verify first).
- `build-traits.py` — extracted variant axes → left-side filters.
- `build-home.py` — content blocks + homepage.
- A short **runbook** noting the one deferrable console-side task: swapping placeholder imagery
  for properly-uploaded **theme assets** (§4) as a post-launch optimization.

Keep each script idempotent (query-before-create) and reading the DBML for field names, so it
survives schema changes and re-runs cleanly.

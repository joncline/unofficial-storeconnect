# `site.json` — the website-import input contract

`scripts/import_site.py` consumes a single staged JSON file describing a crawled website, and
builds it into a StoreConnect store. This is the partner-facing "API": produce a valid `site.json`
(by hand, by an agent following `PLAYBOOK.md §1`, or by a scraper) and the tooling does the rest,
idempotently. A minimal worked example is in [`examples/site.example.json`](examples/site.example.json).

**Two ways to produce the input file:**

1. **`scripts/build_sitemap.py`** (recommended — see `PLAYBOOK.md §1a`) crawls the source site's
   `sitemap.xml` into a flat `entries[]` + `media[]` sitemap file. `import_site.py` buckets
   `entries[]` by `type` into the legacy arrays below automatically (same field names — a
   `type: "product"` entry needs the same fields a hand-written `products[]` entry does), and
   additionally gates `--execute` on `decisions[]` being resolved, and tracks progress
   (`status`/`record_id`) back onto the file.
2. **Hand-built `site.json`** (this document's primary contract, still fully supported) — write
   the arrays below directly. No `entries[]`, no decision gate, no progress tracking — this is
   the right choice for a one-off / non-sitemap source.

## How it is used

```
python3 scripts/import_site.py --site site.json                 # dry run (default) — prints the plan
python3 scripts/import_site.py --site site.json --execute        # write (content hidden)
python3 scripts/import_site.py --site site.json --execute --go-live   # write + publish + nav
python3 scripts/import_site.py --site site.json --only catalog   # re-run one phase
python3 scripts/import_site.py --site site.json --rollback --execute  # remove the import
```

## Core rules

- **Every entity has a stable `key`** (a source-natural slug you choose). Keys are the *only* way
  entities reference each other — never array order.
- **`path` values are bare, unprefixed source segments** (e.g. `shoes`, not `sale/shoes` and not
  `outlet/shoes`). Do **not** pre-compose paths. **For categories**, the tooling nests them under
  one `{prefix}` root category. **For pages and article-categories**, `Path` resolves by its own
  bare value regardless of tree nesting (confirmed live — see `PLAYBOOK.md`'s §0 correction note),
  so the tooling instead **prefixes `Path` itself flat**: the storefront URL is `/{prefix}-<path>`
  (hyphenated), not `/{prefix}/<path>`.
- **Flat unique keys are prefixed for you**: product `code`/`slug`, page/article `slug` **and
  page/article-category `path`**, media / content-block / menu identifiers all become
  `{prefix}-<value>`. You supply the bare value.
- **Idempotent**: re-running converges (existing records are matched, not duplicated).
- **Hidden until go-live**: without `--go-live`, products get a future `Available_On`, articles stay
  unpublished, and no nav item is added — the import exists but shoppers can't see it. `--go-live`
  flips visibility, adds one menu item, and bumps the store cache.

## Top-level fields

| Field | Required | Notes |
|---|---|---|
| `store` | ✓ | `{ "org": "<sf alias>", "id": "<Id>" }` or `{ "org": ..., "path": "<store path>" }`. The store is **selected**, never created/modified (identity fields are never written). |
| `prefix` | ✓ | The `/{prefix}` namespace. Slugified to `[a-z0-9-]`. |
| `label` | | Display name for the `{prefix}` root category + landing page. |
| `currency` | | If set, must equal the store's currency (products attach to the store's pricebook). Hard abort on mismatch. |
| `hold_until` | | Future ISO datetime for pre-go-live `Available_On` / `Publish_On`. Default `2999-01-01`. |
| `css` | | Custom CSS; injected into the store's `Custom_Styles`, marker-wrapped and **auto-scoped under `[id^="SC-page-{prefix}"]`** (the per-page `<article>` id the storefront emits) via native CSS nesting, so it styles only this import's pages and can't restyle the parent store. Write plain rule blocks / `@media`; do **not** include top-level `:root`/`@font-face` (they don't nest — put brand variables on the scope selector or inline). Note this scopes the page **content area** only — the shared store header/footer/nav live outside `<article>` and can't be restyled without affecting the whole store. |
| `media[]` | | `{ key, url, alt? }`. `url` is HEAD-verified before import (async CDN ingest). Referenced by key elsewhere. |
| `categories[]` | | `{ key, name, path, parent?, position?, description?, hero? }`. `parent` = another category key (omit for top level → nests under the `{prefix}` root). `hero` = a media key. |
| `products[]` | | see below. |
| `article_categories[]` | | `{ key, name, path, parent? }`. |
| `articles[]` | | `{ key, slug?, title, path, body_markdown?, categories?[], hero? }`. `categories` = article-category keys. |
| `content_blocks[]` | | `{ key, identifier?, template, title?, content?, image?, featured_products?[], featured_categories?[] }`. `template` must be a valid `s_c__Content_Block__c.s_c__Template__c` value (custom values are auto-provisioned via the Tooling API). `image` = media key. |
| `pages[]` | | `{ key, slug?, title, path, parent?, body_markdown?, blocks?[] }`. `parent` = page key (omit → nests under the landing page). `blocks` = content-block keys; if `body_markdown` is omitted, a body is generated that renders each block. |
| `home` | | `{ blocks?[], body_markdown? }`. Builds the site homepage — the `/{prefix}` landing page created by the tool (NOT a `pages[]` entry). `blocks` = content-block keys rendered in order; `body_markdown` overrides the generated block-rendering body. Use this to reproduce the source homepage layout (hero, sections, featured products) instead of leaving the landing page a bare title banner. |
| `chrome` | | `{ header_blocks?[] }`. Content-block keys rendered at the **top of every `pages[]` body**, followed by a `## <title>` heading — a consistent site nav/header across all imported pages (the shared store header can't be replaced per-subpath). Pair with `css` that hides the default `.SC-PageHeader` banner so pages lead with your header, not the host store's. Applies to `pages[]` only — NOT products (own template) or articles (their `<article>` id carries no `{prefix}`, so their CSS can't be scoped to this import without leaking onto the host store's own articles). |
| `redirects[]` | | `{ from, to_key? \| to_path?, status_code?, sobject_type? }`. Creates `s_c__Route_Mapping__c`. `to_key` resolves a **page / category / article** key to `/{prefix}/<path>`; for anything else (e.g. a product) supply an explicit `to_path`. `status_code` defaults `301`. Only needed for URLs that change. |
| `menu` | | `{ attach_to: "header"\|"footer", label, target: { type: "page"\|"category", key } }`. Adds ONE item to the store's existing menu (only on `--go-live`). If the store has no header/footer menu at all (some stores don't), the tool warns and skips rather than guessing — pass `--create-menu` to have it create one for the store. |

### `products[]` entry

| Field | Required | Notes |
|---|---|---|
| `key` | ✓ | join key |
| `code` | ✓ | becomes `ProductCode` = `{prefix}-<code>` |
| `slug` | | becomes `s_c__Slug__c` = `{prefix}-<slug>` (defaults to a slug of `name`) |
| `name` | ✓ | |
| `description` | | → `s_c__Summary_Markdown__c` |
| `purchase_type` | | `buy` (default) or `rent`. `buy` sets `Charge_Subscription=false` + `Purchase_Type='buy'` — **guards the package default of `Charge_Subscription=true`** that otherwise makes every product a subscription. |
| `available_on` | | overrides `hold_until` for this product |
| `categories[]` | | category keys |
| `primary_category` | | category key marked primary |
| `price` or `prices[]` | | `price` (number) or `prices: [{ price, buy_button_text? }]`. `buy_button_text` sets the per-PBE button label ("Add to Cart" / "Book Now"). Attaches to the store's pricebook. |
| `media[]` | | media keys (product images) |
| `hero` | | media key used as the primary image (Position 1) |
| `traits{}` | | `{ "TypeName": "Value" }` → left-side filters (`Trait_Category → Trait_Type(Display_As_Filter) → Trait_Value → Trait`), namespaced under a `{prefix} Filters` category |

## Build phases (order)

`namespace → media → categories → catalog → traits → articles → content → pages → routes → theme →
menu`. Each is idempotent and independently runnable with `--only <phase>` / `--from <phase>`.

## What is NOT covered

- **Scraping.** Producing `site.json` from a live site is deliberately separate (see `PLAYBOOK.md
  §1`) — it's site-specific. This tool's contract starts at a validated `site.json`.
- **Theme assets** (logos/fonts baked into a theme) — upload via the console (see `PLAYBOOK.md §4`);
  product/category imagery uses the automatable `media[]` path.
- **New store creation** — this tool imports into an *existing* store. For a brand-new store on its
  own domain, follow `PLAYBOOK.md §2` (target A).

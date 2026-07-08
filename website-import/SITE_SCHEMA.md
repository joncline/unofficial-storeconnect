# `site.json` — the website-import input contract

`scripts/import_site.py` consumes a single staged JSON file describing a crawled website, and
builds it into a StoreConnect store. This is the partner-facing "API": produce a valid `site.json`
(by hand, by an agent following `PLAYBOOK.md §1`, or by a scraper) and the tooling does the rest,
idempotently. A minimal worked example is in [`examples/site.example.json`](examples/site.example.json).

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
  `outlet/shoes`). The tooling nests everything under one `{prefix}` root, so the storefront URL
  becomes `/{prefix}/…` automatically. Do **not** pre-compose paths.
- **Flat unique keys are prefixed for you**: product `code`/`slug`, page/article `slug`, media /
  content-block / menu identifiers all become `{prefix}-<value>`. You supply the bare value.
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
| `css` | | Custom CSS; injected into the store's `Custom_Styles`, marker-wrapped and scoped under `.{prefix}` so it can't restyle the parent store. |
| `media[]` | | `{ key, url, alt? }`. `url` is HEAD-verified before import (async CDN ingest). Referenced by key elsewhere. |
| `categories[]` | | `{ key, name, path, parent?, position?, description?, hero? }`. `parent` = another category key (omit for top level → nests under the `{prefix}` root). `hero` = a media key. |
| `products[]` | | see below. |
| `article_categories[]` | | `{ key, name, path, parent? }`. |
| `articles[]` | | `{ key, slug?, title, path, body_markdown?, categories?[], hero? }`. `categories` = article-category keys. |
| `content_blocks[]` | | `{ key, identifier?, template, title?, content?, image?, featured_products?[], featured_categories?[] }`. `template` must be a valid `s_c__Content_Block__c.s_c__Template__c` value (custom values are auto-provisioned via the Tooling API). `image` = media key. |
| `pages[]` | | `{ key, slug?, title, path, parent?, body_markdown?, blocks?[] }`. `parent` = page key (omit → nests under the landing page). `blocks` = content-block keys; if `body_markdown` is omitted, a body is generated that renders each block. |
| `redirects[]` | | `{ from, to_key? \| to_path?, status_code?, sobject_type? }`. Creates `s_c__Route_Mapping__c`. `to_key` resolves a **page / category / article** key to `/{prefix}/<path>`; for anything else (e.g. a product) supply an explicit `to_path`. `status_code` defaults `301`. Only needed for URLs that change. |
| `menu` | | `{ attach_to: "header"\|"footer", label, target: { type: "page"\|"category", key } }`. Adds ONE item to the store's existing menu (only on `--go-live`). |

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

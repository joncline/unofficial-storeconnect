# Working rules (Claude Code in this folder)

Scheduled pricing for a StoreConnect store: a Salesforce custom object drives
a Liquid display and a server-side cart controller that enforces the scheduled
price. Load `storeconnect-platform` and route through the StoreConnect skills
before touching Liquid or writing records.

## The boundary that matters

- `snippets/schedule_prices` and the page script are **display only**. The
  price that is sold comes from `controllers/carts/add` recomputing from the
  schedule record. Never wire a browser-submitted price into the charge path.
- Rows name their price books explicitly. Unnamed price books (member, tier)
  are never modified — do not "helpfully" widen the lookup.

## Install order

1. Metadata: `SP_META_CONFIRMED=1 ./scripts/deploy_metadata.sh --deploy <org>`.
2. Storefront: `SP_STORE_CONFIRMED=1 python3 scripts/install_store.py --post …`
   (theme templates → Custom Data Mappings → seed rows; dry-run first).
3. Verify: `docs/runbook.md` §3.

Both scripts are dry-run by default, idempotent by natural key, and GET-re-verify
after every write.

## Liquid gotchas (proven)

- `cart.update`'s `price:` must be a **string** — a numeric literal/float
  raises for some values (`42.0` ok, `38.5` not).
- `{% query %}` takes the object name **all lowercase**
  (`sp_product_price_schedule__c`); CamelCase raises inside a controller.
- A Custom Data Mapping alone returns zero rows; the sync Flows must exist.
- A half-pushed controller template redirects add-to-cart to the storefront
  home — after a template push, wait (~1 min) and re-verify before testing.
- Propagation is async (templates ~1 min, CDM/sync ~2 min): re-query and
  re-check; never re-write on lag.

## Conventions in this repo

- Dry-run by default; a write needs its `*_CONFIRMED=1` env gate and `--post`.
- No Salesforce record IDs, org aliases, or customer/prospect names in any
  tracked file. Example content is functional description only.
- Conventional commits, no attribution trailers.

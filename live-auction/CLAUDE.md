# Working rules (Claude Code in this folder)

A live auction for a StoreConnect storefront: bids as variable-priced cart
items, JSON polling for live status, authenticated outbid alerts.
Load `storeconnect-platform`, then `storeconnect-liquid` for the page work,
`storeconnect-components` for the `{% component %}`/`{% context %}` reload
mechanics, and `storeconnect-forms` before touching the bid form.

## Invariants

- A bid is a cart item with a variable price. Never introduce a custom bid
  object without a written reason — the whole design rides native schema.
- **Never render `current_customer` ids or emails into public page HTML.**
  (An early build did via a debug marker; it was caught and reverted. The
  account route is where customer-specific JSON belongs.)
- Guests get no alerts by design; the polling page returns `my_bid: null`
  for them.

## Proven platform facts

- `{% query %}` `order by 's_c__variable_price_amount__c desc'` does NOT
  sort — compute maxima with a manual loop, everywhere.
- Pages share a URL-keyed anonymous cache; the listing page carries
  `Cache-Control: no-store` while rendering a flash notice.
- Account routes escape the anonymous page cache and resolve
  `current_customer`; resolve Contact sfid via a two-step lookup
  (`s_c__sc_id__c` → sfid) before querying carts there.
- `next_min_bid` = current_bid + increment (+5) is a policy constant in the
  polling page and component.

## Install

`AUCTION_CONFIRMED=1 python3 scripts/install_assets.py --post --org <alias>
--store "Store Name" --theme "Theme Name"` — templates by theme+key, pages
by store+path, content refreshed in place, `.strip()` compares, GET-re-verify
on creates. Remember to set each file's `auction_category_id` CONFIG
(placeholder is deliberately invalid → pages render nothing until set).

## Conventions in this repo

- No Salesforce record IDs, org aliases, or real organization names in any
  tracked file.
- Conventional commits, no attribution trailers.

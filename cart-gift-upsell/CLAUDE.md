# Working rules (Claude Code in this folder)

Cart page upsell panel for a StoreConnect store. Load `storeconnect-platform`,
then `storeconnect-liquid` before editing either snippet, and
`storeconnect-forms` before touching the add-to-cart forms.

## The two invariants

1. **Round-up target excludes gifts.** Classification runs on the CONFIG
   product-ID lists; anything whose name contains "Gift" is a gift line.
   Never recompute the target from the full cart or the offers drift upward
   with every added donation.
2. **No nested forms.** The panel renders outside the cart's add-to-cart
   surfaces and on checkout it renders as its own floating card outside the
   checkout form. Each offer/preset/own-amount is its own add-to-cart form.

## Config

The CONFIG block at the top of `theme/snippets-while_here.liquid` carries
product-ID placeholder lists (deliberately invalid so the panel fails safe).
Replace with real 18-char Product2 IDs during install; `fund_id` and
`membership_id` are the products the forms post to (fund must be
variable-priced).

## Proven gotchas

- A gift-only cart must hide the donation half (guarded:
  `has_gift_line and visit_total == 0`).
- `current_membership == blank` is what gates the membership prompt for
  signed-in members; the cart check alone is not enough.
- Salesforce may trim trailing newlines on saved template content — the
  installer compares with `.strip()`.

## Install

`TEMPLATES_CONFIRMED=1 python3 scripts/install_templates.py --post --org <alias>
--theme "Your Theme"` — idempotent by theme + key, strips content on compare.

## Conventions in this repo

- No Salesforce record IDs, org aliases, or real organization names in any
  tracked file; placeholder IDs are clearly fake and fail safe.
- Conventional commits, no attribution trailers.

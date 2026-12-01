# Design notes

Why the kit is built the way it is, what was measured, and what was
deliberately left out. Everything here was proven live on demo-store builds
in 2026 before being genericized into this folder.

## The pricing surface StoreConnect gives you

StoreConnect computes every price server-side from `PricebookEntry`
(+ sale price, then Discounts and Promotions on top). The storefront and POS
both read that result; Liquid never sets a price. What that means for
schedule-driven prices:

| Need | Native answer | This kit |
|---|---|---|
| Lower a price in a date window | Discount (datetime window), Promotion v2 (days of week, daily windows), `s_c__Sale_Price__c` | — (use native) |
| Raise a price on chosen dates | none | schedule row → controller override |
| Price by visit date | none (one pricebook entry per product; the availability slot feed carries no price) | schedule row per date + booking-widget display |
| Members/tiers unaffected | member/tier price books | rows name specific price books; unnamed books are never touched |
| Price fixed at purchase | orders snapshot `UnitPrice` | controller writes `override_price` at add-to-cart; carts and order lines carry it |

## Why a server-side controller, not a posted price

Variable pricing (`s_c__Enable_Variable_Pricing__c`) lets the customer pick
an amount above a floor, and a theme could post a hidden `price` input — but
that is customer-controlled and web-only (POS skips it). The controller
instead recomputes the price **from the schedule record** after the platform
adds the item, using the visit date taken from the line's own booking. The
browser's price/override inputs are never read.

## The custom object and its Flows

`SP_Product_Price_Schedule__c`: one row = one product × one visit date,
with a price mode (`Fixed Price`, `Additional Amount`, `Percentage
Increase`), a value, the named price books, and a reason shown to shoppers.

- **Sync create/update + delete Flows** call
  `s_c__SyncRecordChangesInvocable` — the Custom Data Mapping alone makes
  the object queryable but yields zero rows without the Flow (the platform's
  custom-object sync rule).
- **Unique-key Flow** (before save): `Product.Id | date` into a unique text
  field — a second row for the same day is rejected.
- **Count Flows** (create/update/delete): keep
  `Product2.SP_Special_Price_Days__c` true to the active row count — a
  lookup relation cannot carry a roll-up summary, so the count is
  flow-maintained. The formula text field renders "N special price days
  scheduled" on the product.
- **History tracking** is on the editable fields (date, mode, value, books,
  active) so Salesforce's field-history audit shows every change without an
  extra log object.

## What was deliberately not built

- **No Apex applier.** An earlier design ran a scheduled Apex job that wrote
  `PricebookEntry.UnitPrice` for purchase-moment pricing (increase on dates
  purchased, volume tiers by tickets sold). It works and is documented in
  the source demo, but this kit ships the smaller surface: price **by visit
  date**, no scheduler, no pricebook writes, no restore job. The objects
  that design needed (tiers, change log, base-price mirror on the entry) are
  not in this package.
- **No POS tile.** POS can run Liquid in tiles/views and read synced custom
  objects via `{% query %}`; the next step for POS is a tile that reads the
  row for the picked date and adds the product with an override — designed,
  documented here, not built.
- **No promotions integration.** Price reductions stay native (Discount/
  Promotion v2); this kit only raises.

## Honest limitations

- The price changes when the row is saved and synced (~2 min), not at an
  instant.
- A customer already in checkout keeps the earlier price; the price is fixed
  when the order is placed.
- This prices by **visit date**. Different prices by *purchase* date are
  native reductions (Discount/Promotion) — that is the other path.
- Product cards and listing templates are untouched (they use the base
  price); only the product page and the add-to-cart path show/charge the
  scheduled price.

## Provenance

The pattern was developed across two demo-store builds in 2026 and proven
live end to end (rows → product page → cart → checkout → Salesforce order
line, with member-price-book exclusion verified). This folder is the
genericized, de-identified version of that working build: same components,
neutral `SP_` prefix, no org or store names.

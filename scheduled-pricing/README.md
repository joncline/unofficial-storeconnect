# StoreConnect Scheduled Pricing

Timed price changes for [StoreConnect](https://storeconnect.com) storefronts —
a Salesforce-native kit that charges a different price for chosen **visit
dates** (holidays, event nights, peak days) with no scheduler and no price-book
edits. StoreConnect natively reduces prices on a schedule (Discounts,
Promotion v2) but has no way to raise one; this kit adds the missing direction.

> ⚠️ **Unofficial and provided "AS IS."** Part of the community-built
> [unofficial-storeconnect](../README.md) collection. Not affiliated with,
> endorsed, or supported by StoreConnect. Shared without warranty of any kind;
> you assume all risk for evaluating, securing, and operating it in your own
> org. See the root [`LICENSE`](../LICENSE).

---

## How it works

```
SP_Product_Price_Schedule__c  (Salesforce custom object: product × visit date × price)
   |  record-triggered Flows: StoreConnect sync (create/update/delete) + unique key
   |  + a count of active rows kept on Product2
   v
Custom Data Mappings  (read)  →  queryable in Liquid as sp_product_price_schedule__c
   v
Product page (Liquid snippet)     ── display only: date list, per-slot prices, range
Add-to-cart controller (Liquid)   ── the price that is SOLD: recomputed server-side
                                    from the schedule record, override_price: true
```

The split is the point: **the storefront can show anything, but the price is
decided on the server.** Nothing the browser posts is read. A price book that
no row names (member and tier books) is never touched — members keep their
price.

A row sets one of three price modes against the product's base price:

| Mode | Effect |
|---|---|
| Fixed Price | the entry price on that visit date is the row's value |
| Additional Amount | base + value |
| Percentage Increase | base × (1 + value/100) |

## Put it to work

Three shapes this kit has actually been used for:

- **Attraction / tours ticketing.** You sell timed tickets. Create rows for
  peak dates (a holiday premium, an anniversary surcharge) from the product's
  related list; the booking widget prices the picked date, and checkout
  charges exactly that. Members (a separate price book) never pay the
  increase unless you author a row naming their book.
- **Seasonal surcharges without touching price books.** Nothing is written to
  `PricebookEntry` — the platform price book stays pristine, so Discounts,
  Promotions, and reporting keep working unchanged. Remove a row (or set its
  `Active` flag false) and the base price simply applies again.
- **Explainable pricing on stage.** Because the reason text renders on the
  product page and the object keeps field history, a presenter can show
  *why* a date costs more, then open the row's history in Salesforce.

Pair it with: the booking widget and bookable products (it prices their
chosen date), StoreConnect **Discounts** and **Promotions** for the reduction
direction, and the custom-object sync pipeline (Custom Data Mappings + the
`Sync Record Changes` invocable flows this kit deploys).

**Read next:** [Discounts](https://support.storeconnect.com/article/discounts)
and [Promotions](https://support.storeconnect.com/article/promotions) — what
is already native — plus the
[Liquid Objects hub](https://support.storeconnect.com/article/Liquid-Objects)
for the drops the theme templates read.

## Contents

| Path | What it is |
|---|---|
| `force-app/main/default/` | Salesforce metadata: the `SP_Product_Price_Schedule__c` object (8 fields, 5 validation rules), 2 Product2 count fields, 5 record-triggered Flows (sync create/update/delete, unique key, count), `SP_Price_Schedule_Admin` permission set |
| `theme/` | The four StoreConnect theme templates (booking-form override, carts/add controller, date-price lookup, product-page display) |
| `scripts/deploy_metadata.sh` | Gated metadata deploy (dry-run by default) |
| `scripts/install_store.py` | Idempotent installer: theme templates + Custom Data Mappings + seed rows (dry-run by default) |
| `docs/runbook.md` | Step-by-step install and end-to-end verification |
| `docs/design-notes.md` | Why it is built this way, what was measured, limits |

## Org prerequisites

- A Salesforce org with the StoreConnect package installed, `sf` CLI
  authenticated, and Python 3.
- A store with a theme and at least one storefront price book; a bookable
  product to schedule prices for.
- Store admins assigned the `SP_Price_Schedule_Admin` permission set.

## Effort

Low–medium. The metadata deploy and installer do the heavy lifting (~30
minutes of runbook steps); the ongoing work is authoring schedule rows for
your own special dates.

## What you gain

- Timed **price increases** by visit date — the direction StoreConnect's
  native discounts and promotions cannot do.
- A server-enforced pricing boundary you can explain on stage: display and
  charge run off the same schedule records, so they cannot disagree.
- Hard-won platform facts captured in [`docs/runbook.md`](docs/runbook.md) §4
  and [`docs/design-notes.md`](docs/design-notes.md): the string-typed
  override price, the lowercase-object query rule inside controllers, the
  sync-vs-CDM dependency, and the measured propagation windows.

## Verify it in your org

[`docs/runbook.md`](docs/runbook.md) §3 is the end-to-end checklist: row →
page (≤2 min), cart line and Salesforce order line carry the scheduled price,
member/tier price books unchanged, duplicate rows refused, and the
tamper-resistance property.

## See also

- Official docs: [Discounts](https://support.storeconnect.com/article/discounts)
  and [Promotions](https://support.storeconnect.com/article/promotions) for
  the native price-reduction paths this kit deliberately leaves in place.
- [`../event-agenda/`](../event-agenda/) uses the same custom-object → sync
  Flow → Liquid pipeline for content; this kit applies it to prices.

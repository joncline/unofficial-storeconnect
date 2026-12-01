# StoreConnect Live Auction

A real bidding flow for [StoreConnect](https://storeconnect.com) storefronts,
built entirely from native primitives — **no custom object, no custom
field**: a bid is an auction product added to the bidder's cart at their
variable price. Live current-bid display, per-product status components, and
authenticated outbid alerts via a JSON polling page. Proven live end-to-end
for bidding and alerts on a fundraising demo store.

> ⚠️ **Unofficial and provided "AS IS."** Part of the community-built
> [unofficial-storeconnect](../README.md) collection. Not affiliated with,
> endorsed, or supported by StoreConnect. Shared without warranty of any kind;
> you assume all risk for evaluating, securing, and operating it in your own
> org. See the root [`LICENSE`](../LICENSE).

---

## How it works

```
Bidder bids (product page, variable-price add-to-cart)
   |  controllers/carts/add marks the cart "Auction" + flashes the notice
   v
s_c__Cart_Item__c.s_c__Variable_Price_Amount__c = the bid
   |  {% query %} MAX over open cart items per product
   v
/auction listing        live bids + countdowns (product Discontinue_On__c)
components/auction-status   per-product: {% component %} w/ {% context %} persistence,
                            reload event, next-minimum bid, your standing
/auction-bid-status     unlisted JSON polling page (HTML-wrapped script tag)
snippets/account/auction    account-route my-bids / outbid JSON (cache-escape route)
```

Bid history comes free from StoreConnect's one-cart-per-session behavior, and
the winner is determined as "the cart holding the max bid at the end time" —
converted to a real Order server-side, then paid with a native Payment Link.
**That close-out conversion is designed step-by-step in
[`docs/design.md`](docs/design.md) but is the piece you must build** — the
shipped kit covers bidding, live status, and outbid alerts.

## Put it to work

- **The benefit gala / silent auction.** Load auction items into one
  category, set each product's variable-pricing minimum to its starting bid
  and its end datetime, and the listing page is your live board — current
  bids and countdowns with no custom code, while bidding happens on the
  product page with a flash confirmation.
- **Long-running online auctions.** Because a bid is just a cart line, the
  "current bid" query and the polling page keep working across the whole
  auction window, and logged-in bidders see "you have been outbid" anywhere
  on the site within one poll interval.
- **The close.** When the end time passes, follow
  [`docs/design.md`](docs/design.md) §The close-out: pick the winning cart,
  convert it to an Order server-side, and the winner pays through
  StoreConnect's native Payment Link feature — bidders never handle cart
  links at all.

Pair it with: variable pricing (the bid mechanism), the bookable/pricebook
model for item setup, and the donation products from
[`../donations-membership/`](../donations-membership/) if your auction
supports add-on giving.

**Read next:** the
[Liquid Objects hub](https://support.storeconnect.com/article/Liquid-Objects)
for the request/cart/product drops the pages use. The `{% component %}`
reload mechanics (`reload:` events, `{% context %}` persistence) are covered
by StoreConnect's developer documentation on reloadable components.

## Contents

| Path | What it is |
|---|---|
| `theme/pages-auction.liquid` | `/auction` listing: category products, live current bids, countdowns, "See Detail" navigation |
| `theme/pages-auction-bid-status.liquid` | `/auction-bid-status`: unlisted polling page returning per-product JSON |
| `theme/components-auction-status.liquid` | `{% component %}` status block (current bid, next min, countdown, my-bid/outbid) |
| `theme/snippets-account-auction.liquid` | Account-route JSON: every auction product's my_bid/current_bid/outbid |
| `theme/controllers-carts-add.liquid` | carts/add controller: flash notice + `Type__c = 'Auction'` marker |
| `scripts/install_assets.py` | Idempotent installer for the templates + pages (dry-run default) |
| `docs/design.md` | The model, verified platform facts, the close-out plan, setup checklist |

## Org prerequisites

- Salesforce org with StoreConnect installed; `sf` CLI authenticated; Python 3.
- An auction category, and products in it with **variable pricing enabled**
  (minimum amount = the starting bid) and `s_c__Discontinue_On__c` set to the
  auction end.

## Effort

Medium: the installer plus CONFIG (category IDs) get bidding and live status
running in an hour or two on an existing theme; the auction-closing
automation (§Close-out in the design doc) is the build-it-yourself piece.

## What you gain

- A bid model with zero schema changes — everything rides on native variable
  pricing + carts, so no sync, no new objects, no orphaned data model.
- The polling pattern for live storefront data without push: JSON-in-HTML
  pages, `{% context %}`-persisted reloadable components, and the
  cache-escaping account route for customer-specific data.
- Hard-won platform facts ([`docs/design.md`](docs/design.md)): `{% query %}`
  `order by` silently not sorting, the page-cache family that bit flash
  notices, and why bid-attribution must never render customer identifiers
  into public HTML.

## See also

- [`../donations-membership/`](../donations-membership/) — variable-price
  donation UX from the same fundraising demo (the picker this kit reuses).
- [`../cart-gift-upsell/`](../cart-gift-upsell/) — cart-page add-on panel.

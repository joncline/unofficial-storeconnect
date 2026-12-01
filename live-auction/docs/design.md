# Live auction — design notes

A real bidding flow on StoreConnect primitives. StoreConnect has no native
bidding/auction mechanic (an auction item can be sold as a regular product,
but there is no bid semantics), so this design composes one from what the
platform already does well. Proven live for bidding, live status, and outbid
alerts; the close-out automation is designed and documented here but is the
piece you must build for production.

## The core idea: a bid is a cart item

No custom object. A bid is **the auction item added to the bidder's cart with
a variable price**:

- `PricebookEntry.s_c__Enable_Variable_Pricing__c` +
  `s_c__Variable_Pricing_Min_Amount__c` (the starting bid) already exist
  — the same "name your price" feature donations use.
- `s_c__Cart_Item__c.s_c__Variable_Price_Amount__c` stores the amount the
  customer bid.
- **Current bid** = `MAX(s_c__Variable_Price_Amount__c)` over the open cart
  items for that product, across every cart — one `{% query %}` away.
- **Bid history for free**: one cart per browser session, so every new
  session is a new cart holding the bidder's new amount; old carts are never
  touched. Cross-session bid attribution comes from the Contact/Account ids
  carts already carry (checked live: populated for real logins).
- The controller marks such carts `Type__c = 'Auction'` and flashes
  "Your bid of $X on <item> has been placed."

**Why no cart links anywhere:** a documented platform bug family (carts
created during "log in as contact" impersonation don't reliably bind to the
Contact; customer-facing cart links / account cart views are unreliable) is
*sidestepped* — the winner's cart is converted to an Order server-side and
only an Order payment link is ever sent. No customer is ever given a cart
link. (Anonymous/public pages must also never render `current_customer`
ids or emails into HTML — a debug marker doing exactly that slipped into an
early build and had to be caught and reverted. Treat that as standing rule.)

## Live status + outbid alerts (authenticated)

Liquid has no push, so:

- **Polling endpoint**: an unlisted page (`/auction-bid-status`) returns the
  per-product JSON ({current_bid, next_min_bid, ends_at, my_bid, am_highest})
  inside a script tag — Liquid pages can't bypass the site layout, so the
  client fetches HTML and extracts the JSON.
- **Product-page component** (`components/auction-status.liquid`): embeds as
  `{% component "auction-status", reload: "sc.auction-poll" %}`, persists its
  product id through `{% context %}` so reloads keep scope, shows current
  bid, next minimum (`current_bid + 5`), countdown from the product's
  `s_c__Discontinue_On__c` (the auction end datetime), and the bidder's own
  standing (highest / outbid).
- **Account snippet** (`snippets/account/auction.liquid`): renders the
  bidder's my-bid/current-bid/outbid JSON for every auction product on the
  account route — which is the route proven to escape the anonymous page
  cache and require login, so `current_customer` resolves there. Guests are
  deliberately excluded from alerts (no localStorage tracking).
- **A `/auction` listing** renders the category's auction products with live
  bids and countdowns. Bidding itself lives on the product page only — the
  listing is just navigation (no login branching needed there).

## Platform facts this design rides on (all verified live)

- **`{% query %}` `order by` does not actually sort** on
  `s_c__variable_price_amount__c` (verified: 55, 60, 65, 70 came back in
  creation order) — compute maxima with a manual Liquid loop everywhere.
- **Pages share a URL-keyed anonymous cache**: `/auction` and
  `/auction-bid-status` were served from the same cache family, which
  root-caused a flash-notice-after-redirect bug; the listing page carries a
  `Cache-Control: no-store` header when it renders a flash.
- Two-step lookups: account routes resolve `current_customer` → Contact sfid
  (by `s_c__sc_id__c`) → carts; "manual max-loop" beats order-by.

## The close-out (designed, not built)

1. **Identify the winner** per product: the cart holding the max
   `Variable_Price_Amount__c` when the end time passes (`Discontinue_On__c`).
2. **Mark the winning bid** (so re-runs are idempotent).
3. **Convert the winning cart to a real Order** server-side (Flow/Apex) —
   the one piece of real automation this design needs.
4. **Send the winner StoreConnect's native Payment Link** — no new payment
   logic.
5. **Fallback**: if the winner abandons, convert the runner-up's cart (a
   documented policy decision to make explicitly).

Optional hardening: a Flow/scheduled job that bumps
`Variable_Pricing_Min_Amount__c` to (current max + increment) on each new
highest bid, so the price picker itself enforces "must beat the current bid"
— without it, enforcement is display-only (`next_min_bid` in the polled JSON
already drives the client-side input min).

## Setup checklist

1. Auction category; products in it with **variable pricing enabled**, min
   amount = starting bid, and `s_c__Discontinue_On__c` = the end datetime.
2. Set `auction_category_id` at the top of the pages, the account snippet
   (and per-file CONFIG comments) — placeholders are deliberately invalid.
3. Install the theme templates (controller, status component, account
   snippet), create the two pages, embed the component on product pages,
   point the account template at the snippet.
4. `next_min_bid` increment (currently `+ 5`) is a constant in the status
   page/component — adjust to your increment policy.

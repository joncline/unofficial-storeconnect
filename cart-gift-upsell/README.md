# StoreConnect Cart Gift Round-Up & Membership Upsell

A storefront theme pattern that turns a cart (or checkout) page into a
**"While you are here" panel**: gift round-up offers computed from what is
already in the cart, preset and own-amount donation add-ons, a membership
prompt, and a class/workshop upsell — each rendered as its own add-to-cart
form so nothing nests and nothing conflicts.

> ⚠️ **Unofficial and provided "AS IS."** Part of the community-built
> [unofficial-storeconnect](../README.md) collection. Not affiliated with,
> endorsed, or supported by StoreConnect. Shared without warranty of any kind;
> you assume all risk for evaluating, securing, and operating it in your own
> org. See the root [`LICENSE`](../LICENSE).

---

## What it demonstrates

- **Round-up math that cannot be poisoned by the donations it creates.** The
  target is computed from the cart's *non-gift lines only*, so adding a gift
  never moves the round-up target (and any product whose name contains
  "Gift" counts as gift, so all giving variants stay out of the base). A cart
  holding only gifts hides the panel entirely.
  `theme/snippets-while_here.liquid` + `theme/snippets-roundup_offers.liquid`.
- **Offer laddering.** Round-up offers land on the next $25 / $50 / $100 step
  above the visit total (a total already on a step moves up a step); a step
  is kept only if the gift is ≥ $1 and ≤ 3× the total, duplicate targets are
  skipped. Offers come out of the helper snippet as `target:gift` pairs.
- **Variable pricing used as designed.** The donation product's variable
  pricing carries the posted amount: each offer/preset is its own
  `add-to-cart` form with a hidden `price` field and the amount goes straight
  to a per-unit gift line. "Or choose your own amount" is a number input.
- **State-aware prompting.** The membership prompt renders only when the cart
  holds no membership product and the signed-in customer has none
  (`current_membership`). The class upsell renders only on the cart page
  (`ctx: "cart"`) and only when the cart holds an admission — never on
  checkout.
- **Form placement rule.** The panel renders *outside* every other form —
  StoreConnect add-to-cart forms must not nest, so the checkout variant
  renders as its own floating card away from the checkout form.

## wiring

Two render points carry the panel (adjust to your theme's actual templates):

```
components/cart.liquid:    {%- render "while_here", ctx: "cart" %}      (above the form area)
pages/checkout.liquid:     {%- render "while_here", ctx: "checkout" %}  (outside the checkout form)
```

`snippets/while_here` reads a CONFIG block at its top: five product-ID lists
(fund, admissions, classes, memberships, plus the one fund and one membership
product used for the forms). The shipped placeholders are deliberately invalid
IDs, so the panel renders nothing at all until you configure it — there is no
step where the default copy can leak into a real cart.

## Put it to work

- **Visitor attractions and tours.** The classic case: a cart holding day
  passes grows a "round up your visit" strip on the way to checkout, with the
  target always computed from the tickets — never from gifts already added.
  Three clicks replace a broken-embedded donation jar.
- **Memberships at the finish line.** A shopper with admission in the cart who
  has no membership sees the prompt (and the add button); signed-in members
  never do. On checkout the prompt moves to its own card where it can't
  interfere with the checkout form.
- **Class/workshop attach.** "Make it a day" lists your add-on products on
  the cart page only when an admission product is present — a small,
  self-limiting upsell that never renders at checkout.

Pair it with: **variable-priced donation products** (the offers post their
amount through the price field), a membership product for the prompt, and
[`../donations-membership/`](../donations-membership/) for the fuller
fundraising theme and pickers.

**Read next:** the
[Liquid Objects hub](https://support.storeconnect.com/article/Liquid-Objects)
for the `current_cart` and product drops the panel reads, and Variable pricing
in the product docs for how the posted price field behaves.

## Contents

| Path | What it is |
|---|---|
| `theme/snippets-while_here.liquid` | The panel (gift offers, presets, own amount, membership prompt, class upsell) |
| `theme/snippets-roundup_offers.liquid` | Round-up step math, returns `target:gift` pairs |
| `scripts/install_templates.py` | Idempotent theme-template upsert (dry-run default) |
| `docs/runbook.md` | Install + configuration + verification checklist |

## Org prerequisites

- A store with variable-priced donation products configured (that is what the
  round-up/preset forms post into), at least one membership product, and —
  for the class upsell — add-on products. Any pricing works otherwise.
- `sf` CLI authenticated; Python 3 for the installer.

## Effort

Low. Paste two snippets into your theme, set the CONFIG IDs, add two render
lines. Budget an hour plus whatever product setup your store needs.

## What you gain

- The round-up invariant (donations excluded from their own target) with the
  edge cases handled: gift-only carts, totals already on a step, duplicate
  targets, three-times-the-visit cap.
- A proven add-to-cart-form-per-offer structure that avoids nesting forms —
  the mistake that makes these panels break checkout.

## See also

- [`../donations-membership/`](../donations-membership/) — the fuller
  non-profit kit this panel pairs with (variable-price donations,
  campaign pages, membership tiering, toast confirmations).

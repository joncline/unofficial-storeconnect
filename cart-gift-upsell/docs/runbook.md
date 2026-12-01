# Cart upsell panel — install runbook

## 1. Prerequisites

- A store and theme; `sf` CLI authenticated; Python 3.
- Donation products with **variable pricing** enabled (the offer/preset
  forms post `price`). One fund product id goes in CONFIG `fund_id`; a
  membership product for `membership_id`; your admission and class product
  ids in the lists.

## 2. Install the snippets

```bash
# dry run:
python3 scripts/install_templates.py --org <alias> --theme "Your Theme"
# post:
TEMPLATES_CONFIRMED=1 python3 scripts/install_templates.py --post \
  --org <alias> --theme "Your Theme"
```

Creates two theme templates:

| s_c__Key__c | File |
|---|---|
| `snippets/while_here` | the panel |
| `snippets/roundup_offers` | the step math |

## 3. Wire it into the theme

Add one render line in each place (match your theme's cart component and
checkout page templates by key):

```
components/cart.liquid:    {%- render "while_here", ctx: "cart" %}
pages/checkout.liquid:     {%- render "while_here", ctx: "checkout" %}
```

The checkout render must sit **outside** the checkout form. Push both host
templates through your theme workflow and wait ~1 minute (template pushes
take about a minute to apply).

## 4. Configure

Edit the CONFIG block at the top of `snippets/while_here` (the panel renders
nothing until this is done — the placeholder IDs are invalid on purpose):

- `fund_ids` (+ `fund_id`): the donation product(s)
- `admission_ids`: products that "unlock" the class upsell on cart
- `class_ids`: upsell products listed on the cart page
- `membership_ids` (+ `membership_id`): membership products
- Adjust the compare-memberships link path if your membership page differs.

## 5. Verify

- Empty-cart / no-config: panel absent (placeholders fail safe).
- Cart with admission + no fund product: round-up offers appear on $25/$50/
  $100 steps above the visit total; each button adds the gift at exactly that
  amount (check the cart line's price).
- Add the gift, reload: the round-up target **did not move**; the offer list
  shows the *next* step above the visit total.
- Cart holding only donations: donation section hidden.
- Signed-in member (`current_membership` set): membership prompt absent.
- Checkout: the panel renders as its own card, outside the checkout form;
  submitting an offer there adds the gift without disturbing checkout.
- A product named "*Gift*" variant line never changes the target.

## Gotchas

- Template pushes take ~1 minute to apply; a half-pushed host template can
  render the panel twice — re-verify after waiting, never by re-pushing.
- The panel compares template content with `.strip()` because Salesforce
  trims trailing newlines on saved template content.

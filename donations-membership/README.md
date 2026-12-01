# StoreConnect Donations & Membership Kit

A donation-first StoreConnect theme plus the native-feature recipes a
fundraising store runs on: variable-priced donations, peer-to-peer campaign
pages, membership tiering with automatic member pricing and gated content,
recurring gifts, and toast confirmations.

> ⚠️ **Unofficial and provided "AS IS."** Part of the community-built
> [unofficial-storeconnect](../README.md) collection. Not affiliated with,
> endorsed, or supported by StoreConnect. Shared without warranty of any kind;
> you assume all risk for evaluating, securing, and operating it in your own
> org. See the root [`LICENSE`](../LICENSE).

---

## What you get

### `theme/simple-donations-theme/`

A complete, minimal StoreConnect theme snapshot built for donation-driven
stores:

- **Donation block set**: `blocks/donation_card.liquid` and
  `blocks/donation_progress_bar.liquid` for page-level campaign content.
- **`snippets/donation/` family**: `donation_box.liquid`,
  `add_to_cart.liquid` (variable-price add with a "Donate now" primary
  action), `variable_pricing_picker.liquid` (preset + own-amount picker), and
  `variant_selector.liquid` (Monthly / Yearly / Once-off giving options).
- Home / product / page / checkout templates, menu + card snippets, theme
  variables, locales, and `assets/theme-supplement.css` (+ the standalone
  `assets/toast.css` notification component and
  `snippets/webchat_toast.liquid`).
- **Icon note:** the icons the theme's UI renders
  (`snippets/shared/icons/check`, `-hamburger`, `-cart`) are small original
  SVGs drawn for this kit — the snapshot we vendored carried
  commercial-licensed icon-font assets that cannot be redistributed, so
  those were replaced shape-for-shape (and one dangling reference,
  `icons/cart`, was completed). The four *social* icons remain Font Awesome
  **Free** assets, which keep their CC BY 4.0 attribution in-file.

### `docs/nonprofit-store-playbook.md`

The native-feature playbook behind a fundraising store — membership tiering
on subscription products, Membership-scoped discounts, member-only page
gating, recurring gifts, agent-generated peer-to-peer campaign pages, and the
toast pattern. Every recipe is standard objects; none needs custom code.

## Put it to work

- **A giving season store.** Load the theme, configure variable-priced fund
  products (Monthly/Yearly/Once-off), point the donation cards at your
  flagship funds, and your storefront is a pledge page with progress bars —
  all native objects, all reportable as normal orders.
- **A members' club on subscriptions.** Subscription product → Membership
  record → one Discount scoped to that Membership, and the whole catalog
  prices members automatically while member-only pages just exist for them.
  No custom objects, no code, self-service at `/account/subscriptions`.
- **Supporter campaigns at scale.** Peer-to-peer fundraising pages each back
  a campaign page with the supporter's own donation product — and in the
  demo this shipped via an in-org AI agent, which is exactly the workflow
  [`../ai-content-agent/`](../ai-content-agent/) sets up safely.

Pair it with: **Memberships** and **Discounts** (both native — see docs
below), variable pricing, subscription products for recurring gifts, and the
[`../cart-gift-upsell/`](../cart-gift-upsell/) round-up panel for cart-page
giving.

**Read next:** StoreConnect's
[Memberships](https://support.storeconnect.com/article/memberships),
[Discounts](https://support.storeconnect.com/article/discounts), and
[Promotions](https://support.storeconnect.com/article/promotions)
documentation, plus the
[Liquid Objects hub](https://support.storeconnect.com/article/Liquid-Objects).

## Org prerequisites

- A Salesforce org with StoreConnect installed; theme upload rights (the
  theme installs through the StoreConnect theme admin, or by template
  creation like the other kits' installers).
- Donation products with variable pricing (presets/floors), membership
  subscription products, and — for member pricing — one Discount record
  scoped to each Membership.

## Effort

Low to medium. The theme is a starting point to adapt (branding, variables),
and the playbook is configuration you could do in an afternoon; the peer-to-peer
campaign mechanics scale with how many campaigns you run.

## What you gain

- A donation UX proven on a live fundraising demo: donation cards, progress
  bars, variable-price pickers, and giving-variant selectors.
- Member economics with zero custom objects: tier products,
  membership-scoped discounts, natively gated member content.
- The round-trip story where an AI agent creates a supporter's campaign page
  and cart URL — pairing naturally with [`../ai-content-agent/`](../ai-content-agent/).

## See also

- [`../cart-gift-upsell/`](../cart-gift-upsell/) — the cart-page round-up
  panel that pairs with the donation products this kit configures.
- [`../live-auction/`](../live-auction/) — the live bidding feature the same
  demo store proved.

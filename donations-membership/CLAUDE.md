# Working rules (Claude Code in this folder)

A donation-first StoreConnect theme + native-feature playbook.
Load `storeconnect-platform`, then `storeconnect-theme-development` for theme
work and `storeconnect-forms` before touching the donation add-to-cart forms.

## Theme snapshot discipline

- `theme/simple-donations-theme/` is a pulled theme snapshot: `templates/`
  mirrors the s_c__Theme_Template__c tree by key, `variables.csv` and
  `locales.md` hold the theme's variables and locales, and `theme.md` is the
  provenance note (no record IDs).
- Templates install by key (`snippets/donation/add_to_cart`, …) exactly like
  the collection's other installers; theme assets upload through the admin
  UI because assets cannot be created by API.
- The `snippets/shared/icons/` UI icons (check, hamburger, cart) are original SVG art (the upstream snapshot
  carried commercial-licensed icon-font assets that cannot be
  redistributed). Do not reintroduce Font Awesome *Pro* assets here. The four social icons stay Font Awesome Free (CC BY 4.0, in-file attribution).

## Donation mechanics that matter

- Variable pricing is the mechanism for preset + own-amount gifts: the posted
  `price` field carries the amount, the floor comes from the product's
  pricing. Never fake donation amounts by editing quantity.
- The `donation/add_to_cart` snippet overrides the base add-to-cart: keep its
  "Donate now" + bookable/master disable conditions in sync if you update it.
- Monthly/Yearly/Once-off giving = variants or sibling products priced in the
  price book; subscription products double as membership tiers.

## Conventions in this repo

- No Salesforce record IDs, org aliases, or real organization names in any
  tracked file. The copied theme was audited: theme.md and assets.md were
  rewritten specifically to strip org identities (including a CDN URL that
  embedded the source org id).
- Conventional commits, no attribution trailers.

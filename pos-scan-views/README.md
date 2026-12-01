# StoreConnect POS Scan & Custom Views

A kit of working StoreConnect **POS custom views, tiles, and relay pages** —
scan-to-look-up, scan-to-check-in, and register-side flows that StoreConnect's
stock POS screens do not cover. Views are Liquid documents that run on the
register; tiles are grid cells that open them; relay pages are storefront
pages that give the device server-side data it cannot hold.

> ⚠️ **Unofficial and provided "AS IS."** Part of the community-built
> [unofficial-storeconnect](../README.md) collection. Not affiliated with,
> endorsed, or supported by StoreConnect. Shared without warranty of any kind;
> you assume all risk for evaluating, securing, and operating it in your own
> org. See the root [`LICENSE`](../LICENSE).

---

## The pattern family

| # | Pattern | File | What it proves |
|---|---|---|---|
| 1 | **Loyalty/member lookup by scan** | `views/view-member-lookup.liquid` | Finds a customer and attaches them to the cart (`cart:add_contact`) working entirely from the device's synced contact cache — no server round-trip, works offline. Accepts a typed phone (digit-suffix matching) or a scan: the browser's native `BarcodeDetector` decodes 1D *and* 2D codes (EAN, Code 128/39, UPC, ITF, Codabar, QR, DataMatrix, PDF417, Aztec); jsQR stays loaded as a camera QR fallback. A keyboard-emulating hardware scanner needs no camera at all — it types and sends Enter. |
| 2 | **Booking check-in by scan** | `views/view-booking-checkin.liquid` + `views/relay-find-booking.liquid` + `views/tile-booking-checkin.liquid` | One register field accepts a scanned barcode/QR, a typed email, or a phone; a **relay-page lookup** returns the booking (minimal PII: first name + last initial, no emails/phones/addresses); check-in is written back through a Contact custom field that a Salesforce Flow processes, then the view polls the relay until Salesforce shows the attendee in. Offline: lookups need the network, but a check-in queued on the device still uploads. |
| 3 | **Relay-page pattern** | `views/relay-find-member.liquid`, `views/relay-find-booking.liquid` | The register cannot query arbitrary Salesforce objects (custom objects get no device object store), so a storefront page under the POS's own session does the query and returns a tightly shaped answer. See [`docs/relay-page-pattern.md`](docs/relay-page-pattern.md). |
| 4 | **Per-outlet tiles with a hide marker** | `views/tile-booking-checkin.liquid` | A tile face renders only on the outlet whose register code matches; every other outlet renders an invisible marker so the grid cell is empty rather than broken. |
| 5 | **Register-side service flows** | `views/example-bill-payment.liquid`, `views/view-person-search.liquid` | Point-of-service flows beyond buying: pay an outstanding bill against the cart, and search a person's itemised records by their account number. Both are built on a Contact read-model projection because custom objects do not reach the device. |
| 6 | **Modal configurators** | `views/example-meal-builder.liquid`, `views/example-configurator.liquid` | Complex/custom products assembled at the register in a modal view (tap-to-compose with per-line tweaks, step-based choices with a live price estimate), added to the cart as their own line. |

## Salesforce-side contract

The kit's Liquid runs against records and fields your org provisions:

- **Contact custom fields** the views write through `record:save`:
  `scan_log_request__c` (member-card scan log) and
  `check_in_log_request__c` (booking check-in). Create record-triggered
  Flows on Contact — "Log Member Scan From Register" and "Check-In From
  Register" — that turn a request field into their real rows (the device
  cannot write the real objects: several are keyed on Salesforce ids the
  cache does not carry).
- **Member card data** the member relay reads off `Contact.custom_data`:
  `member_level__c`, `member_admits__c`, `member_number__c`,
  `member_expires__c` (whatever your membership model keeps on the contact),
  plus a `member_scan__c` custom object with a `collected_at__c` field if you
  want the relay to show recent-scan state.
- **Product-code prefix**: the booking relay only counts timed-ticket
  products whose code starts `visit-` — change it to your store's prefix
  (one occurrence in the relay, one in the view).
- **Sync**: the views read the POS cache, so Contact custom fields must be
  sync-visible (Custom Data Mapping + sync Flow, the same rule as any custom
  object — see the collection's other kits).

## Install

```bash
# dry run:
python3 scripts/install_views.py --org <alias> --store "Your Store"
# post:
POS_VIEWS_CONFIRMED=1 python3 scripts/install_views.py --post --org <alias> \
  --store "Your Store" --with-tile --register-code YOUR-REGISTER-CODE
```

Creates the two relay pages, the six `s_c__Pos_View__c` records (matched by
Identifier; HTML refreshed in place on re-run), and optionally the tile face
view, a "Service" `s_c__Pos_Action_Group__c` (2×2), and the
`s_c__Pos_Action_Item__c` that modal-opens the check-in view. Tile faces are
views with no Identifier, matched by Name.

Then point one outlet's POS layout at the Service group, and add the two
relay pages to your site (the installer creates them; check the POS device
can reach them over HTTPS).

## Put it to work

Concrete deployments this kit's family has served:

- **A retail counter with a loyalty program.** Bind the Member Lookup tile to
  your till outlet. Staff scan a customer card (or type a phone) and the
  customer attaches to the cart — offline — with their level visible so staff
  can apply the right perks.
- **A ticketed venue front desk.** Patrons arrive with a pass QR (or an email
  confirmation). The Check-In tile opens the scan view; the relay resolves
  the booking to a first name and party size, the flow ticks attendance in
  Salesforce as the device queues its write, and staff see "checked in"
  without touching Salesforce.
- **A service desk beyond buying.** The bill-payment example turns the
  register into a place a customer settles an outstanding bill; the
  person-search example shows how "look up this number" flows work when the
  data lives in Salesforce, not the POS cache.
- **Custom products at the counter.** The meal-builder and configurator
  examples show how a register composes a complex item (courses, options,
  live price estimate) before it ever becomes a cart line.

Pair it with: POS outlets/registers/action groups (this kit creates one), the
storefront page system (the two relay pages), and the Contact custom-field
sync pipeline. If you also deploy [`../cart-gift-upsell/`](../cart-gift-upsell/)
for the web cart, the same donation products the panel sells round out a
register-side giving flow.

**Read next:** StoreConnect's
[Point of sale](https://support.storeconnect.com/article/point-of-sale)
documentation, and the
[Liquid Objects hub](https://support.storeconnect.com/article/Liquid-Objects)
for the request/cart drops the views use.

## Org prerequisites

- Salesforce org with StoreConnect installed, `sf` CLI authenticated,
  Python 3 for the installer.
- A store with POS outlets/registers; at least one outlet you can bind the
  tile to.
- For scanning: Chrome-based register (BarcodeDetector) or any browser +
  the jsQR fallback loaded from CDN; a keyboard-wedge scanner also works.

## Effort

Medium. The installer does the record side; the real work in adapting this
kit is the read/write contract (your membership model, your check-in fields,
your product-code prefix) and each view's own branding. Budget a day for a
first adaptation incl. testing on a device.

## Honest limits

- Relay lookups need the network; only check-in *writes* queue offline.
- Views were proven on demo builds and are vendored here de-identified;
  expect to re-verify on your org's POS version (the cache/table behavior
  behind patterns 3 and 5 changed between platform versions and is
  documented in the view comments).
- Prices, funds, and product selectors in the examples are illustrative —
  they exist in the demo orgs and must be re-pointed.

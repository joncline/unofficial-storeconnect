# Working rules (Claude Code in this folder)

POS custom views/tiles and storefront relay pages for a StoreConnect store.
Load `storeconnect-platform` first; use `storeconnect:pos-customization` for
view/tile work and `storeconnect:pos-setup` for outlets/registers.

## What runs where

- `views/view-*.liquid` and `views/example-*.liquid` are `s_c__Pos_View__c`
  HTML documents (Identifiers in the header comments). Tiles are
  `s_c__Pos_Action_Item__c` cells whose Action is `modal:open:view` with
  `view_identifier=<id>`; a tile *face* is a `s_c__Pos_View__c` with NO
  Identifier, matched by Name.
- `views/relay-*.liquid` are **storefront pages** (not POS views): the
  register fetches them server-side. They must stay unlisted, noindex, and
  return minimal PII (first name + last initial only).
- Writes from the device go through Contact custom fields (`record:save`) +
  record-triggered Flows — never try to write keyed objects from a view.

## Proven platform facts (learned the hard way)

- A custom object never gets a POS object store even with a Custom Data
  Mapping; standard-object custom fields do. Projection onto Contact is the
  pattern (see `docs/relay-page-pattern.md` and the comments in
  `view-person-search.liquid`).
- `cart:add_contact` wants `contact_sc_id` = the device cache's
  `s_c__sc_id__c` (same value in the `contact` IndexedDB store under the
  `storeconnect` database).
- Scanners are keyboards: one input field, autosubmit on Enter. Camera
  scanning: BarcodeDetector with jsQR fallback.
- A tile bound to one outlet hides itself elsewhere with the
  `data-pos-hide` marker + `.sc-action-card:has(...)` CSS.

## Install

`scripts/install_views.py` (dry-run default, `POS_VIEWS_CONFIRMED=1` +
`--post` gate, idempotent by Identifier/Name, GET-re-verifies creates).
Relay pages refresh in place by `s_c__Path__c`.

## Conventions in this repo

- No Salesforce IDs, org aliases, or real organization names in any tracked
  file; example copy is functional description.
- Conventional commits, no attribution trailers.

# Website → StoreConnect Import — Solution Design

A design reference for the **website-import** toolkit: how an existing live website
(Wix, Squarespace, WordPress, a custom CMS, …) is replicated into a StoreConnect
store — the architecture, the design decisions and *why* they are that way, and the
StoreConnect platform constraints that shape them. Read this to understand the system
**without re-introspecting the code**.

- **Procedure (how to run, in order):** [`../PLAYBOOK.md`](../PLAYBOOK.md)
- **Sitemap/manifest format:** [`../SITE_SCHEMA.md`](../SITE_SCHEMA.md)
- **Field-level object reference:** [`../StoreConnect Schema.dbml`](../StoreConnect%20Schema.dbml)
- **Sibling toolkit (cross-org *store* migration):** [`../../site-migration/docs/solution-design.md`](../../site-migration/docs/solution-design.md)

> Scope note: this describes intent and rationale. If a script changes, treat the code
> as source of truth and update this doc. Field-level traps live in `PLAYBOOK.md §3`
> and the DBML; this doc does not repeat them.

---

## 1. Goal & approach

Reproduce a source website inside a StoreConnect store — its pages, blog/articles,
catalog (products + prices + media), navigation, and homepage design — either as a
standalone store or under a **subpath** of an existing store (e.g. `/longoverduebooks`
on a shared events store). The default is an **exhaustive** copy; any curation is a
deliberate, flagged exception.

Two design commitments drive everything:

1. **Sitemap-first.** Nothing is imported until an exhaustive manifest of the source
   exists. This makes coverage *measurable* (every URL is accounted for), makes the
   run *resumable* (progress is tracked in the manifest), and forces import decisions
   to surface *before* any writes.
2. **Manifest-driven, idempotent import.** The importer reads the manifest, not the
   live site, and keys every record on a stable identifier so re-runs reconcile rather
   than duplicate.

---

## 2. Architecture & data flow

```
source site ──sitemap.xml──▶  build_sitemap.py  ──▶  sitemap-<prefix>.json
                                (crawl + detail-fetch)   { entries[], media[],
                                                            decisions[], _namespace }
                                                                │
                                          (resolve decisions, --execute)
                                                                ▼
sitemap-<prefix>.json  ──▶  import_site.py  ──▶  StoreConnect org (sf REST)
   (also the progress file)   phased, resumable      pages / articles / catalog /
                                                      media / menus / content blocks /
                                                      theme CSS
                                                                │
                                                                ▼
                              scripts/browser/*  (CDP)  ──▶  source-vs-import visual diff
```

- **`build_sitemap.py`** — crawls the source `sitemap.xml` (and sub-sitemaps) into
  `sitemap-<prefix>.json`: `entries[]` (typed: page / article / article-category /
  product / product-category), `media[]` (URLs to import), and `decisions[]` (import
  choices needing a human). Entry keys are **type-prefixed** so a page, a product, and
  a category that share a last URL segment don't collide (a real bug that mis-attributed
  images before the fix). Curation (`--limit` / `--exclude` / `--no-fetch-details`) sets
  `curated: true` + `curation_notes[]` at the top of the output so a partial crawl is
  never mistaken for a full one.
- **`import_site.py`** — normalizes the manifest into typed buckets, refuses `--execute`
  while any decision is unresolved, then runs phases (theme/CSS → pages → articles →
  catalog → media → menus/content). Progress and the resolved record ids are written
  **back into the manifest** (`record_id` per entry, `_namespace` for roots), so a
  crashed or interrupted run resumes from where it stopped. `get_or_create` is
  create-or-match; field updates to already-imported records are a separate concern
  (see §4, "reconcile vs. re-run").
- **`scripts/browser/`** — CDP screenshot/eval helpers (`cdp_shot`, `cdp_capture`,
  `cdp_eval`) for verifying the result against the source, side by side.

The manifest is the single spine: coverage list, decision log, progress tracker, and
id map, all in one file.

---

## 3. Key design decisions

- **Flat URL prefixing, not nesting.** Subpath imports prefix each page's bare `Path`
  (`/<prefix>-<path>`), because StoreConnect resolves a page at its **own** `Path` —
  `Parent_Id` nesting does *not* affect the URL. Products resolve at `/products/<slug>`,
  articles at `/articles/<path>` (path unprefixed), article-categories at
  `/articles?category=<prefixed-path>`.
- **CSS auto-scoping by page-id.** Every page body renders inside
  `<article id="SC-page-{slug}">`; the importer wraps the source's CSS under
  `[id^="SC-page-{prefix}"]` (native nesting) so an import's styling can never leak onto
  the rest of a shared host store. (Products use `SC-product-<slug>` ids; articles use
  `SC-article-<bare-path>` — see §4 for the scoping consequences.)
- **Curation is opt-in and loud.** Exhaustive is the default; anything less is flagged
  at the top of both the console summary and the manifest.
- **Reconcile over re-fetch.** The importer trusts the manifest; re-running never
  re-crawls unless asked, and idempotency keys (slug/path/identifier/name) mean a second
  run is a no-op on already-created records.

---

## 4. StoreConnect platform constraints that shape the design

These are the platform facts the architecture has to bend around. Field-level traps are
in `PLAYBOOK.md §3`; below are the structural/behavioral ones, including the ones that
cost the most time to discover.

### Visibility & indexing
- **A product needs a category link to exist to the storefront.** An API-created product
  404s on its detail page and is absent from listings/featured blocks until it has a
  `s_c__Products_Product_Categories__c` link — *even with* an active PBE and a past
  `Available_On`. Listing/featured blocks additionally read a **periodic search index**
  that only populates once the org's **sync user** is connected; freshly created records
  surface on the next reindex (not API-triggerable). Budget for this lag — don't diagnose
  a "missing product" until the reindex has run with the sync user connected.
- **A store needs its own taxonomy to route at all** (a themed, home-page'd store still
  404s without one).

### Bookable / appointment products (for services, classes, sessions)
When the source has bookable services (e.g. class bookings), model them as **native
StoreConnect bookable products** rather than static pages:
`Product2` (`s_c__Virtual__c=true`, `s_c__Booking_Duration__c` = minutes) → a
`s_c__Product_Bookable_Location__c` junction → a `s_c__Bookable_Location__c` (with a
required `s_c__Timezone__c`) → one or more `s_c__Availability__c` rules that define the
selectable slots (slot length = `Booking_Duration`; the window must be ≥ one slot).
Slots are **not** pre-generated as `s_c__Bookable_Event__c` rows — those are for one-off
events / block-outs only. Add a PBE for price and a category link for visibility. The
storefront then renders a date/time picker automatically.

### Subpage styling on a shared / events store
- **Scope by id prefix where the element is wrapped.** Page/product bodies carry
  `SC-page-<slug>` / `SC-product-<slug>` ids, so brand CSS scoped under
  `[id^="SC-page-<prefix>"]` / `[id^="SC-product-<prefix>"]` restyles only the import.
- **Use `:has()` where the element is *not* wrapped.** Some theme regions (e.g. the
  event/booking hero, `.SC-EventHero`) render at `body > main` — outside any per-item
  wrapper — and the body id is shared by *all* pages of that type. Scope those with
  `#SC-Main:has([id^="SC-product-<prefix>"]) .SC-EventHero { … }`: the style applies only
  when the page also contains an import-owned wrapper, leaving the host store's own items
  untouched. (Articles use `SC-article-<bare-path>` with no prefix and so can't be
  cleanly scoped — accept the native article template there.)

### Theme changes take time to surface — and can mislead
- **Theme-template pushes clear the storefront edge cache over a few minutes**, not
  instantly. A `push_template` + `Cache_Version` bump *does* surface, but a screenshot
  taken seconds later shows the **old** template. Worse, a fresh **data** change (e.g. a
  blanked field) can surface *first*, making a template edit look like it "did nothing."
  Confirm with an unmistakable marker + poll, or wait 3–5 min — don't conclude a template
  fix failed from a too-soon capture. (When grepping raw HTML to verify, match specific
  hooks like `data-add-to-cart` / `SC-Button-add`, not generic `SC-Button`, which also
  matches header/search/cart buttons and CSS text.)
- **Theme's compiled custom CSS is produced on console publish, not via API** — brand via
  store-record fields (`s_c__Custom_Styles__c`, Head content block) instead; see
  `PLAYBOOK.md §4`.

### Liquid drop predicates can *raise* — guard with `| try:`
A derived drop predicate with no backing field (e.g. `product.available_only_in_bundle?`)
can **raise an error** on API-imported records that lack the relationship scaffolding a
console-created record would have. StoreConnect Liquid **swallows a raising `{% if %}`
condition to `false`**, so every branch gated on that predicate silently falls through —
producing a page that renders *nothing* where a section should be, with no error message.
The tell: flipping the comparison (`== false` → `!= true`) has **zero effect**, because
no ordinary value can skip both a `!= true` guard and an `if X` guard — only a raise can.
Fix: evaluate the predicate once through the `| try:` filter, which catches the raise and
returns `""`, then reference the captured value:

```liquid
{%- assign only_bundle = current_product | try: 'available_only_in_bundle?' -%}
{%- if only_bundle != true %} … add-to-cart … {%- endif %}
{%- if only_bundle == true %} … bundle-only notice … {%- endif %}
```

`| try: 'method?'` is the general remedy for any StoreConnect drop predicate that can
raise on incomplete/imported data.

### Templates render by branch
Product detail templates commonly branch on `current_product.bookable?` — a bookable
branch (event hero + booking panel) and a retail branch (add-to-cart). A store built
only for one kind (e.g. an events store) may have a retail branch that was never
exercised; imported products of the other kind can expose latent bugs there (see the
`| try:` case above). Scope any fix to the relevant branch so the working branch and the
host store's own products stay untouched.

---

## 5. Subdirectory (subpath) hosting — presenting a shared store as standalone

An import can live **under a subpath of an existing store** (e.g. `/longoverduebooks`
on a live events store) instead of in its own store. You reuse the host's domain, cart,
checkout, and search index — nothing to provision — but every page is wrapped by the
host store's theme chrome (header, footer, announcement bar) and rendered through the
host's shared templates, so by default the import looks like part of the host, not like
the source's standalone site.

**Goal:** make the subpath read as the source's own site, while (a) never altering the
host store's own pages, and (b) reusing the host's functional plumbing. Everything below
is data-only or conditionally-scoped template edits — no forked theme.

### The layered technique (use the least invasive that reaches the surface)

1. **Content injection — editable page bodies.** For `s_c__Page__c` pages (home + content
   pages), inject the source's nav at the **top of the body** and append a footer content
   block at the bottom (both are `html` content blocks rendered via
   `{{ all_content_blocks['<id>'].render }}`). The source's page CSS is auto-scoped under
   `[id^="SC-page-<prefix>"]`. This is enough on its own to *add* the source chrome.

2. **Conditional CSS to *hide* the host chrome — the `body:has()` hook.** The host header
   (`#sc-header`) and footer (`#SC-Footer`/`#SC-PreFooter`) render on every page and carry
   no per-import wrapper. Hide them only where the injected nav is present:

   ```css
   body:has(.lob-nav) #sc-header,
   body:has(.lob-nav) #SC-PreFooter,
   body:has(.lob-nav) #SC-Footer { display:none !important; }
   ```

   `.lob-nav` is the import's own nav class, so this fires on import pages **and nowhere
   else** — no host page is touched. **Style the nav/footer classes globally** (unscoped):
   they're import-unique, and global styles are the only way they render correctly on the
   template surfaces in step 3 (a `[id^="SC-page-…"]`-scoped rule won't reach a product or
   article page). For a host sub-element that content injection can't reach (e.g. an event
   hero), scope with `#SC-Main:has([id^="SC-<type>-<prefix>"]) .SC-EventHero { … }`.

3. **Theme-template injection — record detail pages.** Product and article **detail** pages
   are rendered by shared theme templates, not editable bodies. Conditionally render the
   *same* nav/footer blocks from the template, gated on an "is this an import record"
   signal. Because that emits `.lob-nav`, the step-2 `body:has(.lob-nav)` rule then hides
   the host chrome automatically — **one hook covers pages and templates alike.** Keep the
   condition strict so the host store's own products/articles are untouched (see §4,
   "Templates render by branch").

4. **Custom Liquid in a page body — host-native listings.** When a listing needs the host's
   real cards (covers, prices, add-to-cart) but the host's block renders a carousel (e.g.
   `featured_products` is a grid only for ≤3 items, a `tns` carousel above that), render
   your **own** grid over a block's collection with the host card snippet — keeping the
   import's chrome:

   ```liquid
   {% assign shop = all_content_blocks['<grid-block>'] %}
   <div class="sc-grid sc-two-to-three-column sc-gap sc-max-width sc-ms-auto">
   {% for product in shop.products %}{% render "products/card", product: product %}{% endfor %}
   </div>
   ```

   (`all_content_blocks['<id>'].products` *is* reachable from a page body.)

### Detection signals per surface (they are NOT uniform)

| Surface | "Is this the import?" signal |
|---|---|
| Content page | DOM: `[id^="SC-page-<prefix>"]` present |
| Product detail | Liquid: `current_product.slug contains '<prefix>'` (**product slug is prefixed**) |
| Article detail | Liquid `current_article.slug`/`.identifier` is the **bare path, NOT the prefixed DB slug** — slug-prefix detection FAILS; instead exclude the host's own known article(s), or test the article's category path |
| Any surface (CSS) | presence of the injected `.lob-nav` element |

### Coverage matrix (longoverduebooks)

| Surface | Editable? | Technique | Host chrome replaced? |
|---|---|---|---|
| Home + 68 content pages | page body | content injection + `:has()` CSS | ✅ |
| Bookstore (shop grid) | page body | custom Liquid grid (step 4) | ✅ |
| Product detail (books + classes) | theme template | template injection (step 3) | ✅ |
| Article detail (166 posts) | theme template | template injection (step 3) | ✅ |
| Blog index `/articles`, `/products` "All products" | **base template (no editable record)** | — | ❌ still host chrome |

**The remaining gap:** base-theme *listing* templates (the blog index, the all-products
grid) aren't stored as editable `s_c__Theme_Template__c` records in the org, and their
source isn't on hand to override cleanly. Options: build a dedicated import-owned listing
**page** with a custom grid (step 4; loses native pagination/sidebar), or obtain the base
theme source to override the listing template properly.

### Two more subpath-specific fixes

- **Content margins.** A page body renders flush at the viewport edge (the `SC-page-*`
  article has zero horizontal padding; the nav/footer only look inset because they carry
  their own). Contain just the markdown content, leaving brand blocks full-bleed:
  `[id^="SC-page-<prefix>"] > :is(h1,h2,h3,h4,h5,h6,p,ul,ol,dl,blockquote,pre,table,hr,img,figure)
  { max-width:1040px; margin-inline:auto; padding-inline:1.5rem; }`.
- **Nav targets that resolve to host chrome.** A nav link to a base-template listing (e.g.
  "Chapters" → `/articles`) lands on a host-chromed page — an expected consequence of the
  gap above, not a bug.

### Subpath vs. standalone store — the trade-off

Subpath reuses the host's domain, cart, checkout, and search index with zero provisioning,
but you inherit shared chrome + templates that must be conditionally overridden and verified
against the host's own pages. A standalone store owns its entire theme (no `:has()` gymnastics)
but needs its own store record, domain, taxonomy, POS, and sync-user setup. Choose subpath for
a demo/microsite on an existing store; choose standalone when the site is the store.

---

## 6. Verify

- **Counts** — `sf data query "SELECT COUNT() FROM …"` for `Product2`, pages, articles,
  the junctions, and media, against the manifest's expected totals.
- **Reachability** — `curl -s -o /dev/null -w "%{http_code}"` a sample of product / page
  / article URLs (expect 200; a fresh product may 404 until the reindex — §4).
- **Visual parity** — drive `scripts/browser/*` (CDP) to screenshot the source and the
  import side by side (homepage *and* representative subpages), and to probe the rendered
  DOM for specific hooks (e.g. `data-add-to-cart`, booking slots, scoped CSS taking
  effect). For source sites behind a newsletter/cookie lightbox, use a visible browser
  (`cdp_capture.py` attaches to an already-open tab so a human-dismissed popup stays
  dismissed).

---

## 7. Case study — longoverduebooks.com → StoreConnect Events `/longoverduebooks`

First full end-to-end run of this toolkit (2026-07). Source: a Wix bookstore + author-
services site, imported under `/longoverduebooks` on a shared events store.

- **Imported:** 33 priced products (prices scraped from the Wix shop pages' embedded
  JSON), 68 pages, 166 articles, 31 article-categories, 1327 media — driven by a
  sitemap-crawl manifest, with real page/article body content extracted via `trafilatura`
  over the static server-rendered HTML (no headless browser needed).
- **Homepage facsimile:** in-page nav, "Writer-friendly Publishing" hero, a
  `featured_products` "Published Books" grid, and an "Our Classes" grid, all under
  brand CSS auto-scoped to `[id^="SC-page-longoverduebooks"]`.
- **Classes → native bookable products:** the 6 static Wix service pages were retired and
  replaced with 7 bookable-appointment products (virtual Bookable_Location, per-class
  `Booking_Duration`, an Availability rule, PBE, category link); homepage tiles and the
  "Getting Started" grid point at `/products/…`. Verified: real selectable time slots
  render.
- **Class artwork recovery:** the source homepage's class images live in a client-rendered
  Wix Pro Gallery (hashed, not scrapable), but the *same* images were present in the
  "Getting Started" page's extraction as blurred lazy-previews — rebuilt full-res from the
  Wix media ids (`…/v1/fill/w_640,h_440,al_c,q_85,enc_auto/{id}`).
- **Subpage styling:** class/booking pages restyled to the light LOB brand via
  `#SC-Main:has([id^="SC-product-longoverduebooks"]) .SC-EventHero` — the host store's own
  (dark) event pages verified unchanged.
- **Chrome swap (the §5 method):** the events store's header/footer are hidden and the LOB
  nav + an LOB footer block stand in — via content injection on the 68 content pages and
  conditional theme-template injection on product + article detail pages, unified by the
  `body:has(.lob-nav)` hook. The bookstore page is a custom Liquid grid of the 33 books
  (host `products/card` snippet). Verified the events store's own product
  (`Business-in-a-Box-connections-2026`) and article (`blog-post`) keep their host chrome.
  Remaining: the base-template blog index (`/articles`) and all-products listing still show
  host chrome (§5 coverage matrix).
- **Retail add-to-cart bug (the `| try:` case in §4):** book detail pages rendered no buy
  button because the theme's retail branch gated on a *raising* `available_only_in_bundle?`
  predicate; fixed with the `| try:` guard. The import had also stuffed the slug into
  `Product2.ProductCode` (surfacing as a SKU subtitle + JSON-LD `sku`) — blanked on all 33
  books.

Takeaways that generalized back into this doc and the tooling: type-prefixed manifest
keys, resumable progress-in-manifest, CSS `:has()` scoping for unwrapped theme regions,
the layered subpath chrome-swap method (content injection + `body:has(.lob-nav)` +
conditional template injection, §5), the `| try:` predicate guard, and the theme-cache
propagation timing.

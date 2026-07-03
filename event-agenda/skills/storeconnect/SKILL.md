---
name: storeconnect
description: Use this skill when working on StoreConnect (Salesforce-native eCommerce) tasks — Liquid templating, theme templates, content blocks, custom forms, product data mappings, or the StoreConnect data model.
---

# StoreConnect Skill

> General StoreConnect reference, bundled with the `event-agenda` tool as an optional Claude Code skill.
> To use it globally, copy this `storeconnect/` folder into `~/.claude/skills/`.
> It is not agenda-specific; it applies to any StoreConnect build.

## Session Setup

Before modifying any theme templates, take a snapshot. Salesforce has no built-in template history, so an export of the current templates to a local, version-controlled directory is the only undo mechanism.

- If you keep templates in a local repo (a directory with a `theme-templates/` folder and an export script), export/commit the current state first, then edit.
- If there is no local copy, pull the templates down before touching anything and warn the user that changes are otherwise irreversible.

## Purpose
Reference knowledge for working with StoreConnect (a Salesforce-native eCommerce platform) — covering the data model, Liquid templating, custom forms, theme management, and common gotchas.

## Key Objects

| Object | Purpose |
|---|---|
| `s_c__Store__c` | The store record; controls theme, homepage, header/footer content blocks |
| `s_c__Theme__c` | A theme record; sparse override layer over the base theme |
| `s_c__Theme_Template__c` | Individual template files; content is Liquid, JS, or JSON |
| `s_c__Theme_Variable__c` | Key/value pairs accessed in Liquid via `theme_variables['key']` |
| `s_c__Content_Block__c` | A content block instance; `s_c__Template__c` picks which `blocks/*.liquid` renders |
| `s_c__Page__c` | A store page record (title, slug, body markdown) |
| `s_c__Form__c` | Custom form definition; `s_c__Identifier__c` is the Liquid key |
| `s_c__Form_Question__c` | Questions on a form; `s_c__Data_Type__c` drives which snippet renders |
| `s_c__Product_Form__c` | Junction: links a form to a product (`s_c__Form_Id__c` + `s_c__Product_Id__c`) |

## Store Data Model

### `s_c__Store__c` — Key Fields

| Field | Purpose |
|---|---|
| `s_c__Theme_Id__c` | Lookup to active `s_c__Theme__c` — **update this to link a theme** |
| `s_c__Theme__c` | Deprecated restricted picklist for base theme name — do not update |
| `s_c__Body_Content_Block_Id__c` | Content block rendered as homepage body |
| `s_c__Home_Page_Id__c` | Lookup to `s_c__Page__c` (page metadata only, not body content) |
| `s_c__Header_Content_Block_Id__c` | Override header content block |
| `s_c__Footer_Content_Block_Id__c` | Override footer content block |
| `s_c__Head_Content_Block_Id__c` | Content injected into `<head>` |

**Linking a theme to a store** — PATCH `s_c__Theme_Id__c` only (not `s_c__Theme__c`):
```js
// Node.js via sf org display token
await request('PATCH', '/services/data/v66.0/sobjects/s_c__Store__c/{storeId}', {
  s_c__Theme_Id__c: 'themeRecordId'
});
```

### `s_c__Theme_Variable__c` — Theme Variables

Accessed in Liquid as `theme_variables['key']`. Create/update via REST API:

| Field | Purpose |
|---|---|
| `s_c__Theme_Id__c` | Lookup to the theme |
| `s_c__Key__c` | Variable name (e.g. `tickets.url`) |
| `s_c__Value__c` | Variable value |

```js
await request('POST', '/services/data/v66.0/sobjects/s_c__Theme_Variable__c', {
  Name: 'tickets.url',
  s_c__Theme_Id__c: 'themeRecordId',
  s_c__Key__c: 'tickets.url',
  s_c__Value__c: 'https://tickets.example.com'
});
```

### `s_c__Content_Block__c` — Content Blocks

| Field | Purpose |
|---|---|
| `s_c__Template__c` | Restricted picklist — maps to `blocks/{value}.liquid` template |
| `s_c__Identifier__c` | Unique identifier, accessible in Liquid |
| `s_c__Title__c`, `s_c__Subtitle__c` | Block content fields |
| `s_c__Content_Markdown__c` | Markdown body content — exposed as `content_block.content` in `blocks/html.liquid` |
| `s_c__Link_Target__c`, `s_c__Link_Label__c` | Link URL + label — used by `image`, `container` templates |
| `s_c__Image_Id__c` | Linked `s_c__Image__c` record |
| `s_c__Sub_Type__c`, `s_c__Alignment__c`, `s_c__Layout_Style__c` | Styling picklists used by built-in block templates |
| `s_c__Pull_Text_Markdown__c`, `s_c__Summary_Markdown__c` | Supplementary markdown content |

**Built-in `s_c__Template__c` picklist values** (as of v66): `container`, `html`, `image`, `image_beside_text`, `image_text_overlay`, `media`, `slideshow`, `text`, `featured_products`, `featured_categories`, `featured_articles`, `featured_pages`.

**Adding a custom block template** — `s_c__Template__c` is a restricted picklist managed by Salesforce, **not** the StoreConnect portal. Add values via:
> Salesforce Setup → Object Manager → Content Block → Fields & Relationships → Content Template → New Picklist Value

The picklist value must exactly match the `blocks/` filename (e.g. value `kd_homepage` → `blocks/kd_homepage.liquid`).

**Nested Content Blocks — parent/child via junction object.** Parent/child relationships between Content Blocks are NOT a direct lookup — they use the junction object `s_c__Content_Blocks_Children__c`:

| Field | Purpose |
|---|---|
| `s_c__Parent_Id__c` | Lookup to parent Content Block |
| `s_c__Child_Id__c` | Lookup to child Content Block |

Inside a block template, children render via:
```liquid
{%- for child in content_block.children -%}
  {{ child.render }}
{%- endfor -%}
```

The built-in `blocks/container.liquid` wraps this in an `SC-ContentBlockContainer` section with optional header (title/subtitle) — that's what the official themes use for any "list of nested blocks" pattern.

### Rendering a named Content Block from any template

**`all_content_blocks['identifier']`** — the global Liquid accessor for looking up a Content Block by its `s_c__Identifier__c`. Confirmed in base-theme, clean-theme, souvenir-theme, velvet-cascade-theme usage:

```liquid
{{ all_content_blocks['my-cb-identifier'].render }}                         {# render whole CB #}
{{ all_content_blocks[dynamic_identifier] | try: "render" }}                {# safe render #}
{%- assign cb = all_content_blocks['my-cb-identifier'] | default: blank -%} {# assign + use #}
{%- if cb != blank -%}
  {%- for child in cb.children -%}{{ child.render }}{%- endfor -%}
{%- endif -%}
```

Use this (rather than `{% query %}`) for:
- Partner/sponsor/team logo grids — nest `html` or `image` child CBs under a container parent (the SC-native pattern used by storeconnect.com/partners)
- Reusable homepage sections managed via SC admin UI
- Any "list of items" where each item is hand-curated rather than data-driven

**Why prefer nested CBs over `{% query %}`:** no CDM, no sync user FLS, no sync delay, no fragile field-name casing rules. Editable via SC admin UI. The whole structure is visible in SC's native "Content Blocks" section.

### Listing pattern — where to use what

| Data source | Tool | When |
|---|---|---|
| Hand-curated items with images/links (sponsors, partners, team, press) | **Nested Content Blocks** | List is stable, editorial; needs SC admin UI editing |
| SF custom object (agenda events, custom CRM records) | **`{% query 'MyObj__c' %}`** | Dynamic list driven by SF data; custom object only, never standard |
| StoreConnect products | `all_products` / `product.data['field__c']` | Commerce catalogue |
| StoreConnect articles/pages | `all_articles` / `all_pages` | Editorial content with body/hero image |
| Static config | `theme_variables['key']` | Single values, URLs, toggles |
| Standard SF objects (Account, Contact) | **DO NOT** use `{% query %}` — drop is restricted-schema (see next section) | — |

**Wiring up a homepage:**
```js
// 1. Create content block
const cb = await request('POST', '/services/data/v66.0/sobjects/s_c__Content_Block__c', {
  Name: 'Homepage', s_c__Template__c: 'kd_homepage', s_c__Identifier__c: 'homepage'
});
// 2. Set as store body
await request('PATCH', '/services/data/v66.0/sobjects/s_c__Store__c/{storeId}', {
  s_c__Body_Content_Block_Id__c: cb.id
});
```

> ⚠️ **`s_c__Body_Content_Block_Id__c` does NOT render inside `#SC-Main`** — it renders via `{%- render "store/body" %}` which fires *after* the footer. Do not use it to drive homepage body content.

## Theme Template Data Model

```
s_c__Theme__c
  s_c__sC_Id__c          → StoreConnect UUID
  s_c__Imported__c       → synced from StoreConnect
       │
       │ s_c__Theme_Id__c (lookup)
       ▼
s_c__Theme_Template__c
  s_c__Key__c            → path relative to templates/ root
                           e.g. "snippets/custom_forms/forms"
                                → templates/snippets/custom_forms/forms.liquid
  s_c__Content__c        → actual Liquid/JS/JSON content
  s_c__Unique_Theme_Key__c → composite: "themeId:key"
  s_c__sC_Id__c          → StoreConnect UUID for this file
```

The theme is a **sparse override layer** — only customised files exist as records. StoreConnect falls back to the base theme for any key not present.

### Template Directory Structure

```
templates/
  blocks/     → content block templates (key must start with "blocks/")
  helpers/    → template helper utilities
  layouts/    → page layout wrappers
  pages/      → page-level templates (home, product, cart, search, etc.)
  resources/  → static assets (JS, CSS, manifests)
  snippets/   → reusable partial templates
```

The `render` tag uses paths **without** the `snippets/` prefix:
```liquid
render "custom_forms/questions"   {# resolves to snippets/custom_forms/questions.liquid #}
```

## Forms Data Model

```
s_c__Form__c
  s_c__Identifier__c     → key used in Liquid
  s_c__Display_Mode__c   → must match the display_mode in the template (e.g. "add_to_cart")
  s_c__Display_Name__c   → label shown above the form
       │
       │ s_c__Form_Id__c (lookup)
       ▼
s_c__Form_Question__c
  s_c__Data_Type__c      → drives which snippet renders (Text Area, Boolean, etc.)
  s_c__Question_Markdown__c → question label/content
  s_c__Required__c
  s_c__Hidden__c
  s_c__Position__c       → display order
```

**Base theme question types (11):** `boolean`, `date`, `datetime`, `decimal`, `file`, `hidden`, `integer`, `multi_picklist`, `picklist`, `text`, `text_area`

## Custom Data Mappings — Exposing SF Fields in Liquid

StoreConnect does **not** automatically expose custom Salesforce fields. Add a **Custom Data Mapping** via App Launcher → Custom Data Mappings:

| Field | Value |
|---|---|
| Object API Name | e.g. `Product2` |
| Field API Name | e.g. `Minimum_Age_Required__c` |
| Access Level | `Read` or `Read/Write` |

Access in Liquid as:
```liquid
{{ product.data['Minimum_Age_Required__c'] }}
```

**Notes:**
- Adding a mapping triggers a backfill — batch additions together to minimise sync time
- Do not map formula fields (sync issues)
- `Product2` → `product` in Liquid; Price Book Entries are also via `product`
- For Person Accounts write-back: use Account object with `__pc` fields, not Contact `__c`

**Special field types:**
```liquid
{{- Geolocation -}}
{{ product.data['location__c'].latitude }}

{{- Multi-picklist (stored as array) -}}
{% for option in product.data['options__c'] %}{{ option }}{% endfor %}

{{- ID field (use in lookups) -}}
{% assign articles = articles | where: "id", product.data['article_id__c'] %}
```

**Write-back — `update current_customer` ONLY commits inside a CONTROLLER:**

`update current_customer` is a **no-op in a normal page/snippet render** — the value never persists (no error thrown; the record's LastModified doesn't even change). It only commits when run inside a **controller** template that handles a write action. Controllers are registered in the base theme's `controllers.csv` (e.g. `accounts/profiles,update`); create a theme template at the matching key (`controllers/accounts/profiles/update`) to hook in — it *augments* the native action (the base theme ships no controller templates).

To persist a custom field on the logged-in customer from the storefront:

1. **Controller** `controllers/accounts/profiles/update`:
   ```liquid
   {%- if current_request.params.my_field != blank -%}
     {% liquid
       after
         update current_customer, field: "My_Field__c", value: current_request.params.my_field
       endafter
     %}
   {%- endif -%}
   ```
2. **Trigger the action** by submitting StoreConnect's built-in `{% form "account" %}` (it carries the CSRF token and posts to the profile-update route). Add a hidden input for your param and pre-fill the contact fields so the profile isn't blanked:
   ```liquid
   {%- form "account" %}
     {%- assign f = form.fields["email"] %}<input type="hidden" name="{{ f.name }}" value="{{ f.value }}">
     {%- assign f = form.fields["firstname"] %}<input type="hidden" name="{{ f.name }}" value="{{ f.value }}">
     {%- assign f = form.fields["lastname"] %}<input type="hidden" name="{{ f.name }}" value="{{ f.value }}">
     {%- assign f = form.fields["phone"] %}<input type="hidden" name="{{ f.name }}" value="{{ f.value }}">
     <input type="hidden" name="my_field" value="...">
     <input type="hidden" name="commit" value="Update">
   {%- endform %}
   ```
   Submit normally, or in the background: `fetch(form.action, {method:'POST', body:new FormData(form), credentials:'same-origin', redirect:'manual'})`.
3. Requires a **Read/Write** Custom Data Mapping on the field + field-level edit for the StoreConnect sync user. (Person Accounts: write the Account `__pc` field, not Contact `__c`.)

**⚠ HTML-encoding gotcha:** StoreConnect HTML-encodes form-submitted values on write, so a JSON payload `["a","b"]` is stored as `[&quot;a&quot;,&quot;b&quot;]`. Anything parsing the stored value (Apex/Flow `JSON.deserialize`, or reading it back into page JS) must **decode `&quot;`→`"`** first. When injecting a stored value into JS, emit it via `| json` (as a string) and `JSON.parse` it defensively — never as a raw JS literal, or a malformed/encoded value silently breaks the whole script.

## Custom Pages — Fully Designed Layouts

### How SC routes page templates

StoreConnect's template routing uses **built-in keys** for platform-managed routes:

| Template key | Route |
|---|---|
| `pages/home` | `/` (home) |
| `pages/product` | `/products/:slug` |
| `pages/product_category` | `/categories/:slug` |
| `pages/cart` | `/cart` |
| `pages/page` | Default fallback template for `s_c__Page__c` records when no slug-specific template exists |

**A `s_c__Page__c` record is REQUIRED for any custom `/pages/<slug>` URL to route at all** — sandbox and prod alike. Pushing a theme template `pages/<slug>.liquid` without a corresponding Page record produces a 404, not a render of the template. Empirically verified 2026-05-22 in a sandbox (the previously-believed "sandbox routes theme templates directly" was wrong — the sandbox page had a Page record all along).

For a `s_c__Page__c` record whose `Path__c` is `pages/foo`, SC first looks for a `s_c__Theme_Template__c` with `s_c__Key__c = 'pages/foo'` and renders via that. If none exists, it falls back to `pages/page`. Both patterns are valid — pick based on how you want to organise the content.

**No CDM sync delay for new pages.** Once both records are created, the URL is live immediately (HTTP 200 within seconds). The hours-long CDM sync wait applies to custom field mappings, not Page/Theme_Template records.

### `Path__c` gotcha — URL path, must be unique per store

`s_c__Page__c.Path__c` is **the URL path this page maps to**, not a pointer to which theme template to use. Two rules:

1. **No leading slash** — `Path__c = 'pages/sponsors'`, NOT `'/pages/sponsors'`. The SC admin UI saves it with a leading slash, causing a 404. Fix via CLI.
2. **Must be unique per store** — reusing a reserved path (e.g. setting `Path__c='pages/page'` in the hope SC will dispatch via the default template) triggers a validation error on update: `"A Route Mapping already exists for Path /<path> in store..."`. If the collision was created before the constraint was enforced, the symptom is a silent 404 on page load.

**Rule of thumb:** always set `Path__c` to match the slug — `pages/sponsors-dev` for a page with slug `sponsors-dev`.

```bash
sf data update record \
  --sobject s_c__Page__c \
  --record-id <ID> \
  --values "s_c__Path__c='pages/sponsors'" \
  --target-org <alias>
```

The page is then accessible at `/pages/sponsors` on the storefront.

### The `s_c__Page__c` record registers the route — it is MANDATORY

The route exists **only** because of the `s_c__Page__c` record. A `pages/<slug>` theme template (Pattern A) or a `pages/page.liquid` branch (Pattern B) supplies the *content* — but **with no `s_c__Page__c` record for the slug, `/pages/<slug>` returns 404 regardless of what templates exist.** (Confirmed the hard way: a `pages/cdm-test` *template* alone 404'd; creating the `s_c__Page__c` record made the route live.)

Create the record via API — the admin UI saves `Path__c` with a leading slash (→ 404), so use CLI/REST. Mirror an existing working page record exactly:

| Field | Value (slug `cdm-test`) | Notes |
|---|---|---|
| `Name` | `CDM Test` | |
| `s_c__Slug__c` | `cdm-test` | bare slug |
| `s_c__Path__c` | `pages/cdm-test` | slug prefixed with `pages/`, **no leading slash** |
| `s_c__Store_Id__c` | `<store Id>` | required reference |
| `s_c__Unique_Store_Path__c` | `Store-<storeId>:Path-pages/cdm-test` | composite key; settable on insert, must follow this format |
| `s_c__Title__c` | `CDM Test` | |

**No CDM sync delay for page/template records** — a new `s_c__Page__c` + its template/snippet go live within **seconds** (the hours-long delay only affects custom-*field* mappings). So a *persistent* 404 means the route isn't registered (missing record, or a non-unique `Path__c`), not a cache lag.

### Pattern A — dedicated page template (idiomatic)

For a custom page at `/pages/sponsors-dev`:

1. **Create `s_c__Page__c`** with `s_c__Slug__c='sponsors-dev'`, `s_c__Path__c='pages/sponsors-dev'`, `s_c__Store_Id__c=<store-id>`, `s_c__Visible__c=true`. Required — without this record the URL 404s regardless of theme templates.
2. **Create a `s_c__Theme_Template__c`** with `s_c__Key__c='pages/sponsors-dev'`. Content can be the full page markup, or a thin wrapper that renders a body snippet:
   ```liquid
   {%- render "sponsors_dev_body" -%}
   ```
3. (Optional) **Create a body snippet** `s_c__Theme_Template__c` with `s_c__Key__c='snippets/sponsors_dev_body'` containing the actual page content. Keeps the page template thin and snippet content reusable.
4. Push via `./scripts/import-template.sh theme-templates/pages/sponsors-dev.liquid`

SC routes `/pages/sponsors-dev` to this template once the Page record exists.

### Pattern B — dispatcher from `pages/page`

When you want `pages/page.liquid` to handle multiple custom pages with shared `current_request.path` branching:

**`pages/page.liquid`:**
```liquid
{%- if current_request.path == '/pages/sponsors' -%}
  {%- render "sponsors_body" -%}
{%- elsif current_request.path == '/pages/agenda' -%}
  {%- render "agenda_body" -%}
{%- else -%}
<article id="SC-page-{{ current_page.identifier }}">
  {%- render "shared/page_header", heading: current_page.title, sub_heading: current_page.subtitle, modifier: "sc-container sc-mb" %}
  <section class="sc-padding-inline">
    {{ current_page.body_content }}
  </section>
</article>
{%- endif -%}
```

Each body snippet needs its own `s_c__Theme_Template__c` record. The `s_c__Page__c.Path__c` must still be unique per slug (e.g. `pages/sponsors`) — SC falls back to `pages/page.liquid` when no `pages/sponsors` template exists.

Use Pattern B when you want shared logic (layout, shell, auth checks) across several simple pages. Prefer Pattern A when each page has distinct markup.

### Nav links to custom pages

Use `{{ current_store.home_path }}pages/sponsors` (no leading slash after `home_path`) to build page URLs in Liquid:

```liquid
<a href="{{ current_store.home_path }}pages/sponsors">Sponsors</a>
```

## Homepage Pattern

### Use `pages/home.liquid`, not a content block

`body_content` (rendered inside `#SC-Main`) for the homepage is driven by the **`pages/home.liquid` theme template**, not by content blocks. The correct approach for a fully custom homepage:

1. Create `pages/home.liquid` as a `s_c__Theme_Template__c` record with `s_c__Key__c = 'pages/home'`
2. Put all homepage HTML/Liquid there — it renders directly inside `#SC-Main`
3. Use `theme_variables['key']` for any configurable values (ticket URLs, image URLs, etc.)

```js
// Create pages/home template
await request('POST', '/services/data/v66.0/sobjects/s_c__Theme_Template__c', {
  s_c__Key__c: 'pages/home',
  s_c__Theme_Id__c: 'themeRecordId',
  s_c__Content__c: homepageLiquid
});
```

**Do NOT** set `s_c__Body_Content_Block_Id__c` on the store for the homepage — this field renders via `store/body` which fires *after* the `<footer>`, not inside `#SC-Main`.

### Fixed-header spacing on the homepage

If the theme uses a `position: fixed` header, `#SC-Main` starts at `y=0`. Add `padding-top: 64px` to `#SC-Main` globally (in `snippets/header.liquid`) for other pages, but **zero it out inside the homepage template** so the hero section runs full-bleed:

```css
/* Inside pages/home.liquid or blocks/kd_homepage.liquid <style> */
#SC-Main { padding-top: 0 !important; margin-top: 0 !important; }
```

The hero's own top padding (e.g. `padding: 7rem 2rem 5rem`) provides enough clearance for the nav.

## Auth & Customer Account URLs

These are the confirmed live URLs for StoreConnect customer auth — do not guess, use these:

| Action | URL |
|---|---|
| Sign in | `/auth/sign_in` |
| Register | `/accounts/register` |
| Password reset | `/auth/password/new` |
| Account dashboard | `/account` |

**Template key for the login page**: `pages/auth/login` (maps to `/auth/sign_in`)

**Login form**: use `{%- form "login" %}` (SC's built-in tag), not a raw `<form action="/auth/session">`. Field names come from `form.fields["username"]` and `form.fields["password"]`.

**`current_store` path variables that exist**: `login_path`, `account_path`, `forgot_password_path`, `logout_path`, `orders_path`, `subscriptions_path`. There is **no** `register_path` or `password_reset_path` — use the hardcoded URLs above.

**Registration flow**: after submitting `/accounts/register`, the customer receives a verification email. They cannot log in until they verify their email address.

## Gotchas & Known Issues

### Never put literal `{% %}` / `{{ }}` inside JS or CSS comments

StoreConnect runs the **entire** theme template through Liquid *before* the embedded `<script>`/`<style>` ever reaches the browser. A literal Liquid delimiter inside a **JavaScript or CSS comment is still parsed as a real tag** — and a malformed one crashes the whole page.

```js
// WRONG — Liquid parses this bare {% query %} and throws a syntax error,
// blanking the page:  "Liquid syntax error (line N): valid syntax: {% query <object> as <var> ... %}"
var x = 1; // StoreConnect's {% query %} cache lags on deletes

// RIGHT — describe tags in prose, no delimiters:
var x = 1; // StoreConnect's query-cache lags on deletes
```

The same applies to `{{ ... }}` output tags in comments. Symptom: rendering halts at the offending line, so all markup **below** it disappears (the page renders truncated — e.g. a 158KB page collapses to 45KB and loses its body wrapper); markup above still emits. After any template push, sanity-check the live render size, and use the SC rendering-errors panel (it pinpoints `template line N`).

### `current_customer.data[]` — Works for Custom Fields Only
`current_customer.data['FieldName__c']` IS the correct accessor for **custom fields** on the Contact (per official SC docs, Setup → Data Mapping workflow). Create a Custom Data Mapping for the field, then access via `.data['Field_API_Name__c']`. Example from SC docs:
```liquid
Favorite Color: {{ current_customer.data['Favorite_Color__c'] }}
```

**What does NOT work on `current_customer.data[]`:**
- Standard fields like `Id` — `.data['Id']` returns blank even with a mapping record. There is no confirmed Liquid accessor for the SF Contact ID from `current_customer` (`sfid`, `contact_id`, `salesforce_id`, `sf_id` all return `undefined method`). If you need the SF Contact ID on the frontend, fetch it via a server-side proxy or expose it through another mechanism.

**Direct properties (no `.data[]`):** `current_customer.email`, `current_customer.first_name`, `current_customer.last_name`, `current_customer.id` (SC UUID — NOT the SF Contact ID).

**Blank vs undefined:** `.data['Field__c']` returning blank usually means the field is null on the Contact record itself, OR the Heroku Connect sync hasn't propagated the mapping yet. Verify the field has a value in SF before debugging the Liquid.

Always guard property access with `{%- if current_customer -%}` to avoid strict-mode errors when the customer is blank.

### `{% query %}` — Works for Custom Objects, but with Quirks

`{% query %}` IS a real tag that works against arbitrary SF custom objects (not just SC-native ones). It is an **inline assignment**, not a block — there is **no `{% endquery %}`**:

```liquid
{% query 'AgendaEvent__c' as events %}
{% for e in events %}
  {{ e.name }} — {{ e.isactive__c }}
{% endfor %}
```

See the **Querying Custom SF Objects** section below for full semantics. Three gotchas that will bite:

1. **Every field you access needs a `s_c__Custom_Data_Mapping__c` record** with the matching Object + Field API name. Missing mapping → field raises `undefined variable` at read time.
2. **`| default:` does NOT catch `undefined variable` errors.** It only substitutes for blank/false/empty values. If a field has no mapping, `{{ record.foo__c | default: "" | json }}` outputs **nothing** (not `""`), silently breaking your JSON. Audit mappings before emitting JSON.
3. **Filters only work on PK/FK fields** (`sfid` or `*__c` lookup fields). Filtering on scalar fields (text, boolean, date) throws `Liquid error: internal`.

### Empty Arrays in Liquid
Liquid has no literal empty-array syntax. Use the split trick to initialise variables that the JS layer expects to be arrays:
```liquid
{%- assign _sessions = "" | split: "," -%}
```
This renders as `[]` via `{{ _sessions | json }}`, preventing JS crashes when data isn't available yet.

### Strict Variable Mode — Dot Access on Blank Throws Errors
SC's Liquid runs in strict variables mode. Accessing `.name`, `.data`, `.id` etc. on a blank/nil variable throws `undefined variable <property>` — it does not silently return nil as standard Liquid does. Always initialise variables before accessing their properties, and guard `current_customer` access with an `if` check.

### Liquid `formaction` Quotes — Critical
Inside `{{ }}` output tags, **always use unescaped double quotes**. Escaped quotes break the filter silently:

```liquid
{# CORRECT #}
formaction="{{ form.path | params: after: "product" }}"

{# WRONG — breaks Add to Cart / Buy Now #}
formaction="{{ form.path | params: after: \"product\" }}"
```

### Form Display Mode Must Be Set Before Junction
`s_c__Display_Mode__c` must be set on `s_c__Form__c` **before** creating the `s_c__Product_Form__c` junction record. If it's null at junction creation time, the form won't appear in `product.custom_forms`. Fix: delete and recreate the junction record.

### Sync Behaviour
- Template changes (`s_c__Content__c`) flush SC's template cache, but the rendered **page HTML is separately CDN-cached** on the bare URL — a pushed template can keep serving the old (or just-broken) render for minutes. Verify with a cache-buster: `…/pages/foo?cb=<random>` bypasses the CDN page cache and shows the fresh render immediately.
- `s_c__Product_Form__c` junction records sync quickly
- If a form shows linked in Salesforce but not on the storefront, delete and recreate the junction record

### `{% query %}` cache lags on DELETES too — ghost records

The `{% query %}` data layer lags on **deletes**, not just creates (see CDM sync delay below). A custom-object row **deleted in Salesforce keeps arriving in `{% query %}` results** on the storefront for a while (minutes–hours). With empty `Name`/`Title__c` it renders as a **blank/ghost card** — and any field that defaults (e.g. an empty `SessionType__c` → a default `"Breakout"` badge) makes the ghost look like a real item. Stale datetimes can even spawn a phantom day/section.

**Defend in the template** so cache lag can never render junk — skip records with no identity:
```js
// in the per-record loop, before pushing:
if (!(d(s, 'Title__c') || s.name)) return;   // ghost/blank record — skip
```
When a deleted record still shows, confirm it's gone in SF (`SELECT Id FROM Obj__c WHERE Id='…'` → 0 rows) → it's cache lag; wait it out or rely on the guard, don't re-debug.

### `sf api request rest` Requires `mode: raw`
The `sf api request rest` CLI command requires `"mode":"raw"` in the body JSON or it throws `No 'mode' found in 'body' entry`. Use the Node.js `https` module directly instead — get the token and instance URL from `sf org display --json`:

```js
const { execSync } = require('child_process');
const https = require('https');
const org = JSON.parse(execSync('sf org display --target-org ALIAS --json').toString()).result;
// org.accessToken, org.instanceUrl
```

### JS Quantity Field Dependency
The attendees JS requires an `input[name="quantity"]` on the page — it returns early if not found. For bookable products this is inside `{% if product.can_add_to_cart? %}`.

### Header Search — Do Not Use `{%- render "header/search" %}` Outside `.SC-Navbar_inner`

SC's search snippet requires `.SC-Navbar_inner` as an ancestor to be initialised by SC's JavaScript. Two additional traps:

1. **Direct children of `.SC-Navbar` that aren't `.SC-Navbar_inner` are hidden by SC's base CSS.** Placing the rendered snippet or any custom element directly inside `.SC-Navbar` (without the inner wrapper) will make it invisible.
2. **Moving the snippet outside `.SC-Navbar` entirely** (e.g. into the utility bar or a right-actions div) means SC JS never finds it — it renders to nothing.

**Reliable pattern** — skip the SC snippet and render your own icon + form:

```html
<div class="hnz-search-wrap">
  <form class="hnz-search-form" action="{{ current_store.search_path }}" method="get" role="search">
    <input type="search" name="q" placeholder="Search…" class="hnz-search-input"
           aria-label="Search site" autocomplete="off" />
  </form>
  <button type="button" class="hnz-search-icon" id="hnz-search-toggle"
          aria-label="Open search" aria-expanded="false">
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none"
         stroke="currentColor" stroke-width="2" stroke-linecap="round"
         stroke-linejoin="round" aria-hidden="true">
      <circle cx="11" cy="11" r="8"/>
      <line x1="21" y1="21" x2="16.65" y2="16.65"/>
    </svg>
  </button>
</div>
```

Expand/collapse via JS (toggle `.is-open`, `max-width` transition on the form, dismiss on outside click or Escape):

```js
var toggle = document.getElementById('hnz-search-toggle');
var wrap   = toggle && toggle.closest('.hnz-search-wrap');
var input  = wrap  && wrap.querySelector('.hnz-search-input');
if (toggle && wrap && input) {
  toggle.addEventListener('click', function () {
    var open = wrap.classList.toggle('is-open');
    toggle.setAttribute('aria-expanded', open);
    if (open) input.focus();
  });
  document.addEventListener('click', function (e) {
    if (wrap.classList.contains('is-open') && !wrap.contains(e.target)) {
      wrap.classList.remove('is-open');
      toggle.setAttribute('aria-expanded', 'false');
    }
  });
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      wrap.classList.remove('is-open');
      toggle.setAttribute('aria-expanded', 'false');
      toggle.focus();
    }
  });
}
```

Place this element in the header's actions area (outside `.SC-Navbar`) — it has no SC JS dependency and always renders.

## Template Version Control

Template content lives in Salesforce records with no built-in undo. Use export/import scripts:

```bash
# Snapshot current state (auto-commits if changed)
./scripts/export-templates.sh
./scripts/export-templates.sh "snapshot: before updating add_to_cart"

# Roll back a single template
git checkout HEAD -- theme-templates/snippets/products/product/add_to_cart.liquid
./scripts/import-template.sh theme-templates/snippets/products/product/add_to_cart.liquid

# Roll back all templates
git checkout HEAD -- theme-templates/
for f in $(find theme-templates -type f ! -name "*.meta"); do
  ./scripts/import-template.sh "$f"
done
```

### Directory Structure

```
theme-templates/
  snippets/...
  resources/...
  *.meta   ← sidecar files (Salesforce Id + Key), committed alongside content
```

## Liquid Reference

### Global Objects

| Object | Available on | Key Properties |
|---|---|---|
| `current_store` | All pages | `name`, `email`, `currency`, `address`, `logo`, `timezone`, `home_path`, `search_path` |
| `current_customer` | All pages | `id`, `email`, `first_name`, `last_name`, `vip?`, `orders`, `addresses` |
| `current_account` | Account pages | `balance`, `points`, `credit_limit` |
| `current_cart` | All pages | `items`, `item_count`, `subtotal`, `tax`, `shipping`, `total`, `promotion` |
| `current_product` | Product pages | `id`, `name`, `product_code`, `path`, `pricing`, `images`, `categories`, `brand`, `in_stock?`, `on_sale?` |
| `current_product_category` | Category pages | `name`, `description`, `products` |
| `current_order` | Order pages | `order_number`, `status`, `total`, `items` |
| `current_page` | Page records | `title`, `body_content`, `published_at` |
| `current_article` | Article pages | `title`, `author`, `publish_on`, `image`, `body_content`, `categories` |
| `current_request` | All pages | `path`, `params`, `referrer`, `user_agent` |
| `current_flash` | All pages | `alert`, `notice` |
| `current_breadcrumbs` | All pages | Iterable: `crumb.path`, `crumb.name` |
| `current_search` | Search page | `query`, `total`, `products` |
| `theme_variables` | All pages | Access via `theme_variables["key"]` |
| `store_variables` | All pages | Access via `store_variables["key"]` |
| `session_variables` | All pages | Access via `session_variables["key"]` |
| `all_products` | All pages | Lookup: `all_products["slug"]`; Paginate: `all_products.page(n, per)` |
| `all_product_categories` | All pages | Lookup: `all_product_categories["slug"]` |
| `all_pages` | All pages | Lookup: `all_pages["slug"]` |
| `all_articles` | All pages | Paginate: `all_articles.page(n, per)` |

### Key Liquid Tags

```liquid
{%- assign var = value -%}
{%- default var: fallback -%}          {# snippet parameter defaults #}
{%- capture var -%}...{%- endcapture -%}
{%- render "snippet", key: val -%}     {# preferred over include #}
{%- layout "application" %}           {# wrap page in layout #}
{%- require "scripts/foo.js" -%}       {# load asset once per page #}
{%- cache "key", items: [obj] -%}...{%- endcache -%}
```

### Common Filters

```liquid
{{ price | money }}                    {# $1,234.56 #}
{{ rate | percentage }}                {# 15% #}
{{ date | date: "%B %d, %Y" }}         {# January 14, 2026 #}
{{ date | time_ago }}                  {# 2 hours ago #}
{{ var | default: "fallback" }}
{{ "key" | t }}                        {# translation #}
{{ "key" | t: name: product.name }}   {# translation with interpolation #}
{{ "logo" | asset_url }}
{{ arr | where: "on_sale?", true }}
{{ arr | sort: "name" }}
{{ arr | group_by: "primary_category.name" }}
{{ obj | json }}
{{ str | escape }}
{{ str | strip_html }}
```

### Liquid Controllers

Controllers run at lifecycle hooks: `{% before %}`, `{% after %}`, `{% final %}`. Located in `templates/controllers/`.

```liquid
{%- comment -%} Redirect unauthenticated users {%- endcomment -%}
{% before %}
  {%- if current_customer == blank -%}
    {%- redirect to: "/auth/login", alert: "Please sign in" %}
  {%- endif -%}
{% endbefore %}
```

**`controller.do_action` tasks:**

| Task | Parameters |
|---|---|
| `cart.add` | `product_identifier`, `quantity`, `price` |
| `cart.update` | `cart_item`, `quantity` |
| `cart.remove` | `cart_item` |
| `cart.empty` | — |
| `cart.select` | `cart_identifier` |
| `cart.clone` | `cart_identifier` |
| `promotion.apply` | `code` |
| `promotion.remove` | `code` |
| `promotion.clear` | — |
| `pricebook.set` | `pricebook_id` |
| `pricebook.clear` | — |
| `shipping.set` | `price`, `name` |

**Passing data to views:**
```liquid
{% before %}
  {%- assign featured = all_products["featured-item"] -%}
  {{ controller.set_variables featured_product: featured }}
{% endbefore %}
```
Access in templates: `{{ controller.variables.featured_product.name }}`

### Pagination Pattern

```liquid
{%- assign page_number = current_request.params.page | default: 1 -%}
{%- assign products_page = all_products.page(page_number, 12) -%}

{%- for product in products_page.results -%}
  {% render "product_card", product: product %}
{%- endfor -%}

{%- if products_page.total_pages > 1 -%}
  {%- if products_page.previous_page -%}
    <a href="?page={{ products_page.previous_page }}">Previous</a>
  {%- endif -%}
  <span>Page {{ products_page.current_page }} of {{ products_page.total_pages }}</span>
  {%- if products_page.next_page -%}
    <a href="?page={{ products_page.next_page }}">Next</a>
  {%- endif -%}
{%- endif -%}
```

### Forms (Built-in Actions)

```liquid
{%- comment -%} Add to cart {%- endcomment -%}
<form action="/cart_items" method="post">
  <input type="hidden" name="product_id" value="{{ product.id }}" />
  <input type="number" name="quantity" value="1" min="1" />
  <button type="submit">Add to Cart</button>
</form>

{%- comment -%} Apply promo {%- endcomment -%}
<form action="/carts/{{ current_cart.id }}/promotion" method="post">
  <input type="text" name="code" /><button>Apply</button>
</form>

{%- comment -%} Login / Registration {%- endcomment -%}
<form action="/auth/session" method="post">...</form>
<form action="/auth/registration" method="post">...</form>

{%- comment -%} Search {%- endcomment -%}
<form action="/search" method="get">
  <input type="text" name="query" /><button>Search</button>
</form>
```

---

## Theme System

### Theme Structure

```
my-theme/
├── templates/
│   ├── pages/        # Full page templates (home, product, cart, checkout, etc.)
│   ├── snippets/     # Reusable partials
│   ├── blocks/       # CMS content block templates
│   ├── layouts/      # Page wrappers (application.liquid, account.liquid)
│   ├── helpers/      # Utility templates (delivery_options, etc.)
│   └── controllers/  # Request lifecycle hooks
├── translations/     # en.csv, fr.csv (Key,Value format)
├── variables.csv     # Theme config key/value pairs
├── assets.json       # CDN asset URL mappings
└── resources/        # JS/CSS source (esbuild pipeline)
    └── src/
        ├── scripts/packs/   # Entry points
        └── styles/packs/    # Entry points
```

**Theme resolution order:** Custom theme → Base theme → Built-in. Only override what you need.

### variables.csv

```csv
Key,Value
products.per_page,12
products.comparisons,false
images.ratio.height,5
images.ratio.width,4
checkout.delivery_windows.use_days,false
```

Access in Liquid:
```liquid
{%- assign per_page = theme_variables["products.per_page"] | default: 12 -%}
```

### assets.json

```json
{ "logo": "https://cdn.example.com/logo.png" }
```

Access in Liquid: `{{ 'logo' | asset_url }}`

### Building Resources

```bash
cd resources/
npm install
npm run watch    # development
npm run build    # production (minified, fingerprinted)
```

### Deploying a Theme

```bash
npm run build
zip -r my-theme.zip templates/ translations/ resources/dist/ variables.csv assets.json
# Upload via StoreConnect admin → Themes → Import Theme
# Preview: ?theme-preview=THEME_ID before activating
```

### Official Themes

| Theme | Best For | Notes |
|---|---|---|
| **Base** | Starting point | Complete template set, all pages |
| **Clean** | Retail/Fashion | Minimalist, sliders, sticky header |
| **Elegance** | Fashion/Beauty | Upsell modal, image zoom, cart sidebar |
| **Corporate** | B2B/Services | Full-width hero, professional footer |
| **Simple Donations** | Non-profits | Donation forms, progress bars, campaign tracking |

All repos: https://github.com/GetStoreConnect

### Layout Pattern

```liquid
{%- comment -%} layouts/application.liquid {%- endcomment -%}
<!DOCTYPE html>
<html lang="{{ current_store.locale }}">
<head>
  <title>{{ current_store.name }}</title>
  {% require "styles/theme.css" %}
</head>
<body>
  {% render "header" %}
  <main>{{ yield }}</main>
  {% render "footer" %}
  {% require "scripts/theme.js" %}
</body>
</html>
```

```liquid
{%- comment -%} In a page template {%- endcomment -%}
{%- layout "application" %}
<h1>{{ current_product.name }}</h1>
```

### Translation Support

`translations/en.csv`:
```csv
Key,Value
products.add_to_cart,Add to Cart
products.price_with_tax,Price includes {{ tax_rate }}% tax
```

```liquid
<button>{{ "products.add_to_cart" | t }}</button>
{{ "products.price_with_tax" | t: tax_rate: 10 }}
```

---

## Custom Data & Custom Objects (Liquid Query Side)

> See also: **Custom Data Mappings** section above for the Salesforce setup steps.

### Accessing Custom Fields

```liquid
{{ product.data.fabric_type }}          {# mapped field (lowercase snake_case) #}
{{ product.data['Fabric_Type__c'] }}    {# or use the Salesforce API name #}
{{ contact.data.loyalty_tier }}
{{ account.data.tax_exempt_id }}
```

**Special field types:**
```liquid
{%- comment -%} Address {%- endcomment -%}
{{ contact.data.shipping_address.street }}
{{ contact.data.shipping_address.city }}

{%- comment -%} Multipicklist (stored as array) {%- endcomment -%}
{% for option in product.data['options__c'] %}{{ option }}{% endfor %}

{%- comment -%} Geolocation {%- endcomment -%}
{{ product.data['location__c'].latitude }}
{{ product.data['location__c'].longitude }}
```

### Querying Custom SF Objects — `{% query %}`

`{% query %}` is an **inline assignment**, not a block (no `{% endquery %}`). Empirically confirmed behaviour (2026):

```liquid
{% query 'AgendaEvent__c' as events %}
{% query 'AgendaEvent__c' as e, sfid: 'a2u000000000000AAA' %}   {# PK filter #}
{% query 'AgendaFavorite__c' as favs, contact__c: '003000000000000AAA' %}  {# FK filter #}
```

#### Object name convention

- **Non-namespaced custom objects**: use the exact API name as-is, preserving PascalCase — e.g. `'AgendaEvent__c'`, `'Contact_Skills__c'`. Variants with underscore-insertion (`'Agenda_Event__c'`) or lowercase (`'agendaevent__c'`) return empty.
- **Namespaced custom objects**: transform the namespace prefix with underscore insertion and lowercase the rest — `co__Book__c` → `'c_o__book__c'`, `sc__Something__c` → `'s_c__something__c'`.
- **Standard objects**: use the API name as-is — `'Contact'` works.

#### Field access on query result records

Fields are exposed **directly on the drop** (not under `.data`, which is only for `current_customer` / `product` drops):

| Access | Returns |
|---|---|
| `record.sfid` | Salesforce 18-char ID (e.g. `a2u000000000000AAA`) — **always available, no mapping needed** |
| `record.name` | `Name` field (lowercased, no `__c`). ⚠ **Needs its own Custom Data Mapping for `Name`** — `sfid` is free, `Name` is NOT. Without the mapping it returns **blank silently** (no error). |
| `record.id` | Heroku Connect integer PK — **ignore**, use `sfid` |
| `record.fieldname__c` | Any custom field, **flat-lowercased with `__c` preserved** (e.g. `IsActive__c` → `record.isactive__c`, `StartDateTime__c` → `record.startdatetime__c`) |
| `record.s_c__field__c` | Namespaced field — same underscore-insertion as object names |
| `record.lookup__c` | For lookup (`__c` reference) fields: returns the **sfid string** of the related record, **not** a traversable drop. Join client-side by matching sfids. |

```liquid
{% query 'AgendaSession__c' as sessions %}
{% for s in sessions %}
  <h3>{{ s.name }}</h3>
  <p>Track: {{ s.trackname__c }}</p>
  <p>Event sfid: {{ s.agendaevent__c }}</p>   {# lookup → plain string #}
{% endfor %}
```

#### Filters — PK / FK only

Filters only work on primary key (`sfid`) and foreign key (lookup `__c`) fields. **Filtering on scalar fields** (text, boolean, date, checkbox) throws `Liquid error: internal`.

```liquid
{# ✅ works — PK #}
{% query 'AgendaEvent__c' as e, sfid: 'a2u000000000000AAA' %}

{# ✅ works — FK #}
{% query 'AgendaFavorite__c' as my_favs, contact__c: current_contact_sfid %}

{# ❌ errors internally — scalar field #}
{% query 'AgendaEvent__c' as e, isactive__c: true %}
{% query 'AgendaEvent__c' as e, name: 'My Event' %}
```

For scalar-field filtering, query unfiltered and filter client-side in Liquid `{% if %}` or JS.

#### Custom Data Mapping is mandatory per field

Every field that `{% query %}` results access (including reading in a `for` loop or serialising to JSON) must have a corresponding `s_c__Custom_Data_Mapping__c` record. **This includes the standard `Name` field** — only `sfid` is free. Without a mapping:

- **Custom field** (`foo__c`): accessing it raises **`Liquid error: undefined variable <field>`**; output is **empty** (not nil, not the `default:` fallback), silently breaking JSON. `| default:` only catches blank/false/empty *values*, NOT undefined-variable *errors*.
- **Standard `Name`**: even worse — it raises **no error at all**, just returns an **empty string**. So records render with blank names and zero diagnostic output. ⚠ This is the insidious one: nothing in the page or error panel points at it.

**Real-world bite (agenda tooling, twice):** the setup script mapped each object's `Id` + custom fields but never `Name`. `AgendaLocation__c` column headers and `AgendaSpeaker__c` speaker details both rendered blank in prod — the linking/query worked, only the names were empty. `AgendaSession__c` escaped it because sessions display by `Title__c`, not `Name`. **Rule of thumb: if an object is displayed by its `Name`, explicitly add a `Name` Custom Data Mapping.**

Audit mappings against every field you reference (incl. `Name`). The script `scripts/create-agenda-mappings.js` in this tool is a good template for batch creation — add `{ obj: 'X__c', field: 'Name', access: 'Read' }` for any object shown by name.

#### Mapping must precede data — sync ordering matters

Custom object sync only works when the CDM mapping is created **first**, and the SF data is added **afterward**. The order is:

1. Create the `s_c__Custom_Data_Mapping__c` records for the object + every field you'll expose
2. **Then** insert/update records on the custom object in Salesforce

If data already existed before the mapping was added, sync may not pick it up — re-creating the mapping or no-op-touching each row to force a re-sync may be required. If the standard recipe (mapping first, then data) doesn't behave as expected, escalate to ops rather than guessing — there are sync-pipeline knobs only they can see.

This is distinct from the field-level backfill noted earlier (adding a new field's mapping on an already-synced object). Custom-object-level sync onboarding is the order-sensitive case.

#### `| json` on a drop — doesn't work

`{{ record | json }}` returns `{"record":{}}` (the drop's serialization stub). To emit JSON for a record, **manually construct the object** by iterating fields:

```liquid
<script>
var AG_RAW = {
  sessions: [
  {%- for s in sessions -%}
    {
      "id":   {{ s.sfid | default: "" | json }},
      "name": {{ s.name | default: "" | json }},
      "startDateTime": {{ s.startdatetime__c | default: "" | json }}
    }{%- unless forloop.last %},{%- endunless -%}
  {%- endfor -%}
  ]
};
</script>
```

#### Strict variable mode — drops can't be iterated as key/value pairs

`{% for pair in record %}` returns an empty enumeration on query-result drops. You can't enumerate available keys to discover the schema; you must know field API names up front.

#### Resolving current customer → Contact sfid

`current_customer.data['Id']` returns blank even with a `Contact.Id` Custom Data Mapping. Common resolution paths:

- **Filter Contact by email** — but scalar-field filters don't work, so you'd need to iterate all Contacts and compare `c.email` — and `c.email` on a Contact drop may itself raise `undefined variable` in strict mode.
- **Use a Contact custom field to store the SC UUID** (e.g. `sc__sc_id__c`) and filter by that FK-style: `{% query 'Contact_Skills__c' as skills, contact__s_c__sc_id__c: current_customer.id %}` (this is the only pattern that works today for reliable contact-scoped queries).

If neither option is workable, fall back to server-side resolution (Liquid Controller, Vercel proxy, or emit all records to JS and filter client-side).

#### `{% redirect %}` from a snippet doesn't redirect

When a `pages/page.liquid` template branches via `current_request.path` to `{% render "my_body" %}`, any `{% redirect to: ... %}` tag inside `my_body.liquid` does not actually redirect — the snippet keeps rendering. Put auth guards in `pages/page.liquid` itself, not the rendered snippet.

#### Troubleshooting

**First step — ALWAYS ask the user to paste the SC rendering-error console output.** StoreConnect's site preview exposes a "rendering errors" panel that lists every `Liquid error: ...` with the offending template line number. This is *far* faster than adding debug markers or re-deploying speculative fixes. Example output:

```
Liquid error (pages/home line 854): undefined variable sponsor_year__c
Liquid error (pages/home line 854): undefined variable sponsor_logo_url__c
Liquid error (pages/home line 859): undefined variable sponsor_year__c
```

That pinpoints the exact line + the missing variable — no guesswork, no debug scaffolding needed.

Common errors:

- **Empty `size` on `{% query %}`** → object name is probably wrong. Try exact API name as-is first; only lowercase + underscore-insert for namespaced objects.
- **`undefined variable <field>` at render** → three possible causes, check in this order (see full workflow below):
  1. Missing `s_c__Custom_Data_Mapping__c` for that Object+Field
  2. Missing field-level read on the StoreConnect sync/storefront user's permission set
  3. CDM sync delay — new mappings can take hours (possibly overnight) to propagate to the storefront data layer
- **Your JSON `JSON.parse` fails in the browser** → check the error panel for `undefined variable` entries, which will list unmapped fields whose empty output broke the JSON syntax.
- **`Liquid error: internal` on a filter** → filtering by a scalar field; switch to client-side filtering or filter by `sfid` / FK lookup.

#### Checking permission sets for storefront data access

When `{% query %}` returns `undefined variable <field>`, the field isn't reaching the storefront's data layer. StoreConnect syncs Salesforce data via an integration user — that user's permission sets must have field-level read on every custom field you expose via CDM.

**Step 1 — identify the StoreConnect sync user and its permsets.** StoreConnect typically installs a user named something like `SC Sync` (Username often `support@storeconnect.com`) plus a handful of managed permsets:

```bash
# Find StoreConnect-managed permsets
sf data query --query "SELECT Name, Label FROM PermissionSet WHERE Name LIKE 'storeConnect%' OR Label LIKE '%StoreConnect%'" --target-org <alias>

# Typical managed permsets:
#   storeConnect_Sync              — the sync user runs as this
#   storeConnect_Sync_standard     — standard-license variant
#   storeConnect_Administrator
#   storeConnect_Content_Manager
#   storeConnect_Order_Manager
#   StoreConnect_Theme_Manager

# Find users assigned to the sync permset
sf data query --query "SELECT Assignee.Username, Assignee.Name, Assignee.IsActive FROM PermissionSetAssignment WHERE PermissionSet.Name = 'storeConnect_Sync'" --target-org <alias>
```

**Step 2 — audit FLS on the field for that permset.** Compare against a known-working field on the same object:

```bash
# Check FLS on the broken field
sf data query --query "SELECT Parent.Name, PermissionsRead FROM FieldPermissions WHERE Field = 'Account.Sponsor_Year__c' AND PermissionsRead = true" --target-org <alias>

# Compare against a working custom field's FLS
sf data query --query "SELECT Parent.Name FROM FieldPermissions WHERE Field = 'AgendaEvent__c.IsActive__c' AND PermissionsRead = true" --target-org <alias>
```

If the broken field has strictly fewer permsets, that's your smoking gun.

**Step 3 — grant the missing FLS.** You **cannot** grant directly on a StoreConnect-managed permset via REST/CLI — you'll get:

```
CANNOT_MODIFY_MANAGED_OBJECT: Cannot modify managed object: entity=FieldPermissions, component=null, state=MANAGED_INSTALLED
```

Two valid approaches:

1. **Deploy via metadata** — edit the project's own (un-managed) permset XML (e.g. a `KdAb_*` permset) to include `<fieldPermissions>` for the field, then `sf project deploy start`. The sync user needs to be assigned to that permset.
2. **Create a dedicated un-managed permset** just for the storefront's required fields and assign it to the SC sync user. Useful when you don't want to touch an existing one.

Then assign to the sync user:
```bash
sf org assign permset --name <YourPermSet> --target-org <alias> --on-behalf-of <sync-user-username>
```

**Step 4 — wait for sync.** After FLS is granted, expect a delay (minutes to hours) before the storefront picks up the change. The memory `feedback_sc_cdm_sync_delay.md` flags this explicitly — don't re-diagnose during the wait window.

**Gotcha on CDM field-name casing.** The `s_c__Field_API_Name__c` on a `s_c__Custom_Data_Mapping__c` record should match the SF API name **exactly** (including case, e.g. `Sponsor_Year__c` not `sponsor_year__c`). If a mapping record was edited in the UI or via CLI update, verify the casing is preserved — mismatched casing may prevent the field from resolving. Access in Liquid is always flat-lowercased (`record.sponsor_year__c`) regardless of the CDM stored casing.

---

## External Documentation

- Help: https://help.getstoreconnect.com
- Support Portal: https://support.storeconnect.com
- Base Theme: https://github.com/GetStoreConnect/base-theme
- Elegance Theme: https://github.com/GetStoreConnect/elegance-theme
- Migration Guide: https://getstoreconnect.com/v1/articles/news/migrating-components-to-content-block-template

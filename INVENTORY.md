# Project inventory

The [top-level README](README.md) has the short version. This file goes deeper
per project: what it demonstrates, what your org needs to run it, roughly how
much work it is, what you get from reading it, and where to go for reference
material. A machine-readable mirror of this file lives in
[`INVENTORY.json`](INVENTORY.json).

## Reference sources

Each "go deeper" citation points into one of two local folders on the
repository's home box:

- **KB** (`storeconnect-knowledge-base/`): Jon's StoreConnect knowledge base,
  a locally kept documentation corpus for the platform covering themes,
  Liquid, custom data, catalog, POS, and AI agent patterns, plus the open
  `storeconnect-*` skills pack. These are working copies of the platform
  documentation, kept locally; they are not support output from
  StoreConnect, and anything consequential should be verified against the
  live product docs.
- **Demos** (`storeconnect-demos/`): Jon's demo development workspace, with
  worked demo store builds, runbooks, and pattern notes captured while
  building them.

## simple-lms

Turns StoreConnect **Articles** into a self-paced learning management system.
Articles are the lessons, a custom object holds per-learner progress, theme
templates render the course dashboard and lesson player, and a Liquid
controller writes completion back to Salesforce. Includes sequential lesson
unlocking, self-scored Markdown quizzes, and a three-state gated dashboard
(public, signed in without access, member).

**What it demonstrates**

- Objects: `s_c__Article__c` lessons ordered by `Sequence__c`, an
  `Article_Category__c` typed `course_lessons`, and one custom object
  `Lesson_Progress__c` (`Contact__c`, `Course__c`, `Lesson_NN__c` lookups to
  Article, `Lesson_NN_Progress__c` picklists: Not Started / In Progress /
  Completed).
- Flows: a sync flow on the progress object calling
  `s_c__SyncRecordChangesInvocable` (required so storefront writes become
  readable in Liquid), plus an enrollment flow that creates the progress row.
- Theme templates: `pages/article` (lesson player and quiz engine),
  `controllers/articles/index` (completion write-back),
  `snippets/articles/grid` and `snippets/articles/card` (dashboard). Theme
  assets (pagination JS/CSS) upload through the admin UI because assets
  cannot be created by API.
- Liquid patterns: `{% query %}` against a custom object (full API name,
  lowercase filter keys), `{% update %}` without `| cast`, and
  `current_request.params` piped through `| unescape`.

**Org prerequisites**

- StoreConnect v21.1 or later (custom objects must exist in the custom-data
  pipeline).
- Salesforce admin access to create the progress object and the Flows.
- A customer account and membership story for gating: a purchased product, a
  free registration, or manual grants.

**Effort.** Medium. Roughly a day of setup (one object, two Flows, four theme
template records, two assets, config token replacement); lesson authoring
continues afterward.

**What you gain**

- A complete gating and progress pattern you can drop in as-is or borrow for
  any member-only content.
- A short, hard-won conventions doc (`docs/storeconnect-liquid-conventions.md`)
  for custom-object Liquid work.
- The sync-lag trap and its fix: Liquid reads a replica, so every write path
  needs the sync Flow active.

**Go deeper**

- KB `docs/Developer_Documentation/working-with-liquid/liquid-techniques/liquid-query.md`:
  how custom objects become queryable, and why a Custom Data Mapping alone
  returns zero rows without the sync Flow.
- KB `docs/Help_Documentation/store-configuration/storeconnect-sync/sync-custom-objects-using-flows.md`:
  the exact create/update plus delete Flow recipe the kit's sync flow
  implements.
- KB `docs/Developer_Documentation/object-references/article-object-reference.md`:
  the Article drop and fields the lesson templates read.

## site-migration

Replicates a StoreConnect store from a source org into another org (a sandbox,
a scratch org, or another production) or forks it inside a single org. An
interactive orchestrator runs the step scripts in dependency order,
dry-run by default with per-step confirmation, and a reference store backup
(STO) ships under `reference/` so you can see the expected shape.

**What it demonstrates**

- The full store data model in one pass: `s_c__Store__c` with pricebook
  wiring, store variables, and logo; tier `Pricebook2`/`PricebookEntry`;
  hierarchical categories and the `Product_Category_Hierarchy` tree;
  `Product2` with entries across all pricebooks; `s_c__Media__c` (org-wide)
  with product-media and content-block junctions; pages, articles, menus;
  content blocks with page junctions and featured associations; theme
  templates plus custom content-block template picklist values; a default
  POS (anonymous checkout Contact, outlet, register); and store-user roles
  for web console and website builder access.
- Operational discipline: shared `sf` REST helpers in `scripts/lib.py`, every
  script idempotent on a documented key, dry-run default, and the
  `StoreConnect Schema.dbml` field reference.

**Org prerequisites**

- `sf` CLI authenticated to both orgs.
- The StoreConnect managed package installed in the target, plus a sync user
  created and connected there.
- Python 3.

**Effort.** Higher. The runbook and the orchestrator carry the sequencing, so
a first successful cycle is mostly following the runbook; expect per-target
follow-up (domain path, storefront title, org-specific lookups).

**What you gain**

- Dependency order for building out a complete store record by record.
- The reuse-versus-fork model: org-wide records (products, media,
  pricebooks, template picklists) are reused; per-store records (categories,
  content, theme) are created fresh.
- The same-org clone caveats in one place: page slugs are org-wide unique,
  content blocks are org-wide, and a theme matched by Name would couple
  edits to both stores.
- A read, confirm, dry-run, approve, execute, verify loop you can reuse for
  any scripted Salesforce migration.

**Go deeper**

- KB `docs/Help_Documentation/getting-started/installation-prereqs/how-to-create-a-storeconnect-sync-user.md`:
  the target-side sync user the runbook's setup step covers.
- KB `docs/Developer_Documentation/object-references/content-block-object-reference.md`:
  content blocks and the junction objects the homepage step rebuilds.
- Demos `docs/store-build-patterns.md`: REST-create gotchas these scripts
  pre-empt (commerce parity fields on product create, a standard pricebook
  entry before a custom one, media reachable via `s_c__Url__c`).

## ai-content-agent

A scoped **API-only user** pattern for letting an AI agent edit StoreConnect
content without access to pricing, orders, customers, or org configuration.
A permission set plus a provisioner script create the user on a free
Salesforce Integration license; your agent authenticates as that user, so
Salesforce itself enforces the boundary.

**What it demonstrates**

- Least-privilege layering: the packaged StoreConnect Content Manager and
  Theme Manager permission sets, plus a custom `SC_Agent_CMS_Extras` set
  covering POS layout config CRUD, page/article tags, the traits and
  variants family, and read/edit (no create, no delete) on `Product2`
  content fields only.
- The API-only profile pattern: the user drives the API but is blocked from
  the Salesforce UI.
- Two agent auth flows: refresh-token web login (`sf org login web`) for
  long-running agents, and an External Client App with OAuth client
  credentials for headless services.
- Boundary verification: queries that should succeed and should fail, run as
  the agent.

**Org prerequisites**

- The StoreConnect managed package installed (the set references `s_c__`
  objects and assigns packaged sets).
- `sf` CLI admin access, and a free Salesforce Integration license seat.

**Effort.** Low. Deploy one permission set and run one idempotent provisioner
script; under an hour.

**What you gain**

- A ready-made least-privilege recipe with a deliberate exclusion list
  (pricing, orders, carts, customers, brand Account records).
- A persona template: swap packaged sets and tailor the custom set for
  catalog, pricing, or fulfillment agent roles.
- An auditable agent identity: every change stamps as the agent user,
  separate from humans.

**Go deeper**

- KB `docs/AI/use-ai-agents-with-storeconnect.md`: the platform's own view of
  building with agents, including staged changes held for approval.
- KB `docs/AI/manage-agent-access.md`: the console side of agent access
  (store roles, tokens, expiry), which complements the Salesforce-side
  boundary this project sets.
- KB `docs/AI/agent-recipes.md`: multi-stage agent build sequences to pair
  with a scoped agent user.

## event-agenda

A conference agenda on your storefront: a public filterable schedule page,
per-attendee favorites that persist to Salesforce, and an internal Lightning
builder app for staff. Six custom objects, generated sync Flows, and an
installer that deploys deployment, permissions, mappings, and templates in
one run.

**What it demonstrates**

- Objects: `AgendaEvent__c`, `AgendaLocation__c`, `AgendaSession__c`,
  `AgendaSpeaker__c`, `AgendaSessionSpeaker__c`, `AgendaFavorite__c`, with
  validation rules and a `FavoriteCount__c` counter.
- Flows: twelve generated record-triggered flows (create/update plus delete
  per object) calling the StoreConnect: Sync Record Changes invocable.
- Custom Data Mappings created at install time by script, because they are
  configuration records and not deployable metadata.
- Storefront write-back: the `controllers/accounts/profiles/update` template
  writes a favorites JSON field on Contact, then a trigger splits it into
  `AgendaFavorite__c` rows.
- An internal LWC agenda builder reading the same objects through a small
  Apex service, with permission sets and groups and a documented role matrix.

**Org prerequisites**

- A Salesforce org with StoreConnect installed, `sf` CLI auth, and
  Node.js 18 (built-in modules only). Windows users run scripts from
  Git Bash.

**Effort.** Higher. It is the most complete example here (Salesforce
metadata, Liquid, installer, and five docs), but `scripts/install.sh` does
the heavy lifting and seed data previews the result.

**What you gain**

- A full custom-object-to-storefront lifecycle, including the delete path
  that most examples skip.
- The favorites write-back pattern through an accounts/profiles controller,
  reusable for any "save it back from the storefront" feature.
- A permissions matrix and a troubleshooting doc covering sync lag and
  page-record override gotchas.

**Go deeper**

- KB `docs/Developer_Documentation/object-references/custom-data-mapping-object-reference.md`:
  the mapping object, including the Access Level setting behind read and
  write.
- KB `docs/Help_Documentation/store-configuration/storeconnect-sync/sync-custom-objects-using-flows.md`:
  the create/update plus delete flow split the generated flows implement.
- KB `docs/Developer_Documentation/working-with-liquid/liquid-controllers/accounts-profiles-controller-reference.md`:
  the controller family the favorites write-back extends.

## website-import

Stands up a StoreConnect store from an existing external website. A sitemap-first
crawl stages the source into JSON (`SITE_SCHEMA.md` is the input contract); a
14-step playbook builds a new store in dependency order; and a scripted
importer (`scripts/import_site.py`) folds a site into an existing store under
a path prefix, with dry run, a go-live flag, and rollback. Verification helpers
drive a browser over CDP.

**What it demonstrates**

- Field-level build order with the considerations that cost the most time:
  products need their commerce parity fields on REST create, the standard
  pricebook must have an entry before a custom `PricebookEntry`,
  `s_c__Media__c` identifier and URL rules, `s_c__Page__c` path versus slug,
  and the trait system behind left-side filters.
- The visibility model: there is no store-wide publish; changes surface
  through the sync pipeline, staged templates, and cache behavior.
- A rollback-bounded import shape: everything lands under an identifiable
  prefix namespace so an import can be removed cleanly.
- Authoritative schema reading: `StoreConnect Schema.dbml` holds the field
  reference the build order leans on.

**Org prerequisites**

- `sf` CLI authenticated to a target org with the StoreConnect package
  installed (namespace `s_c`; the README lists the package ID for a blank
  org). Optional: python3 for batch staging and slug sanitizing.

**Effort.** Higher. Extraction is per-site by nature; the build itself is the
playbook's ordered steps, or a dry-run importer run in the existing-store
mode.

**What you gain**

- The dependency order and idempotent create pattern for any from-scratch
  store build, website or not.
- Field-level considerations that otherwise take the longest to discover.
- A rollback-bounded way to add a subpath storefront to an existing store.
- A worked case study in `docs/solution-design.md` with the platform
  constraints that shaped the design.

**Go deeper**

- Demos `docs/store-build-patterns.md`: field gotchas captured on a working
  store build (product parity fields, pricebook ordering plus the
  inactive-pricebook trap, media URL rules, style block CSS channels).
- Demos `orgs/sc-gtm-pfcrm/stores/gumshoe/docs/runbook.md`: a worked, scripted
  from-scratch store build (dry-run by default, gated writes, idempotent by
  natural key) to compare against the playbook's manual order.
- KB `docs/Help_Documentation/products/product-traits.md`: trait categories,
  types, and values behind the left-side filter step.

## enhanced-text-editor

A rich-text and markdown field editor LWC for Salesforce record pages,
**vendored from StoreConnect Labs** (GetStoreConnect) rather than being an
original project of this repository. It began as `richTextReloaded` by
Harrison (@harrymato) and was extended by the StoreConnect team; this folder
holds the genericized `scFieldEditor` bundle, with the full credit list and
change history in its README.

**What it demonstrates**

- A Lightning Web Component for record pages, driven by App Builder
  properties (field API name, view modes, supported modes, max lines,
  divider).
- Editing StoreConnect's markdown fields (`s_c__Body_Markdown__c`,
  `s_c__Description_Markdown__c`) and standard rich text fields, with field
  level security awareness, localStorage auto-backup and recovery
  comparison, and a restricted toolbar that avoids formats Salesforce stores
  unreliably.
- A Media Library shortcut to the `s_c__Media__c` home and a markdown help
  link.
- The vendoring pattern: keeping an external solution's provenance and
  credits intact while repackaging it into this collection.

**Org prerequisites**

- A Salesforce org to deploy the component bundle into (`sf` CLI, VS Code,
  or Workbench). It is plain Salesforce metadata; the `s_c__` markdown
  fields and Media Library link make it purposeful in a StoreConnect org.

**Effort.** Low. Deploy one component bundle and drop it onto a record page.

**What you gain**

- Comfortable admin-side editing of the long markdown bodies StoreConnect
  content actually uses, without round-trips through edit screens that
  render as plain textareas.
- An honest reuse example: how to vendor community or Labs work with lineage
  and credits preserved.

**Accuracy note.** The README's file-structure section names three
`richTextReloaded` internal docs (improvements, implementation plan, test
plan) that live with the upstream project and are not present in this folder.

**Go deeper**

- KB `docs/Help_Documentation/site-content/using-content-blocks/how-to-use-markdown.md`:
  the Markdown dialect those content fields contain.
- KB `docs/Developer_Documentation/working-with-liquid/liquid-filters/markdown-filter-reference.md`:
  the server-side GFM-with-allowlist pipeline Markdown fields render through
  on the storefront.
- Demos `orgs/sc-gtm-pfcrm/stores/gumshoe/base-theme-snapshot/SOURCE.md`: the
  provenance-note pattern (upstream source, capture date, read-only
  reference) this folder follows for vendored material.

## Summary

| Folder | What it demonstrates | Who it helps |
|---|---|---|
| [`simple-lms/`](simple-lms/) | Gated, self-paced courses built from Articles, a progress object, a write-back controller, and sync Flows | Anyone selling or delivering course-like member content on a storefront |
| [`site-migration/`](site-migration/) | Full store replication across orgs, and careful forks within one org, with idempotent `sf` CLI scripts | Agencies and ops teams moving, forking, or sandboxing stores |
| [`ai-content-agent/`](ai-content-agent/) | A Salesforce-enforced, least-privilege API user pattern for AI content agents | Teams letting AI assistants edit storefront content |
| [`event-agenda/`](event-agenda/) | A storefront feature built end to end from custom objects, sync Flows, Custom Data Mappings, and theme templates, plus an internal LWC app | Builders adding their own data-driven features to a storefront |
| [`website-import/`](website-import/) | A from-scratch store build from existing website content, REST only, with a rollback-bounded import path | Anyone migrating a live site into StoreConnect |
| [`enhanced-text-editor/`](enhanced-text-editor/) | A vendored StoreConnect Labs LWC for editing rich text and markdown fields on record pages | Editors and admins who author StoreConnect content inside Salesforce |

## Attribution

Reference citations above come from Jon's local StoreConnect KB folder
(`storeconnect-knowledge-base/`) and demo workspace (`storeconnect-demos/`)
on the repository's home box, not from StoreConnect support. The KB is a
working copy of the platform documentation; verify anything consequential
against the live product docs.

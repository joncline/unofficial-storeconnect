# website-import — External website → StoreConnect

Standing up a complete StoreConnect store from an existing external website (a partner's
customer site): catalog, media, taxonomy, homepage/content, and storefront styling.

**Audience: someone — or an agent — starting from scratch.** No pre-built tooling pipeline is
assumed. Everything you need is in this folder: this orientation, the full step-by-step
**`PLAYBOOK.md`**, and the StoreConnect schema **`StoreConnect Schema.dbml`**. You can do the
whole migration with just the `sf` CLI and the schema.

> Not the same as **cross-org** migration (moving a store *between Salesforce orgs*), which lives
> in the sibling `../site-migration/` folder. This is for building a *new* store from a *live
> website* that has no StoreConnect data yet.

## Prerequisites

1. **Salesforce CLI** (`sf`) installed, with a StoreConnect org authenticated:
   ```
   sf org login web --alias my-org
   ```
2. **StoreConnect managed package** installed (namespace `s_c`). Package ID for a blank org:
   `04tRE000002mWvhYAE`.
3. **`StoreConnect Schema.dbml`** — your schema source of truth.
4. `python3` (optional — for slug-sanitizing and driving batch loads from JSON).

No proprietary tooling required.

## The only two commands you need

**Read** — SOQL query:
```
sf data query --target-org my-org --query "SELECT Id, Name FROM s_c__Store__c"
```
**Write** — REST create (POST) / update (PATCH), body in a JSON file referenced with `@`:
```
sf api request rest "/services/data/v62.0/sobjects/Product2" --method POST --target-org my-org --body @product.json
```
- **Never** use `sf org display` tokens in raw `curl` — they expire mid-run. `sf api request
  rest` / `sf data query` refresh auth for you.
- Namespaced fields are `s_c__Field__c`; standard objects (Product2, PricebookEntry, Account,
  Order) have no prefix.
- Batch: a small `python3` script reading staged `catalog.json`, calling the above per record,
  **query-before-create** so re-runs converge (idempotent).

## The schema is in the DBML — learn it there, don't guess

`StoreConnect Schema.dbml` (65 tables, 161 relationships) is the authoritative field-level map.
**Before creating any record, look up its table** for exact field API names, picklist options,
defaults, and foreign keys — this avoids the `INVALID_FIELD` / `FIELD_CUSTOM_VALIDATION_EXCEPTION`
errors that cost the most time.
```
# All fields + notes for one object:
awk '/^Table s_c__Store__c/,/^}/' "StoreConnect Schema.dbml"
# Every FK relationship touching an object (what links to what):
grep -i "product_category" "StoreConnect Schema.dbml" | grep '^Ref'
```
Column `note:` carries the **default** and valid **picklist options**; `Ref:` lines give the
**FK graph** — which is where the build order comes from. The DBML is a dated snapshot; if a
create rejects a listed field, confirm live with `sf sobject describe --sobject <Object>
--target-org my-org` (a field you can't see is usually FLS-hidden, not absent).

## Next: `PLAYBOOK.md`

The step-by-step process — the up-front **import-target decision** (§0: new store vs. into an
existing store, at the root or under a subpath), source-site extraction, the 14-step build order,
the field-level considerations table, theme/styling via store-record fields, and how changes become
visible (there is **no** store-wide "Publish"). Read it as you work, step by step.

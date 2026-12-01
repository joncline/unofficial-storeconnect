# Scheduled pricing — install runbook

Install order matters: **metadata → Custom Data Mappings → theme templates → schedule rows.**
The store page reads nothing until all four exist.

Every write step is dry-run by default. Posting requires both the `--post`
flag and its environment gate, and every create is re-read (GET) after the
write to confirm it landed.

## 0. Prerequisites

- `sf` CLI authenticated to the target org (StoreConnect package installed).
- A store with a theme and at least one price book the storefront uses.
- A bookable product to schedule prices for (the mechanism also works for
  plain retail products — point the controller at retail by relaxing the
  `bookable?` check; the demo shipped as bookable).
- Python 3 for the installer script.

## 1. Deploy the metadata

```bash
# validate first (writes nothing):
./scripts/deploy_metadata.sh <org-alias>
# real deploy:
SP_META_CONFIRMED=1 ./scripts/deploy_metadata.sh --deploy <org-alias>
```

This ships ~22 components: `SP_Product_Price_Schedule__c` (object, 8 fields,
5 validation rules), two `Product2` fields for the special-price-day count,
five record-triggered Flows (unique key, count create/update/delete, and the
two StoreConnect sync flows), and the `SP_Price_Schedule_Admin` permission
set. Assign that permission set to store admins.

Assign it, then confirm the object exists:

```bash
sf data query --query "SELECT Id FROM SP_Product_Price_Schedule__c LIMIT 1" -o <org>
```

## 2. Install the storefront pieces

Before running, set the picklist values on `Price_Books__c` to your store's
price book **names** (Setup → `SP Product Price Schedule` → Fields). The
shipped field is an open picklist (any price book name can be added).

```bash
# dry run first:
python3 scripts/install_store.py \
  --org <org-alias> \
  --store "Your Store Name" \
  --theme "Your Theme Name" \
  --pricebook "Your Store Price Book" \
  --product-code YOUR-PRODUCT-CODE

# post:
SP_STORE_CONFIRMED=1 python3 scripts/install_store.py --post ...same args...
```

The installer creates, in order:

1. **Four theme templates** on your theme:

   | s_c__Key__c | File | Role |
   |---|---|---|
   | `snippets/products/product/add_to_cart` | `theme/snippets-products-product-add_to_cart.liquid` | Base-theme override; renders the price display inside the booking form |
   | `controllers/carts/add` | `theme/controllers-carts-add.liquid` | The price that is **sold** — server-side override from the schedule |
   | `snippets/scheduled_price` | `theme/snippets-scheduled_price.liquid` | Date→price lookup against the schedule object |
   | `snippets/schedule_prices` | `theme/snippets-schedule_prices.liquid` | Product page display: date list, per-slot annotations, range |

2. **Read Custom Data Mappings** for the seven fields the theme reads
   (`Product__c`, `Visit_Date__c`, `Price_Mode__c`, `Value__c`,
   `Price_Books__c`, `Reason__c`, `Active__c`). A CDM only registers the
   object as queryable — visibility comes from the sync Flows deployed
   in step 1.

3. **Seed rows** in `SP_Product_Price_Schedule__c` for the product from
   `--product-code` (or your own CSV with `--rows date,mode,value,reason`).

Re-running the installer is safe: existing templates, mappings, and rows
print `SKIP`.

## 3. Verify end to end

Measured facts from the proven build — treat as the acceptance bar:

- **Row create/edit → page.** Add or edit a row and re-check the storefront
  product page after ~2 minutes (measured: an edit showed on the page in
  under two minutes). Never re-write because a change is not visible yet;
  propagation is asynchronous.
- **Cart and order carry the override.** Add to cart on a scheduled date:
  the cart line shows the scheduled price, and after checkout the Salesforce
  order line's `Unit Price` equals it. `s_c__Cart_Item__c` stores
  `Unit_Price__c` and `Override_Price__c = true`.
- **Members and other price books untouched.** A price book that no row
  names (member/tier books) keeps its own price. Confirm by adding a member
  cart line on a scheduled date.
- **Duplicate and range guards.** A second row for the same product + date
  is refused (the unique-key flow); try a percentage of 150 — it is refused
  by validation.
- **Tamper resistance.** The browser submits nothing the controller reads:
  the visit date comes from the cart line's own booking and the amount from
  the schedule record. The product-page script is display-only.

## 4. Gotchas learned on the working build

- **The override price must be passed to `cart.update` as a string.** A
  decimal literal/float raised. `42.0` worked, `38.5` did not.
- **The object name in `{% query %}` must be all lowercase**
  (`sp_product_price_schedule__c`). The CamelCase API name raises inside a
  controller.
- **A half-pushed controller template redirects add-to-cart to the home
  page.** Template pushes take about a minute to apply; after pushing a
  controller change, wait, then re-verify before testing.
- **Propagations**: template pushes ~1 min; CDM/sync rows ~2 min. Verify by
  re-query and browser re-check; never re-write on lag.
- **The availability slot feed has no price field** (`/async/availabilities`
  returns dates, times, counts only) — per-date pricing must come from a
  custom surface like this schedule object.

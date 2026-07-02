# Installation

This guide covers a full manual install.
If you just want the fast path, run `./scripts/install.sh <org>` and follow its final checklist; each step below maps to one step of that script.

---

## Prerequisites

- A Salesforce org with **StoreConnect installed**.
- **Salesforce CLI** (`sf`) authenticated to that org.
- **Node.js 18 or newer** (the scripts use only built-in modules, no `npm install`).
- On Windows, run the shell script and Node commands from **Git Bash**, not `cmd` or PowerShell.
- `jq` is not required.

---

## Step 0: Configure

Copy the example config and fill in your org's values:

```bash
cp agenda.config.example.json agenda.config.json
```

| Key | What it is | How to find it |
|---|---|---|
| `orgAlias` | Your `sf` CLI org alias | `sf org list` |
| `themeId` | The StoreConnect theme record Id | `sf data query -o <org> -q "SELECT Id, Name FROM s_c__Theme__c"` |
| `storeId` | The StoreConnect store record Id | `sf data query -o <org> -q "SELECT Id, Name FROM s_c__Store__c"` |
| `pageSlug` | URL slug for the agenda page | Your choice, defaults to `agenda` |
| `siteBaseUrl` | Your storefront base URL | Used only to print the final page link |

`agenda.config.json` is gitignored, so your org-specific IDs never get committed.

---

## Step 1: Deploy the Salesforce metadata

```bash
sf project deploy start --target-org <org> --test-level RunLocalTests --wait 30
```

This deploys the six custom objects, the `Contact.AgendaFavorites__c` field, the Apex classes, the favourites trigger, the twelve sync flows, the LWC bundle, the four tabs, the Agenda Builder app, and all permission sets and groups.
`RunLocalTests` runs the packaged Apex tests as part of the deploy.

Deployment order is resolved automatically because the whole tree deploys at once.

---

## Step 2: Assign permissions

Assign the admin bundle to yourself so you can create data:

```bash
sf org assign permset --target-org <org> --name Agb_AdminGroup
```

Assign the storefront user (guest or authenticated community user that serves the page) the read, write, and Contact-FLS sets:

```bash
sf org assign permset --target-org <org> --name Agb_Attendee_Read
sf org assign permset --target-org <org> --name Agb_Attendee_Write
sf org assign permset --target-org <org> --name Agb_StorefrontFavorites_Write
```

For the guest user, assign on the site's guest user profile in Setup, or use `--on-behalf-of`.
See docs/PERMISSIONS.md for the full role matrix.

---

## Step 3: Create the StoreConnect Custom Data Mappings

```bash
node scripts/create-agenda-mappings.js <org>
```

This creates the `s_c__Custom_Data_Mapping__c` records that expose the agenda fields to the storefront Liquid layer.
Re-run any time; it is idempotent.
Pass `--reset` to delete and recreate all agenda mappings.

New mappings can take minutes to hours to populate the storefront's synced copy on first creation.
See docs/TROUBLESHOOTING.md.

---

## Step 4: Install the storefront templates and page

```bash
node scripts/install-templates.js <org>
```

This:

- Upserts the `snippets/agenda_body` theme template.
- Upserts the `controllers/accounts/profiles/update` controller (the favourites writeback hook).
- Inserts an agenda branch into the `pages/page` dispatcher, if that template exists (backs it up first).
- Creates a `s_c__Page__c` record for your slug, hidden from nav, whose body delegates to the snippet.

If your theme has no `pages/page` dispatcher template, the script skips that patch and relies on the Page record instead.
The Page record body is:

```liquid
{%- render "agenda_body" -%}
```

A Page record overrides the theme template for that slug, so this delegation is required.
See docs/TROUBLESHOOTING.md.

---

## Step 5: Confirm the flows are active

Open Setup, then Flows, and confirm all twelve `SC_Agenda*` flows are Active.
Flows can deploy inactive depending on org settings.

---

## Step 6: Create your data

Follow docs/DATA_SETUP.md to create the event, locations, speakers, sessions, and junctions.
Or seed a full sample agenda:

```bash
node scripts/seed-demo-data.js <org>
```

Remove the sample later with:

```bash
node scripts/seed-demo-data.js <org> --wipe
```

---

## Step 7: Publish

The agenda Page record is created hidden.
When your sessions are published and you are ready to go live, set the Page record `Visible = true` and `Hide = false`.

The page is reachable while hidden at `<siteBaseUrl>/pages/<slug>` for preview.

---

## Regenerating the sync flows

The twelve flows are shipped as source under `force-app`, so you normally never regenerate them.
If you add or remove an agenda object, edit the object list in `scripts/gen-agenda-sync-flows.js` and run:

```bash
node scripts/gen-agenda-sync-flows.js
```

Then redeploy and update `scripts/create-agenda-mappings.js` to match.

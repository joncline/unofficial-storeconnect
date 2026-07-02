# CLAUDE.md - StoreConnect Event Agenda

Context for an AI agent installing or adapting this tool in a StoreConnect org.
The goal: stand up a public event agenda page on the storefront, a per-attendee favourites feature that persists to Salesforce, and an internal Lightning app for staff to build the schedule.
Read this first; it front-loads the data model, the install order, and the StoreConnect gotchas so you do not have to rediscover them.
Full detail lives in [`docs/`](docs/): start with [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/INSTALL.md`](docs/INSTALL.md).

## What this tool is

Two front ends over one Salesforce data model.

- A public StoreConnect page rendered in Liquid ([`theme-templates/snippets/agenda_body.liquid`](theme-templates/snippets/agenda_body.liquid)): day tabs, a rooms-as-columns time grid, track filters, session and speaker modals.
- An internal Lightning Web Component app (`force-app/main/default/lwc/agendaBuilder`) for staff, backed by a thin Apex service.

Six custom objects: `AgendaEvent__c`, `AgendaLocation__c`, `AgendaSession__c`, `AgendaSpeaker__c`, `AgendaSessionSpeaker__c` (junction), `AgendaFavorite__c`.
Favourites also stage through `Contact.AgendaFavorites__c` (a JSON field).

## Your workflow when asked to install

Follow this; do not rediscover the design by reading every file.

1. Read the docs first: this file, then `docs/ARCHITECTURE.md`, then `docs/INSTALL.md`.
2. Confirm the target org and StoreConnect IDs. Copy `agenda.config.example.json` to `agenda.config.json` and fill in `orgAlias`, `themeId`, `storeId`, `pageSlug`, `siteBaseUrl`. The config file is gitignored; never commit real org IDs.
3. Deploy and run tests before writing storefront data: `sf project deploy start --target-org <org> --test-level RunSpecifiedTests --tests AgendaSessionControllerTest --tests ContactAgendaFavoriteSyncHandlerTest`.
4. Create the StoreConnect data mappings and templates: `node scripts/create-agenda-mappings.js <org>` then `node scripts/install-templates.js <org>`. Or run the whole flow with `./scripts/install.sh <org>`.
5. Assign permission sets and confirm the sync flows are active (see `docs/PERMISSIONS.md` and the installer's final checklist).
6. Optionally seed sample data: `node scripts/seed-demo-data.js <org>` (remove with `--wipe`).

Never write to an org without the user's explicit go-ahead.
The scripts use only Node built-ins, so no `npm install` is needed; on Windows run them from Git Bash.

## Data flow you must know

- Storefront reads do not call Salesforce directly. Record-triggered flows (`SC_Agenda*`) push changes into StoreConnect, and Custom Data Mappings (`s_c__Custom_Data_Mapping__c`, created by the mappings script) expose fields to Liquid `{% query %}`.
- Favourites write back through the `controllers/accounts/profiles/update` controller using `update current_customer`, which writes `Contact.AgendaFavorites__c`; the `ContactAgendaFavoriteSync` trigger then fans it out to `AgendaFavorite__c` rows.

## Gotchas that will waste your time if you forget them

These are covered in full in [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md).

- New Custom Data Mappings can take minutes to hours before the storefront stops returning "undefined variable". Do not pivot early.
- `{% query %}` only syncs rows created after the mapping and flow existed. Pre-existing rows need a touch to re-fire the sync.
- A `s_c__Page__c` record overrides the theme template for its slug, so the installed page delegates back to the snippet with `{%- render "agenda_body" -%}`.
- Session datetimes are stored in UTC. Numeric fields come back from `{% query %}` as strings, so sort keys need zero-padding.
- Never put literal Liquid tags inside JS or CSS comments in a template; Liquid parses them and a malformed tag crashes the whole page.

Source of truth: if a script's behavior differs from these docs, trust the code and update the doc.

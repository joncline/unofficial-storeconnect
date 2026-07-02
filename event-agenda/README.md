# StoreConnect Agenda

A conference and event agenda tool for [StoreConnect](https://storeconnect.com) (Salesforce-native eCommerce).

It gives you a public, filterable schedule page on your storefront, a per-attendee personal agenda that persists back to Salesforce, and an internal Lightning app for staff to build and manage the schedule.
Everything is driven by native Salesforce records, so your event data lives in your org, not in a separate system.

> ⚠️ **Unofficial and provided "AS IS."** Part of the community-built [unofficial-storeconnect](../README.md) collection.
> Not affiliated with, endorsed, or supported by StoreConnect.
> Shared without warranty of any kind; you assume all risk for evaluating, securing, and operating it in your own org.
> See the root [`LICENSE`](../LICENSE).

---

## What you get

- **Public agenda page** on your storefront, rendered in StoreConnect Liquid: day tabs, a rooms-as-columns time grid, track filter chips, session detail modals, and speaker profiles.
- **Personal agenda / favourites**: logged-in attendees save sessions, and the selection persists to Salesforce and follows them across devices.
- **Internal agenda builder**: a Lightning Web Component app for staff to view the schedule as a live time grid inside Salesforce.
- **Salesforce data model**: six custom objects for events, locations, sessions, speakers, the session-speaker junction, and favourites.
- **StoreConnect sync**: record-triggered flows plus Custom Data Mappings that keep the storefront's synced copy current.
- **Permission sets** for attendees, event admins, speaker admins, and the storefront user, with a documented role matrix.

---

## Architecture at a glance

```
Salesforce records (6 custom objects)
   |  record-triggered flows call the StoreConnect sync invocable
   v
StoreConnect synced store data  (governed by Custom Data Mappings)
   |  Liquid {% query %}
   v
Agenda page at /pages/<slug>   (snippets/agenda_body.liquid)

Favourites writeback:
Attendee saves sessions -> accounts/profiles update controller
   -> Contact.AgendaFavorites__c (JSON) -> trigger -> AgendaFavorite__c rows
```

The internal LWC app reads the same objects directly through a small Apex service.
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full picture.

---

## Requirements

- A Salesforce org with **StoreConnect installed**.
- **Salesforce CLI** (`sf`), authenticated to that org.
- **Node.js 18+** (scripts use built-in modules only, no `npm install`).
- On Windows, run scripts from **Git Bash**.

---

## Quick start

```bash
git clone <your-fork-url> storeconnect-agenda
cd storeconnect-agenda

# 1. Configure your org and StoreConnect IDs
cp agenda.config.example.json agenda.config.json
# edit agenda.config.json (see docs/INSTALL.md for how to find each ID)

# 2. Run the installer (deploy + permissions + mappings + templates)
./scripts/install.sh my-org

# 3. Optional: seed a full sample agenda to see it working immediately
node scripts/seed-demo-data.js my-org
```

The installer prints a short checklist of manual follow-ups (activate flows, assign the storefront user, publish the page).
For a step-by-step manual install, see [docs/INSTALL.md](docs/INSTALL.md).

---

## Repository layout

```
force-app/main/default/     Salesforce metadata (objects, Apex, trigger, flows, LWC, tabs, app, permission sets)
theme-templates/            StoreConnect Liquid: the agenda snippet + the favourites writeback controller
scripts/                    install.sh + Node install/seed scripts (no third-party deps)
docs/                       INSTALL, DATA_SETUP, PERMISSIONS, ARCHITECTURE, TROUBLESHOOTING
agenda.config.example.json  copy to agenda.config.json and fill in
```

---

## Documentation

| Doc | Covers |
|---|---|
| [docs/INSTALL.md](docs/INSTALL.md) | Full manual install, every `sf` command |
| [docs/DATA_SETUP.md](docs/DATA_SETUP.md) | Creating events, sessions, speakers, locations |
| [docs/PERMISSIONS.md](docs/PERMISSIONS.md) | Permission sets, groups, and the role matrix |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Data model, read/write paths, Apex and LWC layers |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | StoreConnect gotchas (sync lag, page-record override, and more) |

---

## Notes

StoreConnect Custom Data Mappings are configuration records, not deployable metadata, so they are created at install time by `scripts/create-agenda-mappings.js` rather than shipped as XML.

If you run a call-for-papers process, you can feed accepted talks into the agenda with a small record-triggered flow that creates an `AgendaSession__c` from your submission object.
See the integration example in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## License

MIT, under the repository root [`LICENSE`](../LICENSE).

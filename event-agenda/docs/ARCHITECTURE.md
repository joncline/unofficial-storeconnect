# Architecture

The agenda tool has two independent front ends over one shared Salesforce data model:

1. A public StoreConnect storefront page rendered in Liquid.
2. An internal Lightning Web Component app for staff to browse the schedule inside Salesforce.

Both read the same six custom objects.
The only writeback path is attendee favourites, which flow from the storefront back into Salesforce.

---

## Data model

```
AgendaEvent__c 1---* AgendaLocation__c
AgendaEvent__c 1---* AgendaSession__c *---1 AgendaLocation__c (optional)
AgendaSession__c *---* AgendaSpeaker__c   (via AgendaSessionSpeaker__c junction)
AgendaSession__c 1---* AgendaFavorite__c *---1 Contact
Contact.AgendaFavorites__c   (JSON string, the storefront's writeback staging field)
```

`AgendaFavorite__c` has OWD Private, so each attendee sees only their own favourites.

---

## Read path: Salesforce to storefront

The storefront does not call Salesforce directly.
StoreConnect keeps a synced copy of mapped Salesforce data that Liquid can query.

```
Salesforce records
  -> record-triggered flows (SC_Agenda*_CreateUpdate / _Delete)
       call the StoreConnect managed invocable s_c__SyncRecordChangesInvocable
  -> StoreConnect synced store data (governed by s_c__Custom_Data_Mapping__c records)
  -> Liquid {% query %} in snippets/agenda_body.liquid
  -> rendered agenda page at /pages/<slug>
```

Two things must both be in place for a field to appear on the storefront:

- A **Custom Data Mapping** (`s_c__Custom_Data_Mapping__c`) for the object and field.
  Created by `scripts/create-agenda-mappings.js`.
  Without it, `{% query %}` returns an undefined variable for that field.
- A **sync flow** for the object.
  Created (as source metadata) by `scripts/gen-agenda-sync-flows.js` and shipped under `force-app`.
  The flow pushes each record change into StoreConnect so the synced copy stays current.

Mappings are created as records at runtime rather than shipped as metadata, because they are StoreConnect configuration data, not deployable Salesforce metadata types.

---

## Write path: favourites

Favourites are the one place the storefront writes back to Salesforce.

```
Attendee clicks save on a session (storefront)
  -> the page collects the set of AgendaSession__c IDs as a JSON array
  -> submitted to the accounts/profiles update controller
  -> controllers/accounts/profiles/update.liquid runs:
        after update current_customer, field: "AgendaFavorites__c", value: <json> endafter
  -> Contact.AgendaFavorites__c is written (JSON string)
  -> ContactAgendaFavoriteSync trigger fires (after insert/update)
  -> ContactAgendaFavoriteSyncHandler diffs the JSON against existing AgendaFavorite__c rows
       and inserts/deletes only the difference
```

`update current_customer` only commits inside a controller action, not during a page render.
That is why the writeback lives in a controller template (`controllers/accounts/profiles/update.liquid`) and uses the `after ... endafter` hook, which runs after the native profile-update action.

The trigger handler is recursion-guarded and ignores malformed JSON, so a bad payload can never corrupt the favourites rows.

---

## Apex layers (internal LWC app)

The internal `agendaBuilder` LWC uses a thin, layered Apex stack:

- `AgendaWrapper` defines the DTO classes (EventPayload, SessionDTO, SpeakerDTO, LocationDTO) that form the Apex-to-LWC contract.
- `AgendaSessionService` holds all SOQL and business logic (payload assembly, track extraction, epoch math). Runs `with sharing`.
- `AgendaSessionController` is the `@AuraEnabled(cacheable=true)` entry point the LWC calls. It only delegates to the service.

Keeping SOQL and logic in the service (not the controller) keeps the controller trivial and the logic unit-testable without the LWC.

---

## Component tree (LWC)

```
agendaBuilder
  agendaFilterBar      track filter chips
  agendaTimeGrid       desktop grid, rooms as columns
     agendaSessionCard
  agendaMyAgenda       the user's favourited sessions
     agendaSessionCard
  agendaSpeakerModal   speaker detail
  agendaMobileNav      mobile navigation
```

`agendaBuilder` is the only exposed component (App/Home/Record/Tab targets).
The rest are private children.

---

## Integration example: talk submissions

The reference deployment this package was extracted from also had a talk-submission feature.
An accepted talk (a custom `TalkSubmission__c` record) was converted into an `AgendaSession__c` by a record-triggered flow.
That flow is intentionally not shipped here, because it depends on an object outside this package.
If you run your own call-for-papers process, a small flow that creates an `AgendaSession__c` from your submission object is all it takes to feed the agenda the same way.

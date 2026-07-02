# Permission Sets

**App Prefix:** `Agb` (Agenda Builder)

The tool ships eight permission sets and two permission-set groups.
Object-level and field-level access are split into small, composable sets so you can grant exactly what each role needs.

---

## Permission sets

### Agb_Attendee_Read
View-only access to all agenda objects.
This is the minimum required to display the agenda grid, sessions, speakers, and locations.

| Object | Read | Create | Edit | Delete |
|---|:---:|:---:|:---:|:---:|
| AgendaEvent__c | yes | - | - | - |
| AgendaSpeaker__c | yes | - | - | - |
| AgendaLocation__c | yes | - | - | - |
| AgendaSession__c | yes | - | - | - |
| AgendaSessionSpeaker__c | yes | - | - | - |
| AgendaFavorite__c | yes | - | - | - |

Also grants read on the standard Contact object (favourites and speakers link to Contact).

### Agb_Attendee_Write
Lets attendees create and delete their own `AgendaFavorite__c` records.
OWD on `AgendaFavorite__c` is Private, so users automatically see only their own favourites.
Edit is intentionally excluded: a favourite is added or removed, never modified in place.

| Object | Read | Create | Edit | Delete |
|---|:---:|:---:|:---:|:---:|
| AgendaFavorite__c | yes | yes | - | yes (own) |

### Agb_EventAdmin_Full
Full CRUD on all agenda objects, plus View All.
Assign to event coordinators who build and manage agendas.
Does not grant Modify All Data.

| Object | Read | Create | Edit | Delete | View All |
|---|:---:|:---:|:---:|:---:|:---:|
| AgendaEvent__c | yes | yes | yes | yes | yes |
| AgendaSpeaker__c | yes | yes | yes | yes | yes |
| AgendaLocation__c | yes | yes | yes | yes | yes |
| AgendaSession__c | yes | yes | yes | yes | yes |
| AgendaSessionSpeaker__c | yes | yes | yes | yes | yes |
| AgendaFavorite__c | yes | yes | yes | yes | yes |

### Agb_SpeakerAdmin_Write
Manage speaker profiles and session-speaker assignments.
Suitable for a speaker liaison or marketing role.
Delete on `AgendaSpeaker__c` is excluded to prevent accidental removal of shared profiles.

| Object | Read | Create | Edit | Delete |
|---|:---:|:---:|:---:|:---:|
| AgendaSpeaker__c | yes | yes | yes | - |
| AgendaSessionSpeaker__c | yes | yes | yes | yes |

### Agb_Apex_Execute
Grants execute access to `AgendaSessionController`.
Required for the `agendaBuilder` LWC to make its server-side calls (data loading, favourites).

### Agb_LWC_Access
Placeholder set for granting access to the Agenda Builder Lightning app page.
Tab visibility is granted separately by `Agb_AgendaTabs_Read`.

### Agb_AgendaTabs_Read
Makes the four agenda object tabs (Events, Locations, Sessions, Speakers) visible in navigation.
Tab visibility only; object and field access come from the CRUD sets above.

### Agb_StorefrontFavorites_Write
Edit FLS on `Contact.AgendaFavorites__c` so the StoreConnect storefront user can persist attendee agenda selections via `update current_customer`.
License-agnostic, so it works for the Guest User License.
Assign this to the storefront user that serves the agenda page.

---

## Permission-set groups

### Agb_AttendeeGroup
The standard bundle for a conference attendee.
Combines `Agb_Attendee_Read`, `Agb_Attendee_Write`, `Agb_Apex_Execute`, and `Agb_LWC_Access`.

### Agb_AdminGroup
The full bundle for an event administrator.
Combines `Agb_EventAdmin_Full`, `Agb_SpeakerAdmin_Write`, `Agb_Apex_Execute`, and `Agb_LWC_Access`.

---

## Role assignment matrix

| Role | Assign |
|---|---|
| Conference attendee (internal users) | `Agb_AttendeeGroup` |
| Speaker liaison / marketing | `Agb_AttendeeGroup` + `Agb_SpeakerAdmin_Write` |
| Event coordinator / admin | `Agb_AdminGroup` |
| Salesforce admin | System Administrator profile (no extra sets) |
| StoreConnect storefront user (serves the public page) | `Agb_Attendee_Read` + `Agb_Attendee_Write` + `Agb_StorefrontFavorites_Write` |

The storefront user is the guest or authenticated community user that renders `/pages/agenda`.
Grant it read on the agenda data, write on favourites, and the Contact FLS set so `update current_customer` can persist selections.

---

## Deployment order

Objects, then Apex, then LWC, then tabs, then permission sets, then permission-set groups.
The `sf project deploy start` command resolves this order automatically when you deploy the whole `force-app` tree at once.

---

## Validation checklist

- [ ] Assign `Agb_AttendeeGroup` to a standard test user.
- [ ] Confirm the test user can open the Agenda Builder app and see sessions in the grid.
- [ ] Confirm the test user can favourite and unfavourite a session.
- [ ] Confirm the test user cannot create or edit `AgendaEvent__c` or `AgendaSession__c`.
- [ ] Confirm the test user cannot see another user's `AgendaFavorite__c` records.
- [ ] Assign `Agb_AdminGroup` to an admin test user and confirm full CRUD plus publish.
- [ ] Run `sf apex run test --class-names AgendaSessionControllerTest ContactAgendaFavoriteSyncHandlerTest`.

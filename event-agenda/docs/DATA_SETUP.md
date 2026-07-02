# Data Setup Guide

This guide explains how to create the Salesforce records that power the agenda page on your StoreConnect site.
Create records in the order listed below, because later objects depend on earlier ones.

To create a full sample agenda in one step instead, run `node scripts/seed-demo-data.js <org>` and skip to the end.

---

## Object overview

```
AgendaEvent__c          the conference (one per event)
  AgendaLocation__c     rooms / stages / virtual streams
  AgendaSession__c      individual sessions (each belongs to an event + optional location)
     AgendaSessionSpeaker__c   junction: links sessions to speakers
AgendaSpeaker__c        speaker profiles (independent of events)
AgendaFavorite__c       created automatically when attendees save sessions (do not create manually)
```

---

## Step 1: AgendaEvent__c

Create one record per conference.
The agenda page queries for the active event using the Is Active checkbox.

| Field | Required | Notes |
|---|---|---|
| Event Name | yes | Shown as the hero title on the page |
| Is Active | yes | Only one event should be active at a time |
| Start Date | yes | First day of the conference (date only) |
| End Date | yes | Last day of the conference |
| Location | yes | Venue name, e.g. `Main Convention Centre` |
| Time Zone | | Picklist, select the event's local timezone |
| Banner Image URL | | Full URL to a wide hero image (landscape, min 1400px wide). Leave blank for a plain gradient header |
| Description | | Optional event summary |

Deactivate the previous event before activating a new one.

---

## Step 2: AgendaSpeaker__c

Create one record per speaker.
Speakers are not tied to an event and can be reused across events.

| Field | Required | Notes |
|---|---|---|
| Speaker Name | yes | Full name, shown on cards and in the speaker modal |
| Title | | Job title, e.g. `Chief Technology Officer` |
| Company | | Organisation name |
| Bio | | Short paragraph shown in the speaker modal |
| Photo URL | | Full URL to a headshot. Square or portrait, min 150x150px. Leave blank for an initials fallback |
| LinkedIn URL | | Full URL including `https://` |
| Twitter Handle | | Handle only, without the `@` |
| Email | | Internal reference, not shown on the public page |

---

## Step 3: AgendaLocation__c

Create one record per room, stage, or virtual stream.
Locations are displayed as columns in the desktop schedule grid.

| Field | Required | Notes |
|---|---|---|
| Location Name | yes | Column header, e.g. `Main Stage`, `Workshop Room 1` |
| Agenda Event | yes | Lookup to the AgendaEvent__c from Step 1 |
| Sort Order | yes | Number controlling left-to-right column order. Start at 1 |
| Capacity | | Maximum attendees, shown in the column header |
| Floor or Building | | Optional context, e.g. `Level 3` |
| Is Virtual | | Check for online/streaming locations |
| Stream URL | | URL for the live stream, if Is Virtual is checked |

Keynotes and networking sessions that span all rooms do not need a location.
Leave Agenda Location blank on the session and it will automatically span the full grid width.

---

## Step 4: AgendaSession__c

Create one record per session.
Sessions must belong to an event and optionally to a location.

| Field | Required | Notes |
|---|---|---|
| Session Name (Title) | yes | Full title shown on the session card |
| Agenda Event | yes | Lookup to the AgendaEvent__c record |
| Is Published | yes | Must be checked for the session to appear on the page |
| Start Date/Time | yes | Full datetime in UTC (Salesforce stores all datetimes in UTC) |
| End Date/Time | yes | Full datetime in UTC |
| Session Type | yes | Picklist controlling the badge label. Common values: `Global`, `Keynote`, `Breakout`, `Workshop`, `Panel`, `Networking` |
| Agenda Location | | Leave blank for sessions that span all rooms (keynotes, networking, lunch) |
| Track Name | | Short track label, e.g. `Developer`. Drives the filter chips at the top of the page |
| Track Color | | Hex colour, e.g. `#3B82F6`. Must be set if Track Name is set. Sessions in the same track should share a colour |
| Description | | Full description shown in the modal when a card is clicked |
| Capacity | | Room capacity, shown in the session detail modal |
| Slides URL | | Adds a Slides button in the modal after the event |
| Video URL | | Adds a Watch button in the modal after the event |

### Session types and rendering

| Session Type | Behaviour |
|---|---|
| `Global`, `Keynote` | Spans full grid width if no location is set |
| `Networking` | Spans full grid width if no location is set; always visible regardless of the active track filter |
| `Breakout`, `Workshop`, `Panel` | Renders in its location column |

### Day grouping

Sessions are grouped into day tabs automatically, based on the date portion of Start Date/Time.
All sessions on the same UTC date appear under the same tab.

### Session times are UTC

Salesforce stores datetimes in UTC.
If your event is in UTC+12, a 9:00 AM session should be entered as the previous day at 21:00 UTC.
The `TimeZone__c` field on the event is available if you want to add client-side offset conversion.

---

## Step 5: AgendaSessionSpeaker__c

Create one record per speaker-session pairing.
A session can have multiple speakers, and a speaker can appear in multiple sessions.

| Field | Required | Notes |
|---|---|---|
| Agenda Session | yes | Lookup to the AgendaSession__c record |
| Agenda Speaker | yes | Lookup to the AgendaSpeaker__c record |
| Role | | Picklist shown next to the speaker's name, e.g. `Primary Speaker`, `Co-Presenter`, `Moderator`, `Panelist` |
| Sort Order | | Order speakers appear on the card and in the modal. Start at 1 for the primary speaker |

---

## AgendaFavorite__c: do not create manually

This object is written by the website when attendees click the save button on a session.
Each record links an `AgendaSession__c` to a `Contact` (the logged-in attendee).
Do not create or delete these records manually unless you are clearing test data.

---

## Recommended creation order

1. Create the `AgendaEvent__c` record.
2. Create all `AgendaSpeaker__c` records.
3. Create all `AgendaLocation__c` records (referencing the event).
4. Create all `AgendaSession__c` records (referencing the event and locations).
5. Create `AgendaSessionSpeaker__c` junction records (referencing sessions and speakers).
6. Set Is Active = true on the event when ready to publish.

---

## Troubleshooting

**Sessions not appearing on the page**
- Confirm Is Published is checked on the session and Is Active is checked on the event.
- Allow time for the StoreConnect sync to complete, then hard-refresh. See docs/TROUBLESHOOTING.md for expected sync lag.

**Sessions appear in the wrong time slot**
- Check that Start/End Date/Time values are entered in UTC, not local time.

**Track filter chips not showing**
- Both Track Name and Track Color must be set. Missing either causes the session to render without a track.

**Speakers not showing on a session card**
- Confirm an `AgendaSessionSpeaker__c` junction record links the session to the speaker.
- Cards show a maximum of two speaker avatars; all speakers are listed in the session detail modal.

**Speaker photo not loading**
- The URL must be publicly accessible with no login required.

{%- comment -%}
  Relay pages: how a POS register reaches server-side data it cannot hold.

  The device (pattern proven on StoreConnect POS ~v21.7–22.x):
    - A custom object does NOT get an object store on the register even when a
      Custom Data Mapping exists — the device syncs it (syncCursors advances)
      but dbSchema has no entry, so records arrive and are discarded. Custom
      fields on STANDARD objects (Contact, Product2) do reach the device.
    - The register cannot query Booking/Attendee-style objects locally at all.

  The workaround, which needs no API and no credentials on the device:
  a storefront PAGE under the same store/session acts as the relay.
    - The POS view calls it with a fetch: GET /find-booking?q=<value>&date=<yyyy-mm-dd>
    - The page reads current_request.params, does the Liquid {% query %} on the
      server side, and returns a small HTML document the view parses.
    - The page carries <meta name="robots" content="noindex,nofollow">, is
      unlisted, and is never linked from site navigation.

  Contract rules that make this safe:
    - Never a free-text search: the relay matches an exact email, a full UUID
      pass code, or a digit-normalised phone (at least 7 digits), and returns
      at most 10 results.
    - Return minimal PII: first name + last initial, ticket/time/status,
      checked-in state. NEVER email, phone, address, or order number.
    - The view polls the relay (a couple of seconds apart) until the write the
      Flow made shows up in the answer; stop on found, cap the attempts.

  Writes go the other way: the device cannot write the real objects either,
  so it saves a Contact custom field via scAction('record:save') and a
  record-triggered Salesforce Flow converts the request into real rows (and
  ticks attendance), which the next relay poll surfaces.
{%- endcomment -%}

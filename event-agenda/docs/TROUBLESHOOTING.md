# Troubleshooting

These are the non-obvious StoreConnect behaviours that cost the most time when building this tool.
Read this before concluding something is broken.

---

## Custom Data Mapping sync is slow on first creation

After `create-agenda-mappings.js` creates a new mapping, the storefront can take minutes, sometimes hours, before it stops returning an undefined variable for that field.
The synced copy is populated in the background.

Do not pivot your approach in the first few minutes.
If a `{% query %}` field renders blank right after install, wait, then hard-refresh, before assuming the mapping is wrong.

---

## {% query %} only syncs rows created after the mapping existed

StoreConnect populates its synced copy from record changes going forward.
Rows that already existed before you created the mapping (or before you created the sync flow) are not backfilled by simply mapping the object.

If pre-existing agenda rows never appear on the storefront, touch them so a record-triggered sync flow fires, or recreate them.
A no-op edit that changes a field is usually enough.

---

## Delete cache lag produces ghost cards

The synced copy also lags on deletes.
A deleted row can keep rendering as a blank or ghost card for a while.

`agenda_body.liquid` already guards against this by skipping entries with an empty title or name.
If you add your own `{% query %}` output, apply the same guard.

---

## A standard Name field can render blank silently

For custom objects, mapping the standard `Name` field needs its own Custom Data Mapping entry.
Without it, `Name` renders blank with no error.
`create-agenda-mappings.js` maps `Name` for `AgendaSpeaker__c` and `AgendaLocation__c` for exactly this reason.

---

## Numeric fields come back as strings

`{% query %}` returns Number fields as strings.
A Liquid `sort` on them is therefore lexical: 1, 10, 2, 20, 3.

Where numeric ordering matters (for example `SortOrder__c` on locations), zero-pad the sort key before sorting, or sort in Salesforce and rely on the query order.

---

## Never put literal Liquid tags inside JS or CSS comments

Liquid parses the whole template before the browser ever sees it.
A `{% ... %}` or `{{ ... }}` inside a `//` or `/* */` comment in an inline `<script>` or `<style>` is still parsed as Liquid.
A malformed tag there crashes the entire page, not just the comment.

Write such comments without Liquid delimiters, or escape them.

---

## A Page record overrides the theme template

When a `s_c__Page__c` record exists for a slug, its `s_c__Body_Markdown__c` is rendered and the theme template `pages/<slug>.liquid` is bypassed entirely.
Pushing the theme template then has no visible effect, which is a confusing sandbox-versus-production trap: a sandbox with no Page record runs the theme template, while production with a Page record ignores it.

That is why `install-templates.js` creates the Page record with a body that delegates back to the snippet:

```liquid
{%- render "agenda_body" -%}
```

If you edit `agenda_body.liquid` and see no change on the live page, confirm the Page record body still delegates to the snippet.

---

## Flows can deploy inactive

Depending on org settings, record-triggered flows can land inactive after a deploy even though the source declares them active.
If storefront data never updates when you change a record, open Setup, then Flows, and confirm all twelve `SC_Agenda*` flows are active.

---

## Editing production theme templates outside this repo

If someone edits a theme template directly in the StoreConnect admin, that change is not in this repo.
Re-running `install-templates.js` will overwrite it with the repo copy.
`install-templates.js` backs up the `pages/page` dispatcher before patching it, but it does not back up the snippet or controller.
Keep the repo as the source of truth, or export production edits back into the repo before re-running the installer.

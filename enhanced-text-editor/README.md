# SC Labs Enhanced Text Editor

Part of [StoreConnect Labs](https://github.com/GetStoreConnect) — a collection of solutions, components, and snippets that extend and accelerate great outcomes on the StoreConnect platform.

A Lightning Web Component for displaying and editing rich text and markdown fields in Salesforce. Drops into any Lightning record page via App Builder and replaces the standard field editor with a feature-rich alternative that handles both HTML rich text and markdown content.

---

## Contents

- [Features](#features)
- [File Structure](#file-structure)
- [App Builder Properties](#app-builder-properties)
- [Field Type Compatibility](#field-type-compatibility)
- [Deploying](#deploying)
- [Using in Salesforce](#using-in-salesforce)
  - [Adding to a Record Page](#adding-to-a-record-page)
  - [Adding Multiple Fields](#adding-multiple-fields)
  - [Markdown Fields](#markdown-fields)
  - [Rich Text Fields](#rich-text-fields)
- [Project Evolution](#project-evolution)
- [Credits](#credits)

---

## Features

- **Three view modes** — Rich Text (rendered HTML), Plain Text (raw source), and Markdown (rendered with live preview while editing)
- **Mixed content** — Markdown mode correctly handles fields that contain a mix of markdown syntax and raw HTML (e.g. `<table>` blocks alongside `**bold**` text)
- **Fullscreen editing** — Expand any field into a full-viewport modal for focused editing
- **Auto-backup** — Unsaved changes are automatically saved to `localStorage` and recovered on next visit, with a side-by-side comparison modal to review and accept or discard
- **Resizable editor** — Drag the bottom-right corner to resize the edit area; preference is persisted per field
- **FLS-aware** — Respects field-level security; shows a lock icon and hides the edit button when the user lacks update permission
- **Restricted rich text toolbar** — Only exposes formatting that Salesforce stores reliably (bold, italic, underline, strikethrough, lists, indent, align, link, clear)
- **Media Library shortcut** — A photo icon in rich text edit mode opens the StoreConnect Media Library in a new tab
- **Markdown help link** — A help icon in markdown edit mode links to the StoreConnect markdown syntax reference
- **Configurable per instance** — All behaviour is controlled via App Builder properties; no code changes needed per field

---

## File Structure

```
force-app/main/default/lwc/scFieldEditor/
├── scFieldEditor.html          # Template — read mode, edit mode, fullscreen modal, backup comparison modal
├── scFieldEditor.js            # Component logic — wires, event handlers, markdown parser, localStorage
├── scFieldEditor.css           # Styles — SLDS-consistent, CSS custom properties for height/sizing
└── scFieldEditor.js-meta.xml   # Metadata — App Builder targets and property definitions
```

### Internal docs (root)
```
richTextReloaded-improvements.md    # Original improvement recommendations that guided development
richTextReloaded-implementation-plan.md  # Iteration-by-iteration implementation plan
richTextReloaded-test-plan.md       # Manual test cases organised by feature area
```

---

## App Builder Properties

| Property | Type | Default | Description |
|---|---|---|---|
| `fieldAPIName` | String | `Description` | API name of the field to display (e.g. `Body__c`, `s_c__Description_Markdown__c`) |
| `recordId` | String | — | Leave blank on record pages (auto-populated). Set manually on App/Home pages. |
| `maxLines` | Integer | `25` | Max lines to show in read mode before scrolling (5–100) |
| `defaultViewMode` | String | `Rich Text` | Opening view mode when no saved user preference exists. Use `Markdown` or `Mixed` for markdown fields. |
| `hideDivider` | Boolean | `false` | Hide the horizontal rule separator below the component |
| `supportedModes` | String | `Rich Text,Plain Text,Markdown` | Comma-separated list of modes available to users. Restrict to `Markdown,Plain Text` on markdown-only fields to prevent the rich text editor from corrupting content. |
| `mediaLibraryUrl` | String | `/lightning/o/s_c__Media__c/home` | URL to the org's media library. Override if your org uses a different path. |

---

## Field Type Compatibility

This component is designed as an enhanced replacement for the standard Salesforce textarea — adding view modes, fullscreen, markdown rendering, and auto-backup to fields that would otherwise get a plain text box. It is not intended to sit alongside the native Salesforce Rich Text editor on the same page; using both on the same field creates a confusing duplicate editing experience.

Typical use cases in StoreConnect:
- `s_c__Body_Markdown__c`, `s_c__Description_Markdown__c` and similar markdown fields — use Markdown or Mixed view mode
- Plain long text area fields used for structured content — use Plain Text or Markdown view mode
- Standard `Description` fields on objects like Product2 — use Rich Text view mode

---

## Deploying

### Option 1 — Salesforce CLI

Requires the [Salesforce CLI](https://developer.salesforce.com/tools/salesforcecli).

```bash
# Authenticate to your org (if not already)
sf org login web --alias my-org

# Deploy the component
sf project deploy start \
  --source-dir force-app/main/default/lwc/scFieldEditor \
  --target-org my-org
```

### Option 2 — VS Code Salesforce Extensions

If you have the [Salesforce Extension Pack](https://marketplace.visualstudio.com/items?itemName=salesforce.salesforcedx-vscode) installed in VS Code:

1. Open this project folder in VS Code
2. Connect to your org via the Command Palette: **SFDX: Authorize an Org**
3. Right-click the `scFieldEditor` folder in the Explorer panel
4. Select **SFDX: Deploy Source to Org**

### Option 3 — Workbench

1. Zip the contents of `force-app/main/default/lwc/scFieldEditor/` (the four files, not the folder itself) along with the required `package.xml` manifest
2. Go to [workbench.developerforce.com](https://workbench.developerforce.com) and log in
3. Navigate to **Migration → Deploy**
4. Upload the zip and deploy

After deploying via any method, follow the steps below to add the component to a record page.

---

## Using in Salesforce

### Adding to a Record Page

1. In Salesforce, go to **Setup → Lightning App Builder**
2. Open the record page for the object whose field you want to display (e.g. Product, Article)
3. In the component panel on the left, find **StoreConnect Field Editor** under Custom components
4. Drag it onto the page layout in the position where you want the field to appear
5. With the component selected, configure the properties in the right-hand panel (see App Builder Properties above):
   - Set **Field API Name** to the API name of the field (e.g. `Description`, `s_c__Body_Markdown__c`)
   - Set **Default View Mode** to `Markdown` or `Mixed` if the field stores markdown content
   - Optionally restrict **Supported Modes** to `Markdown,Plain Text` on markdown-only fields to prevent the rich text editor from corrupting content
6. Click **Save**, then **Activate** the page

> **Record ID** does not need to be set on record pages — it is populated automatically. Only set it manually when placing the component on an App or Home page.

### Adding Multiple Fields

You can add multiple instances of the component to the same page — one per field. Each instance is configured independently and stores its own user preferences (view mode, editor height) in `localStorage` keyed by record ID and field API name.

Use **Hide Divider** on all but the last instance if you want to control spacing between stacked fields yourself.

### Markdown Fields

For fields that store markdown content (common in StoreConnect for description and body fields):

- Set **Default View Mode** to `Markdown` so users land in the rendered view by default
- Set **Supported Modes** to `Markdown,Plain Text` to hide the Rich Text editor, which would corrupt markdown syntax if used to edit the field
- The component renders markdown in read mode and shows a live split-pane preview while editing
- A help icon in the edit header links to the [StoreConnect markdown syntax reference](https://support.storeconnect.com/article/how-to-use-markdown)

### Rich Text Fields

For standard Salesforce rich text fields:

- Leave **Default View Mode** as `Rich Text` (the default)
- The toolbar is restricted to formatting Salesforce stores reliably: bold, italic, underline, strikethrough, lists, indent, align, link, and clear formatting
- A photo icon in the edit header opens the StoreConnect Media Library in a new tab for inserting image URLs

---

## Project Evolution

This component began as `richTextReloaded`, created by **Harrison** ([@harrymato](https://github.com/harrymato)) as an enhanced replacement for the standard Salesforce textarea field — providing a richer editing experience with view modes, fullscreen, auto-backup with recovery comparison, a resize handle, and FLS permission checking.

The project was subsequently refined and extended through a series of iterations:

| Commit | Change |
|---|---|
| Initial | `richTextReloaded` — core component by @harrymato |
| `b229aed` | Refactor: remove redundant `@track` decorators (LWC v3+ primitives are reactive by default) |
| `a0886f3` | Refactor: replace deprecated `if:true`/`if:false` with `lwc:if`/`lwc:else` (API v62) |
| `c2720ab` | Fix: cancel clears backup; add view mode label indicator in header |
| `938beda` | Fix: fullscreen close button visibility and mode label consistency |
| `034fb6f` | Fix: prevent double-save by disabling Save/Cancel while `updateRecord` is in flight |
| `47ea1cc` | Feature: `defaultViewMode` App Builder property |
| `3c5d023` | Feature: `hideDivider` App Builder property |
| `662f2e1` | Feature: `supportedModes` App Builder property to constrain the view toggle cycle |
| `e038613` | Fix: fullscreen body scroll managed via CSS class instead of inline style |
| `2b55d14` | Fix: backup comparison modal now renders using the active view mode |
| `559f5ae` | Feature: mixed markdown + HTML rendering in markdown/mixed view mode |
| `bc80a4a` | Rename: `masterLabel` updated to "StoreConnect Field Editor" |
| `e309676` | Fix: restrict rich text toolbar (remove font, image, colour, background) |
| `f4a0a2d` | Rename: component bundle renamed `richTextReloaded` → `scFieldEditor` |
| `d1d9708` | Feature: Media Library button in rich text edit mode |
| `045f7ad` | Remove markdown toolbar (LWC shadow DOM prevents reliable selection access); replace with markdown help link |

---

## Credits

Original component created by **Harrison** ([@harrymato](https://github.com/harrymato)).

Subsequent iterations by the StoreConnect team.

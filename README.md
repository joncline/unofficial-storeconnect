# unofficial-storeconnect

Community-built tools, templates, and patterns for [StoreConnect](https://storeconnect.com)
stores — practical building blocks for other builders to learn from and adapt to their
own orgs.

> ⚠️ **Unofficial and provided "AS IS."** This is an independent, community-built project —
> **not** affiliated with, endorsed, or supported by StoreConnect. Everything here is
> shared **without warranty of any kind**; you assume all risk for evaluating, securing,
> and operating it in your own org. See the [Disclaimer](#disclaimer) and
> [`LICENSE`](LICENSE).

## Contents

Each folder is a **self-contained project** with its own README, setup instructions, and
(where useful) a `CLAUDE.md` agent brief — written to be adaptable to any StoreConnect
org, including by an AI assistant working directly in your store.

| Folder | What it is |
|---|---|
| [`simple-lms/`](simple-lms/) | A self-paced learning management system built from StoreConnect primitives (Articles, a progress object, theme templates, Flows). |
| [`site-migration/`](site-migration/) | Replicate a StoreConnect store from one org into another — or copy one within an org — catalog, content, theme, and POS, via the `sf` CLI. |
| [`ai-content-agent/`](ai-content-agent/) | A safe, scoped **API-only user** pattern for letting an AI agent edit StoreConnect content without access to pricing, orders, or customers. |
| [`event-agenda/`](event-agenda/) | A conference/event agenda: a public filterable schedule page, per-attendee favourites that persist to Salesforce, and an internal Lightning builder app - all from custom objects, Flows, and theme templates. |
| [`website-import/`](website-import/) | Stand up a new StoreConnect store from an existing external website: extract its catalog, media, taxonomy, homepage content, and styling into Salesforce, driven entirely by the `sf` CLI. |
| [`enhanced-text-editor/`](enhanced-text-editor/) | A rich-text and markdown field editor LWC for Salesforce record pages, vendored from StoreConnect Labs (GetStoreConnect), so editors can work on StoreConnect markdown fields from the Salesforce side. |
| [`scheduled-pricing/`](scheduled-pricing/) | Timed price changes for chosen visit dates — the price-increase direction native discounts and promotions can't do — with a server-side pricing boundary. |
| [`pos-scan-views/`](pos-scan-views/) | POS custom views, tiles, and relay pages: loyalty lookup by barcode/QR scan, booking check-in with Flow write-back, bill-pay and configurator examples. |
| [`cart-gift-upsell/`](cart-gift-upsell/) | A cart/checkout "While you are here" panel: gift round-up offers, preset and own-amount donations, a membership prompt, and a class upsell, as non-nesting add-to-cart forms. |
| [`donations-membership/`](donations-membership/) | A donation-first theme snapshot plus native recipes: variable-price donations, membership tiering with member pricing and gated content, recurring gifts, and peer-to-peer campaign pages. |
| [`live-auction/`](live-auction/) | A live bidding flow with zero new schema: bids as variable-priced cart items, polling-based current-bid status, and authenticated outbid alerts. |

**What is in the wider kit:** every project above is mapped in detail in [`INVENTORY.md`](INVENTORY.md): primitives, org prerequisites, effort, and reference notes drawn from the maintainer's demo workspace and the StoreConnect Agent Skills. [`INVENTORY.json`](INVENTORY.json) mirrors it for tooling.

> **Where these came from:** several projects here were proven end-to-end on real demonstration stores before being published. Everything has been de-identified for this collection — no customer or demo-organization names, logos, or Salesforce record IDs — and each project's README states what was proven and what is still design documentation rather than working code.

## StoreConnect documentation

These projects build on standard StoreConnect features. The best living reference is the **StoreConnect Agent Skills** — the open skills pack maintained alongside the platform's own documentation, which teaches an AI assistant how StoreConnect actually works (Liquid, themes, forms, controllers, sync and deploy, Salesforce data, POS):

```bash
npx skills add GetStoreConnect/ai
```

Source and full per-tool install paths: [GetStoreConnect/ai](https://github.com/GetStoreConnect/ai). Install the skills and point your assistant at your own store — installing connects nothing (as the skills' own README puts it, it is closer to handing someone the manual than handing them the keys).

Current, authoritative guidance is always the official docs at [support.storeconnect.com](https://support.storeconnect.com). Useful starting points:

- [Liquid Objects hub](https://support.storeconnect.com/article/Liquid-Objects),
  [Article object reference](https://support.storeconnect.com/articles/developer-reference/article-liquid-object-reference),
  [Request object reference](https://support.storeconnect.com/articles/developer-reference/request-liquid-object-reference)
- [Content block templates](https://support.storeconnect.com/article/content-block-templates),
  [Theme Assets](https://support.storeconnect.com/article/Theme-Assets)
- [Find and resolve sync errors](https://support.storeconnect.com/articles/videos-tutorials/how-to-find-and-resolve-sync-errors)

## Found this useful?

⭐ **If this helped, please star the repo** — it helps other StoreConnect builders find it.

## See StoreConnect in action

- **Events & meetups:** [storeconnect.com/articles/events](https://storeconnect.com/articles/events)
  — demos, webinars, and community events where you can see StoreConnect live.
- **Connect with StoreConnect:**
  [LinkedIn](https://www.linkedin.com/company/storeconnect) ·
  [X / Twitter](https://x.com/storeconnecthq) ·
  [YouTube](https://www.youtube.com/channel/UCngKdP2x8l1wcbAKW3tvU8g)

> Reminder: this is an **unofficial** community project (see Disclaimer). StoreConnect's
> own channels above are the best source for product news and official support.

## License

Released under the **MIT License** — see [`LICENSE`](LICENSE). Copyright (c) 2026 Jon Cline.
You are free to use, copy, modify, and distribute it, including commercially, provided
the copyright notice and license are retained.

## Disclaimer

**Unofficial and independent.** This is a community-built, open-source project. It is
**not** an official StoreConnect product and is **not** affiliated with, endorsed,
sponsored, certified, or supported by StoreConnect or any of its parent, related, or
affiliated companies. "StoreConnect," "Salesforce," and any other marks are the property
of their respective owners and are used here for identification and interoperability
purposes only.

**No warranty; no liability; all risk assumed by you.** This software is distributed
under the MIT License (see [`LICENSE`](LICENSE)), whose terms govern its use. As stated
there, the Software is provided **"AS IS", WITHOUT WARRANTY OF ANY KIND**, express or
implied, including but not limited to the warranties of merchantability, fitness for a
particular purpose, and noninfringement; and **in no event shall the authors or copyright
holders be liable** for any claim, damages, or other liability arising from, out of, or in
connection with the Software or its use. You assume the entire risk for evaluating,
securing, and operating it in your own environment.

# Browser verification helpers (Chrome DevTools Protocol)

Small helpers for visually verifying an import — capture the source site and the
imported StoreConnect storefront and compare them side by side. They drive a Chrome
instance over CDP, so start one first:

```
google-chrome --headless=new --no-sandbox --remote-debugging-port=9222 \
  --remote-allow-origins=* --user-data-dir=/tmp/cdp
```

(Drop `--headless=new` and add `DISPLAY=:1` for a visible window you can interact with —
useful when the source site has a popup/lightbox you need to dismiss by hand.)

| Script | Purpose |
|---|---|
| `cdp_shot.py <url> <out.png> [extra_wait_ms]` | Open a fresh tab, navigate, attempt to dismiss common popups/lightboxes, then full-page screenshot. Best for sites with newsletter/cookie overlays. |
| `cdp_capture.py <tab_id> <out.png>` / `--nav <tab_id> <url> <out.png>` | Screenshot an **already-open** tab without reloading (so popups a human dismissed stay dismissed), or navigate-then-shoot. Get a tab id from `curl -s localhost:9222/json`. |
| `cdp_eval.py <tab_id> <url\|-> <expr_file>` | Navigate a tab (or `-` for the current page) and run a JS expression from a file, printing the JSON result. Use to probe the rendered DOM (computed styles, element presence, extracting media URLs). |

All default to CDP on `localhost:9222`. Requires `websocket-client` (`pip install --user websocket-client`).

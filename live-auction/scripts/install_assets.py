#!/usr/bin/env python3
"""Install the live-auction theme templates and pages into one store.

Dry-run by default. Post: --post with env AUCTION_CONFIRMED=1.
Creates:
  - theme templates: controllers/carts/add, components/auction-status,
    snippets/account/auction (matched by theme + key, refreshed in place)
  - pages /auction and /auction-bid-status (matched by store + path,
    body refreshed in place)

This does NOT configure auction products (variable pricing, end datetimes)
or the auction category id — see docs/design.md §Setup checklist.
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
THEME_DIR = HERE.parent / "theme"

TEMPLATES = [
    ("controllers/carts/add", "controllers-carts-add.liquid"),
    ("components/auction-status", "components-auction-status.liquid"),
    ("snippets/account/auction", "snippets-account-auction.liquid"),
]
PAGES = [
    ("/auction", "Auction", "pages-auction.liquid"),
    ("/auction-bid-status", "Auction Bid Status", "pages-auction-bid-status.liquid"),
]

APIV = "/services/data/v64.0"
DRY = "--post" not in sys.argv
if not DRY and os.environ.get("AUCTION_CONFIRMED") != "1":
    sys.exit("REFUSED: --post requires AUCTION_CONFIRMED=1")


def die(msg):
    print(f"\nABORT: {msg}")
    sys.exit(1)


def tmpjson(payload, tag):
    p = Path(os.environ.get("TMPDIR", "/tmp")) / f"auc_{tag}.json"
    p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return str(p)


def sf_api(method, path, body=None, tag="body"):
    args = ["sf", "api", "request", "rest", "-o", ORG]
    if method == "GET":
        args.append(path)
    else:
        if body is None:
            die(f"{method} without body for {path}")
        args += ["-X", method, "-b", "@" + tmpjson(body, tag), path]
    out = subprocess.run(args, capture_output=True, text=True, timeout=180)
    data = None
    try:
        data = json.loads(out.stdout)
    except json.JSONDecodeError:
        pass
    if out.returncode != 0:
        if isinstance(data, list) and data and isinstance(data[0], dict) and "message" in data[0]:
            return None, data[0]["message"]
        if isinstance(data, dict) and "message" in data:
            return None, data["message"]
        die(f"sf cli failed on {method} {path}\n{out.stdout}\n{out.stderr}")
    if isinstance(data, list) and data and isinstance(data[0], dict) and "message" in data[0] and "errorCode" in data[0]:
        return None, f"{data[0]['errorCode']}: {data[0]['message']}"
    return data, None


def soql(query):
    q = urllib.parse.quote(query, safe="")
    data, err = sf_api("GET", f"{APIV}/query?q={q}", tag="query")
    if err:
        die(f"SOQL failed: {query}\n{err}")
    return data.get("records", []) if isinstance(data, dict) else []


def create(object_name, payload, tag, note):
    created, err = sf_api("POST", f"{APIV}/sobjects/{object_name}", body=payload, tag=tag)
    if err:
        die(f"CREATE {object_name} failed ({note}):\n{err}")
    rec_id = created.get("id") if isinstance(created, dict) else None
    if not rec_id:
        die(f"CREATE {object_name} ({note}) returned no id: {created}")
    return rec_id


def update(object_name, rec_id, payload, tag, note):
    _, err = sf_api("PATCH", f"{APIV}/sobjects/{object_name}/{rec_id}", body=payload, tag=tag)
    if err:
        die(f"UPDATE {object_name} {rec_id} failed ({note}):\n{err}")


def get(object_name, rec_id):
    data, err = sf_api("GET", f"{APIV}/sobjects/{object_name}/{rec_id}")
    if err:
        die(f"GET {object_name} {rec_id} failed: {err}")
    return data


def one(records, note):
    if len(records) > 1:
        die(f"lookup returned {len(records)} records, expected <= 1 ({note})")
    return records[0] if records else None


def slugify(text):
    return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-")[:80]


def main():
    global ORG
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--org", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--theme", required=True)
    ns = ap.parse_args()
    ORG = ns.org

    store = one(soql(f"SELECT Id FROM s_c__Store__c WHERE Name = '{ns.store}'"), "store")
    theme = one(soql(f"SELECT Id FROM s_c__Theme__c WHERE Name = '{ns.theme}'"), "theme")
    if not store or not theme:
        die(f"store '{ns.store}' or theme '{ns.theme}' not found on {ORG}")
    print(f"{'DRY-RUN' if DRY else 'POST'} - live-auction install (org {ORG})")

    print("\n== theme templates ==")
    for key, filename in TEMPLATES:
        p = THEME_DIR / filename
        if not p.exists():
            die(f"missing file: {p}")
        content = p.read_text(encoding="utf-8")
        hit = one(soql(
            f"SELECT Id, s_c__Content__c FROM s_c__Theme_Template__c"
            f" WHERE s_c__Theme_Id__c = '{theme['Id']}' AND s_c__Key__c = '{key}'"), f"template {key}")
        if hit and (hit.get("s_c__Content__c") or "").strip() == content.strip():
            print(f"  SKIP {key} (content identical)")
            continue
        print(f"  {'~' if hit else '+'} {key} ({len(content)} chars)")
        if DRY:
            continue
        if hit:
            update("s_c__Theme_Template__c", hit["Id"], {"s_c__Content__c": content}, "t_upd", key)
        else:
            rec_id = create("s_c__Theme_Template__c",
                            {"s_c__Theme_Id__c": theme["Id"], "s_c__Key__c": key, "s_c__Content__c": content},
                            "t_new", key)
            got = get("s_c__Theme_Template__c", rec_id)
            if got.get("s_c__Key__c") != key:
                die(f"template verify failed: key {got.get('s_c__Key__c')}")
            print(f"    -> created + verified {rec_id}")

    print("\n== pages ==")
    for path, title, filename in PAGES:
        p = THEME_DIR / filename
        if not p.exists():
            die(f"missing file: {p}")
        body = p.read_text(encoding="utf-8")
        hit = one(soql(
            f"SELECT Id FROM s_c__Page__c WHERE s_c__Store_Id__c = '{store['Id']}'"
            f" AND s_c__Path__c = '{path}'"), f"page {path}")
        if hit:
            print(f"  ~ {path} (refresh body, id {hit['Id']})")
            if not DRY:
                update("s_c__Page__c", hit["Id"], {"s_c__Body_Markdown__c": body}, "p_upd", path)
            continue
        print(f"  + {path} ({len(body)} chars)")
        if DRY:
            continue
        rec_id = create("s_c__Page__c", {
            "Name": title,
            "s_c__Title__c": title,
            "s_c__Path__c": path,
            "s_c__Slug__c": slugify(title),
            "s_c__Store_Id__c": store["Id"],
            "s_c__Body_Markdown__c": body,
        }, "p_new", path)
        got = get("s_c__Page__c", rec_id)
        if got.get("s_c__Path__c") != path:
            die(f"page verify failed: path {got.get('s_c__Path__c')}")
        print(f"    -> created + verified {rec_id}")
    print("\nDone.")


if __name__ == "__main__":
    main()

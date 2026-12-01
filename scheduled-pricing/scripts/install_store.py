#!/usr/bin/env python3
"""Install the scheduled-pricing storefront pieces into one store.

Dry-run by default. Post: --post with env SP_STORE_CONFIRMED=1.
Prereq: metadata deployed (scripts/deploy_metadata.sh) and a StoreConnect
store with a theme and a price book.

Creates, in order:
  1. four theme templates on the chosen theme (from ../theme)
  2. read Custom Data Mappings for SP_Product_Price_Schedule__c
  3. optional seed rows in SP_Product_Price_Schedule__c (--product-code)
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
APIV = "/services/data/v64.0"

TEMPLATES = {
    "controllers/carts/add": "controllers-carts-add.liquid",
    "snippets/scheduled_price": "snippets-scheduled_price.liquid",
    "snippets/schedule_prices": "snippets-schedule_prices.liquid",
    "snippets/products/product/add_to_cart": "snippets-products-product-add_to_cart.liquid",
}

CDM_FIELDS = ["Product__c", "Visit_Date__c", "Price_Mode__c", "Value__c",
              "Price_Books__c", "Reason__c", "Active__c"]

# Example rows: date, price mode, value, reason. Every row uses the one
# price book given with --pricebook. Replace with your own dates and reasons.
EXAMPLE_ROWS = [
    ("2026-12-26", "Percentage Increase", 10, "Holiday week premium"),
    ("2027-01-02", "Fixed Price", 22, "Special event night"),
    ("2027-05-04", "Percentage Increase", 25, "Anniversary date"),
    ("2027-08-02", "Additional Amount", 5, "Peak season weekend"),
]

DRY = "--post" not in sys.argv
if not DRY and os.environ.get("SP_STORE_CONFIRMED") != "1":
    sys.exit("REFUSED: --post requires SP_STORE_CONFIRMED=1")


def die(msg):
    print(f"\nABORT: {msg}")
    sys.exit(1)


def tmpjson(payload, tag):
    p = Path(os.environ.get("TMPDIR", "/tmp")) / f"sp_install_{tag}.json"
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
        die(f"CREATE {object_name} failed ({note}):\n{err}\npayload keys: {sorted(payload)}")
    rec_id = created.get("id") if isinstance(created, dict) else None
    if not rec_id:
        die(f"CREATE {object_name} ({note}) returned no id: {created}")
    return rec_id


def get(object_name, rec_id):
    data, err = sf_api("GET", f"{APIV}/sobjects/{object_name}/{rec_id}")
    if err:
        die(f"GET {object_name} {rec_id} failed: {err}")
    return data


def one(records, note):
    if len(records) > 1:
        die(f"lookup returned {len(records)} records, expected <= 1 ({note})")
    return records[0] if records else None


def read_file(*parts):
    p = THEME_DIR.joinpath(*parts)
    if not p.exists():
        die(f"missing file: {p}")
    return p.read_text(encoding="utf-8")


def trunc(s, n=120):
    s = str(s)
    return s if len(s) <= n else s[: n - 3] + "..."


def show(object_name, payload, note):
    print(f"    [{object_name}] {note}")
    flat = {k: (trunc(v) if isinstance(v, str) and len(v) > 120 else v) for k, v in payload.items()}
    print("      " + json.dumps(flat, ensure_ascii=False)[:820])


def verify(object_name, rec_id, checks, note):
    got = get(object_name, rec_id)
    bad = []
    for key, expect in checks.items():
        actual = got.get(key)
        if callable(expect):
            ok = expect(actual)
        else:
            ok = actual == expect
        if not ok:
            bad.append(f"{key}={trunc(actual, 60)}")
    if bad:
        die(f"VERIFY {object_name} {rec_id} ({note}) mismatch: {'; '.join(bad)}")
    return got


def mark(obj, rec_id, note):
    print(f"    -> created + verified {rec_id}  ({note})")


# ---------- prereqs ----------

def prereqs(store_name, theme_name, pricebook_name, product_code):
    store = one(soql(f"SELECT Id FROM s_c__Store__c WHERE Name = '{store_name}'"), "store")
    theme = one(soql(f"SELECT Id FROM s_c__Theme__c WHERE Name = '{theme_name}'"), "theme")
    pb = one(soql(f"SELECT Id FROM Pricebook2 WHERE Name = '{pricebook_name}'"), "pricebook")
    state = {"store": store["Id"] if store else None,
             "theme": theme["Id"] if theme else None,
             "pricebook": pricebook_name}
    missing = [n for n, v in (("store", store), ("theme", theme), ("pricebook", pb)) if not v]
    print(f"  store {state['store']}  theme {state['theme']}  pricebook {pb['Id'] if pb else '(missing)'}")
    if missing:
        die(f"not found on {ORG}: {', '.join(missing)} - check the names given")
    _, desc_err = sf_api("GET", f"{APIV}/sobjects/SP_Product_Price_Schedule__c/describe")
    if desc_err:
        print("  [note] SP_Product_Price_Schedule__c not on the org yet - run scripts/deploy_metadata.sh first")
    else:
        print("  schedule object present")
    if product_code:
        prod = one(soql(f"SELECT Id FROM Product2 WHERE ProductCode = '{product_code}'"), f"product {product_code}")
        state["product_id"] = prod["Id"] if prod else None
        if not state["product_id"]:
            print(f"  [note] product {product_code} not found - seed rows will be skipped")
    return state


# ---------- phase 1: theme templates ----------

def phase_templates(state):
    print("\n== 1. Theme templates ==")
    for key, rel in TEMPLATES.items():
        hit = one(soql(f"SELECT Id FROM s_c__Theme_Template__c WHERE s_c__Theme_Id__c = '{state['theme']}' AND s_c__Key__c = '{key}'"), f"template {key}")
        if hit:
            print(f"  SKIP {key} (exists)")
            continue
        content = read_file(rel)
        payload = {"s_c__Theme_Id__c": state["theme"], "s_c__Key__c": key, "s_c__Content__c" : content}
        show("s_c__Theme_Template__c", payload, f"key {key} ({len(content)} chars)")
        if DRY:
            continue
        rec_id = create("s_c__Theme_Template__c", payload, "sp_template", key)
        verify("s_c__Theme_Template__c", rec_id, {"s_c__Key__c": key}, f"template {key}")
        mark("s_c__Theme_Template__c", rec_id, key)


# ---------- phase 2: CDMs ----------

def phase_cdm(state):
    print("\n== 2. Custom Data Mappings (read) ==")
    have = {r["s_c__Field_API_Name__c"] for r in soql(
        "SELECT s_c__Field_API_Name__c FROM s_c__Custom_Data_Mapping__c"
        " WHERE s_c__Object_API_Name__c = 'SP_Product_Price_Schedule__c'")}
    for f in CDM_FIELDS:
        if f in have:
            print(f"  SKIP {f} (already mapped)")
            continue
        payload = {"s_c__Object_API_Name__c": "SP_Product_Price_Schedule__c",
                   "s_c__Field_API_Name__c": f, "s_c__Access_Level__c": "read"}
        show("s_c__Custom_Data_Mapping__c", payload, f"CDM {f}")
        if DRY:
            continue
        rec_id = create("s_c__Custom_Data_Mapping__c", payload, "sp_cdm", f)
        verify("s_c__Custom_Data_Mapping__c", rec_id,
               {"s_c__Object_API_Name__c": "SP_Product_Price_Schedule__c", "s_c__Field_API_Name__c": f}, f"cdm {f}")
        mark("s_c__Custom_Data_Mapping__c", rec_id, f"cdm {f}")


# ---------- phase 3: seed rows ----------

def phase_seed(state, rows, pricebook_name):
    print("\n== 3. Seed rows in SP_Product_Price_Schedule__c ==")
    product_id = state.get("product_id")
    if not product_id:
        print("  [skip] no product code resolved - point --product-code at a bookable product")
        return
    for d, m, v, r in rows:
        exists_q = f"SELECT Id FROM SP_Product_Price_Schedule__c WHERE Product__c = '{product_id}' AND Visit_Date__c = {d}"
        exists = one(soql(exists_q), f"row {d}")
        if exists:
            print(f"  SKIP {d} (row exists)")
            continue
        payload = {"Product__c": product_id, "Visit_Date__c": d, "Price_Mode__c": m, "Value__c": v,
                   "Price_Books__c": pricebook_name, "Reason__c": r, "Active__c": True}
        show("SP_Product_Price_Schedule__c", payload, f"row {d}")
        if DRY:
            continue
        rec_id = create("SP_Product_Price_Schedule__c", payload, "sp_row", d)
        verify("SP_Product_Price_Schedule__c", rec_id, {"Visit_Date__c": d, "Price_Mode__c": m,
                "Value__c": float(v), "Active__c": True}, f"row {d}")
        mark("SP_Product_Price_Schedule__c", rec_id, f"row {d} {m} {v}")


def main():
    global ORG
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--org", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--theme", required=True)
    ap.add_argument("--pricebook", required=True)
    ap.add_argument("--product-code", default=None)
    ap.add_argument("--rows", default=None, help="optional seed CSV: date,mode,value,reason per line")
    ns = ap.parse_args()
    ORG = ns.org

    print(f"{'DRY-RUN' if DRY else 'POST'} - scheduled pricing install (org {ORG})")
    state = prereqs(ns.store, ns.theme, ns.pricebook, ns.product_code)
    phase_templates(state)
    phase_cdm(state)
    rows = EXAMPLE_ROWS
    if ns.rows:
        rows = []
        for line in Path(ns.rows).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            d, m, v, r = (part.strip() for part in line.split(",", 3))
            rows.append((d, m, float(v), r))
    phase_seed(state, rows, ns.pricebook)
    print("\nDone.")


if __name__ == "__main__":
    main()

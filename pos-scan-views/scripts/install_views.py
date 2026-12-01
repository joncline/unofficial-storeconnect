#!/usr/bin/env python3
"""Install the POS scan/views kit into one store's org.

Dry-run by default. Post: --post with env POS_VIEWS_CONFIRMED=1.
Creates, in order:
  1. relay pages (storefront pages at /find-member and /find-booking)
  2. s_c__Pos_View__c records for each views/*.liquid (matched by
     Identifier; HTML refreshed in place on re-run)
  3. with --with-tile: a tile face view, a "Service" action group, and the
     action item that modal:opens the booking check-in view. The tile face
     renders on one outlet only (the register code given with
     --register-code); every other outlet shows the hide-marker pattern.
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
VIEW_DIR = HERE.parent / "views"

VIEWS = [
    ("view-member-lookup.liquid", "Member Lookup", "member-lookup"),
    ("view-booking-checkin.liquid", "Book Check-In", "booking-checkin"),
    ("view-person-search.liquid", "Citizen Search", "citizen-search"),
    ("example-bill-payment.liquid", "Bill Payment", "bill-payment"),
    ("example-meal-builder.liquid", "Meal Builder", "meal-builder"),
    ("example-configurator.liquid", "Product Configurator", "product-configurator"),
]

PAGES = [
    ("relay-find-member.liquid", "Find Member Relay", "/find-member"),
    ("relay-find-booking.liquid", "Find Booking Relay", "/find-booking"),
]

TILE_FACE_FILE = "tile-booking-checkin.liquid"
TILE_FACE_NAME = "Book Check-In Tile"
TILE_OPENS = "booking-checkin"

DRY = "--post" not in sys.argv
if not DRY and os.environ.get("POS_VIEWS_CONFIRMED") != "1":
    sys.exit("REFUSED: --post requires POS_VIEWS_CONFIRMED=1")


def die(msg):
    print(f"\nABORT: {msg}")
    sys.exit(1)


def tmpjson(payload, tag):
    p = Path(os.environ.get("TMPDIR", "/tmp")) / f"poskit_{tag}.json"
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


def read_view(filename):
    p = VIEW_DIR / filename
    if not p.exists():
        die(f"missing file: {p}")
    return p.read_text(encoding="utf-8")


def slugify(text):
    return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-")[:80]


# ---------- phases ----------

def resolve_store(store_name):
    store = one(soql(f"SELECT Id, Name FROM s_c__Store__c WHERE Name = '{store_name}'"), "store")
    if not store:
        die(f"store '{store_name}' not found on {ORG}")
    print(f"  store {store['Name']} ({store['Id']})")
    return store


def phase_pages(store):
    print("\n== 1. Relay pages ==")
    for filename, title, path in PAGES:
        body = read_view(filename)
        hit = one(soql(
            f"SELECT Id FROM s_c__Page__c WHERE s_c__Store_Id__c = '{store['Id']}'"
            f" AND s_c__Path__c = '{path}'"), f"page {path}")
        payload = {
            "Name": title,
            "s_c__Title__c": title,
            "s_c__Path__c": path,
            "s_c__Slug__c": slugify(title),
            "s_c__Store_Id__c": store["Id"],
            "s_c__Body_Markdown__c": body,
        }
        if hit:
            print(f"  ~ {path} (refresh body, {len(body)} chars, id {hit['Id']})")
            if not DRY:
                update("s_c__Page__c", hit["Id"], {"s_c__Body_Markdown__c": body}, "pg_upd", path)
            continue
        print(f"  + {path} ({len(body)} chars)")
        if DRY:
            continue
        rec_id = create("s_c__Page__c", payload, "pg_new", path)
        got = get("s_c__Page__c", rec_id)
        if got.get("s_c__Path__c") != path:
            die(f"page verify failed: path {got.get('s_c__Path__c')}")
        print(f"    -> created + verified {rec_id}")


def phase_views():
    print("\n== 2. POS views ==")
    existing = soql("SELECT Id, Name, s_c__Identifier__c FROM s_c__Pos_View__c")
    by_ident = {r["s_c__Identifier__c"]: r for r in existing if r.get("s_c__Identifier__c")}
    by_name = {r["Name"]: r for r in existing}
    for filename, name, ident in VIEWS:
        html = read_view(filename)
        found = by_ident.get(ident) or by_name.get(name)
        payload = {"Name": name, "s_c__Html_Template__c": html, "s_c__Identifier__c": ident}
        if found:
            print(f"  ~ {name} (refresh {len(html)} chars, id {found['Id']})")
            if not DRY:
                update("s_c__Pos_View__c", found["Id"], payload, "pv_upd", name)
        else:
            print(f"  + {name} ({len(html)} chars, identifier {ident})")
            if DRY:
                continue
            rec_id = create("s_c__Pos_View__c", payload, "pv_new", name)
            got = get("s_c__Pos_View__c", rec_id)
            if got.get("s_c__Identifier__c") != ident:
                die(f"view verify failed: identifier {got.get('s_c__Identifier__c')}")
            print(f"    -> created + verified {rec_id}")


def phase_tile(register_code):
    print("\n== 3. Check-in tile (one outlet) ==")
    face_html = read_view(TILE_FACE_FILE)
    if not register_code:
        print("  [note] no --register-code given: the tile face still contains the example code 'desk-register-example'")
    else:
        face_html = face_html.replace("desk-register-example", register_code)
        print(f"  tile bound to register code {register_code}")
    faces = soql(f"SELECT Id, Name FROM s_c__Pos_View__c WHERE Name = '{TILE_FACE_NAME}'")
    face = one(faces, "tile face")
    if face:
        print(f"  ~ tile face (refresh, id {face['Id']})")
        if not DRY:
            update("s_c__Pos_View__c", face["Id"], {"Name": TILE_FACE_NAME, "s_c__Html_Template__c": face_html}, "tf_upd", TILE_FACE_NAME)
    else:
        print(f"  + tile face ({len(face_html)} chars)")
        if DRY:
            face_id = "DRY_FACE"
        else:
            face_id = create("s_c__Pos_View__c", {"Name": TILE_FACE_NAME, "s_c__Html_Template__c": face_html}, "tf_new", TILE_FACE_NAME)
            print(f"    -> created {face_id}")

    group = one(soql("SELECT Id FROM s_c__Pos_Action_Group__c WHERE s_c__Identifier__c = 'service'"), "service group")
    if group:
        group_id = group["Id"]
        print(f"  (exists) action group Service ({group_id})")
    elif DRY:
        group_id = "DRY_GROUP"
        print("  + action group Service (grid 2x2, identifier=service)")
    else:
        group_id = create("s_c__Pos_Action_Group__c",
                          {"Name": "Service", "s_c__Identifier__c": "service",
                           "s_c__Type__c": "grid", "s_c__Rows__c": 2, "s_c__Columns__c": 2},
                          "ag_new", "Service group")
        print(f"  + action group Service ({group_id})")

    if not group_id.startswith("DRY_"):
        existing_item = one(soql(
            f"SELECT Id FROM s_c__Pos_Action_Item__c"
            f" WHERE s_c__Parent_Pos_Action_Group_Id__c = '{group_id}'"
            f" AND Name = 'Book Check-In'"), "tile item")
    else:
        existing_item = None
    item_payload = {
        "Name": "Book Check-In",
        "s_c__Display_Name__c": "Book Check-In",
        "s_c__Action__c": "modal:open:view",
        "s_c__Params__c": f"view_identifier={TILE_OPENS}",
        "s_c__Pos_View_Id__c": face_id,
        "s_c__Parent_Pos_Action_Group_Id__c": group_id,
        "s_c__Row__c": 0,
        "s_c__Column__c": 0,
        "s_c__Type__c": "action",
    }
    if existing_item:
        print(f"  ~ tile action item (refresh, id {existing_item['Id']})")
        if not DRY:
            update("s_c__Pos_Action_Item__c", existing_item["Id"], item_payload, "ai_upd", "Book Check-In")
    else:
        print("  + tile action item (modal:open:view -> %s)" % TILE_OPENS)
        if not DRY:
            rec_id = create("s_c__Pos_Action_Item__c", item_payload, "ai_new", "Book Check-In")
            print(f"    -> created {rec_id}")


def main():
    global ORG
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--org", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--with-tile", action="store_true", help="also create the check-in tile + action group")
    ap.add_argument("--register-code", default=None, help="outlet register code the tile renders on")
    ns = ap.parse_args()
    ORG = ns.org

    print(f"{'DRY-RUN' if DRY else 'POST'} - POS scan/views install (org {ORG})")
    store = resolve_store(ns.store)
    phase_pages(store)
    phase_views()
    if ns.with_tile:
        phase_tile(ns.register_code)
    else:
        print("\n== 3. Check-in tile: skipped (pass --with-tile and --register-code) ==")
    print("\nDone.")


if __name__ == "__main__":
    main()

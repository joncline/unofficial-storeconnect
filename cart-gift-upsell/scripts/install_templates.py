#!/usr/bin/env python3
"""Upsert theme templates from the theme/ directory into one theme.

Dry-run by default. Post: --post with env TEMPLATES_CONFIRMED=1.
Every file maps to a theme template s_c__Key__c via the manifest below.
Idempotent: templates matched by theme + key; content refreshed in place,
checked with a .strip() compare (Salesforce trims trailing newlines).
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

# key on the theme -> file in theme/
TEMPLATES = [
    ("snippets/while_here", "snippets-while_here.liquid"),
    ("snippets/roundup_offers", "snippets-roundup_offers.liquid"),
]

APIV = "/services/data/v64.0"
DRY = "--post" not in sys.argv
if not DRY and os.environ.get("TEMPLATES_CONFIRMED") != "1":
    sys.exit("REFUSED: --post requires TEMPLATES_CONFIRMED=1")


def die(msg):
    print(f"\nABORT: {msg}")
    sys.exit(1)


def tmpjson(payload, tag):
    p = Path(os.environ.get("TMPDIR", "/tmp")) / f"tpl_{tag}.json"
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


def one(records, note):
    if len(records) > 1:
        die(f"lookup returned {len(records)} records, expected <= 1 ({note})")
    return records[0] if records else None


def main():
    global ORG
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--org", required=True)
    ap.add_argument("--theme", required=True, help="theme record Name")
    ns = ap.parse_args()
    ORG = ns.org

    theme = one(soql(f"SELECT Id FROM s_c__Theme__c WHERE Name = '{ns.theme}'"), "theme")
    if not theme:
        die(f"theme '{ns.theme}' not found on {ORG}")
    theme_id = theme["Id"]
    print(f"{'DRY-RUN' if DRY else 'POST'} - theme templates (org {ORG}, theme {theme_id})")

    for key, filename in TEMPLATES:
        p = THEME_DIR / filename
        if not p.exists():
            die(f"missing file: {p}")
        content = p.read_text(encoding="utf-8")
        hit = one(soql(
            f"SELECT Id, s_c__Content__c FROM s_c__Theme_Template__c"
            f" WHERE s_c__Theme_Id__c = '{theme_id}' AND s_c__Key__c = '{key}'"), f"template {key}")
        if hit and (hit.get("s_c__Content__c") or "").strip() == content.strip():
            print(f"  SKIP {key} (content identical)")
            continue
        note = f"key {key} ({len(content)} chars)"
        if hit:
            print(f"  ~ {key} (content differs -> refresh)")
        else:
            print(f"  + {key} ({note})")
        if DRY:
            continue
        payload = {"s_c__Theme_Id__c": theme_id, "s_c__Key__c": key, "s_c__Content__c": content}
        if hit:
            update("s_c__Theme_Template__c", hit["Id"], {"s_c__Content__c": content}, "upd", key)
            print(f"    -> refreshed {hit['Id']}")
        else:
            rec_id = create("s_c__Theme_Template__c", payload, "new", key)
            print(f"    -> created + verified {rec_id}")
    print("\nDone.")


if __name__ == "__main__":
    main()

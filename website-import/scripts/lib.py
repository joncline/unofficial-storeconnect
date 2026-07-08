"""Shared utilities for StoreConnect website-import tooling.

Vendored from ../site-migration/scripts/lib.py — keep the shared functions in
sync. The website-import package is deliberately self-contained (per its README /
CLAUDE.md: "everything you need is here"), so lib.py is copied here rather than
cross-imported. Import-specific helpers are appended in the marked section at the
bottom of this file.
"""

import csv
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

_ANSI = re.compile(r'\x1b\[[0-9;]*m')


def _dejson(text):
    """Parse JSON, tolerating ANSI color codes some sf/oclif setups emit even with --json."""
    return json.loads(_ANSI.sub('', text))


def sf_query(org, soql):
    result = subprocess.run(
        ['sf', 'data', 'query', '--target-org', org, '--query', soql, '--json'],
        capture_output=True,
        text=True,
    )
    try:
        data = _dejson(result.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"Could not parse sf output:\n{result.stdout[:500]}")

    if data.get('status', 0) != 0:
        raise RuntimeError(data.get('message') or data.get('data', {}).get('message') or 'Query failed')

    return data['result']['records']


def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def pull_theme(org, theme_id, repo_root):
    """Pull all records for a single theme and write to orgs/<org>/themes/<slug>/."""
    themes = sf_query(
        org,
        f"SELECT Id, Name, s_c__sC_Id__c FROM s_c__Theme__c WHERE Id = '{theme_id}'",
    )
    if not themes:
        raise RuntimeError(f"Theme {theme_id} not found in org {org}")

    theme = themes[0]
    theme_name = theme['Name']
    theme_sc_id = theme.get('s_c__sC_Id__c') or ''
    slug = slugify(theme_name)

    out = Path(repo_root) / 'orgs' / org / 'themes' / slug
    print(f"  {theme_name}  →  orgs/{org}/themes/{slug}")

    out.mkdir(parents=True, exist_ok=True)
    (out / 'templates').mkdir(exist_ok=True)
    (out / 'assets').mkdir(exist_ok=True)

    pulled_at = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')

    (out / 'theme.md').write_text(
        f"# Theme: {theme_name}\n\n"
        f"| Field | Value |\n"
        f"|---|---|\n"
        f"| Salesforce ID | `{theme_id}` |\n"
        f"| StoreConnect ID | `{theme_sc_id}` |\n"
        f"| Org | `{org}` |\n"
        f"| Pulled | {pulled_at} |\n"
    )

    # Templates
    templates = sf_query(
        org,
        f"SELECT s_c__Key__c, s_c__Content__c "
        f"FROM s_c__Theme_Template__c "
        f"WHERE s_c__Theme_Id__c = '{theme_id}' "
        f"ORDER BY s_c__Key__c",
    )
    for t in templates:
        key = t['s_c__Key__c']
        path = out / 'templates' / (key + '.liquid')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(t['s_c__Content__c'] or '')

    # Variables
    variables = sf_query(
        org,
        f"SELECT s_c__Key__c, s_c__Value__c "
        f"FROM s_c__Theme_Variable__c "
        f"WHERE s_c__Theme_Id__c = '{theme_id}' "
        f"ORDER BY s_c__Key__c",
    )
    with open(out / 'variables.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['key', 'value'])
        for v in variables:
            w.writerow([v['s_c__Key__c'], v.get('s_c__Value__c') or ''])

    # Locales
    locales = sf_query(
        org,
        f"SELECT Name, s_c__Code__c, s_c__Active__c, s_c__Default__c "
        f"FROM s_c__Theme_Locale__c "
        f"WHERE s_c__Theme_Id__c = '{theme_id}' "
        f"ORDER BY s_c__Code__c",
    )
    with open(out / 'locales.md', 'w') as f:
        f.write(f"# Locales: {theme_name}\n\n")
        f.write("| Name | Code | Active | Default |\n")
        f.write("|---|---|---|---|\n")
        for locale in locales:
            f.write(
                f"| {locale['Name']} "
                f"| {locale['s_c__Code__c']} "
                f"| {locale['s_c__Active__c']} "
                f"| {locale['s_c__Default__c']} |\n"
            )

    # Assets
    assets = sf_query(
        org,
        f"SELECT s_c__Key__c, s_c__Url__c "
        f"FROM s_c__Theme_Asset__c "
        f"WHERE s_c__Theme_Id__c = '{theme_id}' "
        f"ORDER BY s_c__Key__c",
    )
    with open(out / 'assets.md', 'w') as f:
        f.write(f"# Assets: {theme_name}\n\n")
        f.write("| Key | URL |\n")
        f.write("|---|---|\n")
        for a in assets:
            f.write(f"| {a['s_c__Key__c']} | {a.get('s_c__Url__c') or ''} |\n")

    for a in assets:
        key = a['s_c__Key__c']
        url = a.get('s_c__Url__c')
        if url:
            dest = out / 'assets' / key
            dest.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['curl', '-sL', url, '-o', str(dest)], capture_output=True)

    return {
        'name': theme_name,
        'templates': len(templates),
        'variables': len(variables),
        'locales': len(locales),
        'assets': len(assets),
    }


def get_sc_orgs():
    """Return aliases of all connected orgs whose alias starts with 'sc'."""
    result = subprocess.run(
        ['sf', 'org', 'list', '--json'],
        capture_output=True,
        text=True,
    )
    data = json.loads(result.stdout)
    orgs = []
    for key in ('nonScratchOrgs', 'sandboxes', 'scratchOrgs', 'other'):
        for org in data.get('result', {}).get(key, []):
            alias = org.get('alias', '')
            status = org.get('connectedStatus', '')
            if alias.lower().startswith('sc') and status in ('Connected', 'NamedOrgNotFoundError'):
                if alias not in orgs:
                    orgs.append(alias)
    return sorted(orgs)


def should_skip(theme_name):
    """Skip themes explicitly marked for deletion."""
    return 'TO BE DELETED' in theme_name.upper()


def _sf_rest(org, method, path, body=None):
    """Call the Salesforce REST API via sf CLI. Returns parsed JSON or None (204)."""
    import os, tempfile
    args = ['sf', 'api', 'request', 'rest', path, '--method', method, '--target-org', org]
    tmp = None
    if body is not None:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(body, f)
            tmp = f.name
        args += ['--body', f'@{tmp}']
    result = subprocess.run(args, capture_output=True, text=True)
    if tmp:
        os.unlink(tmp)

    # Ignore beta command warnings, but fail on actual errors
    stderr = result.stderr.strip() if result.stderr else ''
    is_beta_warning = 'beta' in stderr.lower() and result.returncode == 1
    if result.returncode != 0 and not is_beta_warning:
        raise RuntimeError(
            f"sf CLI failed on {method} {path} (exit {result.returncode}): "
            f"{stderr or result.stdout.strip() or '(no output)'}"
        )

    text = result.stdout.strip()
    if not text:
        return None
    parsed = _dejson(text)
    if isinstance(parsed, list) and parsed and 'errorCode' in parsed[0]:
        raise RuntimeError(f"SF API error on {method} {path}: {parsed[0].get('message')} ({parsed[0].get('errorCode')})")
    return parsed


def create_record(org, sobject, data):
    """POST a new Salesforce record via REST API. Returns the new record Id."""
    result = _sf_rest(org, 'POST', f'/services/data/v62.0/sobjects/{sobject}', data)
    if not result or not result.get('success'):
        raise RuntimeError(f"Create {sobject} failed: {result}")
    return result['id']


def update_record(org, sobject, record_id, data):
    """PATCH a Salesforce record via REST API."""
    _sf_rest(org, 'PATCH', f'/services/data/v62.0/sobjects/{sobject}/{record_id}', data)


def delete_record(org, sobject, record_id):
    """DELETE a Salesforce record via `sf data delete record`.

    Note: we don't reuse _sf_rest because `sf api request rest --method DELETE`
    rejects requests without a body ("No 'mode' found in 'body' entry"), so
    REST-style deletes via that path silently fail.
    """
    result = subprocess.run(
        ['sf', 'data', 'delete', 'record',
         '--sobject', sobject, '--record-id', record_id,
         '--target-org', org],
        capture_output=True, text=True,
    )
    if result.returncode != 0 or 'Successfully deleted' not in result.stdout:
        raise RuntimeError(
            f"Delete {sobject}/{record_id} failed: "
            f"{result.stderr.strip() or result.stdout.strip() or '(no output)'}"
        )


def create_theme(org, name):
    """Create a new Theme record. Returns the record Id."""
    return create_record(org, 's_c__Theme__c', {'Name': name})


def push_template(org, theme_id, key, content):
    """Create or update a Theme Template record. Returns the record Id."""
    existing = sf_query(
        org,
        f"SELECT Id FROM s_c__Theme_Template__c "
        f"WHERE s_c__Theme_Id__c = '{theme_id}' AND s_c__Key__c = '{key}'",
    )
    if existing:
        update_record(org, 's_c__Theme_Template__c', existing[0]['Id'], {'s_c__Content__c': content})
        return existing[0]['Id']
    return create_record(org, 's_c__Theme_Template__c', {
        's_c__Theme_Id__c': theme_id,
        's_c__Key__c': key,
        's_c__Content__c': content,
    })


def push_variable(org, theme_id, key, value):
    """Create or update a Theme Variable record. Returns the record Id."""
    existing = sf_query(
        org,
        f"SELECT Id FROM s_c__Theme_Variable__c "
        f"WHERE s_c__Theme_Id__c = '{theme_id}' AND s_c__Key__c = '{key}'",
    )
    if existing:
        update_record(org, 's_c__Theme_Variable__c', existing[0]['Id'], {'s_c__Value__c': value})
        return existing[0]['Id']
    return create_record(org, 's_c__Theme_Variable__c', {
        's_c__Theme_Id__c': theme_id,
        's_c__Key__c': key,
        's_c__Value__c': value,
    })


def push_locale(org, theme_id, code, name, active, default):
    """Create or update a Theme Locale record. Returns the record Id."""
    existing = sf_query(
        org,
        f"SELECT Id FROM s_c__Theme_Locale__c "
        f"WHERE s_c__Theme_Id__c = '{theme_id}' AND s_c__Code__c = '{code}'",
    )
    fields = {'Name': name, 's_c__Active__c': active, 's_c__Default__c': default}
    if existing:
        update_record(org, 's_c__Theme_Locale__c', existing[0]['Id'], fields)
        return existing[0]['Id']
    return create_record(org, 's_c__Theme_Locale__c', {
        's_c__Theme_Id__c': theme_id,
        's_c__Code__c': code,
        **fields,
    })


def push_asset(org, theme_id, key, url):
    """Create or update a Theme Asset record (CDN URL). Returns the record Id."""
    existing = sf_query(
        org,
        f"SELECT Id FROM s_c__Theme_Asset__c "
        f"WHERE s_c__Theme_Id__c = '{theme_id}' AND s_c__Key__c = '{key}'",
    )
    if existing:
        update_record(org, 's_c__Theme_Asset__c', existing[0]['Id'], {'s_c__Url__c': url})
        return existing[0]['Id']
    return create_record(org, 's_c__Theme_Asset__c', {
        's_c__Theme_Id__c': theme_id,
        's_c__Key__c': key,
        's_c__Url__c': url,
    })


def push_store_variable(org, store_id, key, value, available_in_liquid):
    """Create or update a Store Variable record. Returns the record Id."""
    existing = sf_query(
        org,
        f"SELECT Id FROM s_c__Store_Variable__c "
        f"WHERE s_c__Store_Id__c = '{store_id}' AND s_c__Key__c = '{key}'",
    )
    fields = {'s_c__Value__c': value, 's_c__Available_In_Liquid__c': available_in_liquid}
    if existing:
        update_record(org, 's_c__Store_Variable__c', existing[0]['Id'], fields)
        return existing[0]['Id']
    return create_record(org, 's_c__Store_Variable__c', {
        's_c__Store_Id__c': store_id,
        's_c__Key__c': key,
        'Name': key,
        **fields,
    })


# ==========================================================================
# website-import additions (not in the vendored site-migration lib.py)
# ==========================================================================

from urllib.parse import quote  # noqa: E402

API = '/services/data/v62.0'
TOOLING = f'{API}/tooling'


def _soql_escape(v):
    """Escape a value for embedding in a single-quoted SOQL literal."""
    return str(v).replace('\\', '\\\\').replace("'", "\\'")


def norm_prefix(raw):
    """Normalize a URL prefix to a bare slug (no slashes, [a-z0-9-])."""
    return slugify(raw)


def keyed(v, prefix):
    """Prefix an org-wide-unique key with the namespace: `{prefix}-{v}`.

    The prefixed value is BOTH the written value and the idempotency key. Used
    for Product ProductCode/Slug, page/article Slug, and Media / Content_Block /
    Menu_Item identifiers — the flat unique keys. Category/page/article *Path*
    is NOT prefixed (nesting under the {prefix} root namespaces those).
    """
    return f'{prefix}-{v}' if (prefix and v) else v


def marker(prefix):
    """The rollback/scoping marker string for a given import prefix."""
    return f'website-import:{prefix}'


def head_verify(url):
    """Return True if an image URL resolves (2xx/3xx). Dependency-free (curl)."""
    if not url:
        return False
    for args in (['-sIL'], ['-sL', '-r', '0-0']):  # HEAD, then a 1-byte GET fallback
        r = subprocess.run(
            ['curl', *args, '-o', '/dev/null', '-w', '%{http_code}', '--max-time', '20', url],
            capture_output=True, text=True,
        )
        code = (r.stdout or '').strip()[-3:]
        if code[:1] in ('2', '3'):
            return True
    return False


def resolve_store(org, id_or_path):
    """Select an EXISTING store by 15/18-char Id or by s_c__Path__c.

    Returns the store record dict plus '_taxonomy_id' (the store's single
    taxonomy). NEVER writes Path/domain/Default — this is read-only selection.
    """
    ref = str(id_or_path).strip()
    where = f"Id = '{ref}'" if re.fullmatch(r'[a-zA-Z0-9]{15,18}', ref) else \
        f"s_c__Path__c = '{_soql_escape(ref)}'"
    rows = sf_query(
        org,
        "SELECT Id, Name, s_c__Path__c, s_c__Pricebook_Id__c, s_c__Currency__c, "
        "s_c__Header_Menu_Id__c, s_c__Footer_Menu_Id__c, s_c__Cache_Version__c, "
        "s_c__Custom_Styles__c, s_c__Default__c "
        f"FROM s_c__Store__c WHERE {where} LIMIT 1",
    )
    if not rows:
        raise RuntimeError(f"No store in org {org!r} matching {ref!r}")
    store = rows[0]
    tax = sf_query(
        org,
        f"SELECT Id FROM s_c__Taxonomy__c WHERE s_c__Store_Id__c = '{store['Id']}' LIMIT 1",
    )
    store['_taxonomy_id'] = tax[0]['Id'] if tax else None
    return store


def get_or_create(org, sobject, match, create, dry_run):
    """Query-then-create idempotency primitive. Returns (id, created_bool).

    `match` is the WHERE (the natural/prefixed key); `create` is the full field
    set for a new record. In dry-run, returns a deterministic 'DRY_<key>'
    sentinel so downstream FK wiring still resolves.
    """
    # A dry-run FK in the match (e.g. a parent created this same dry run) can't be
    # queried — short-circuit to a fresh sentinel.
    if any(str(v).startswith('DRY_') for v in match.values()):
        return 'DRY_' + slugify('-'.join(str(v) for v in match.values()))[:40], True
    where = ' AND '.join(f"{k} = '{_soql_escape(v)}'" for k, v in match.items())
    existing = sf_query(org, f"SELECT Id FROM {sobject} WHERE {where} LIMIT 1")
    if existing:
        return existing[0]['Id'], False
    if dry_run:
        return 'DRY_' + slugify('-'.join(str(v) for v in match.values()))[:40], True
    return create_record(org, sobject, create), True


def ensure_junction(org, sobject, left_field, left_id, right_field, right_id,
                    extra=None, dry_run=False):
    """Idempotent junction upsert keyed on (left, right). Omits Name on POST.

    Returns (id, created_bool). Skips (returns a sentinel) if either endpoint is
    a dry-run sentinel.
    """
    if str(left_id).startswith('DRY_') or str(right_id).startswith('DRY_'):
        return 'DRY_junction', True
    existing = sf_query(
        org,
        f"SELECT Id FROM {sobject} "
        f"WHERE {left_field} = '{left_id}' AND {right_field} = '{right_id}' LIMIT 1",
    )
    if existing:
        return existing[0]['Id'], False
    if dry_run:
        return 'DRY_junction', True
    data = {left_field: left_id, right_field: right_id}
    if extra:
        data.update(extra)
    return create_record(org, sobject, data), True


def _strip_nulls(o):
    """Tooling API rejects null complex fields when a Metadata blob is sent back."""
    if isinstance(o, dict):
        return {k: _strip_nulls(v) for k, v in o.items() if v is not None}
    if isinstance(o, list):
        return [_strip_nulls(v) for v in o]
    return o


def _field_parts(field):
    """'s_c__Template__c' -> ('s_c', 'Template'); 'Foo__c' -> (None, 'Foo')."""
    body = field[:-3] if field.endswith('__c') else field
    if '__' in body:
        ns, dev = body.split('__', 1)
        return ns, dev
    return None, body


def picklist_values(org, sobject, field):
    """Current valid values of a picklist field (from describe)."""
    desc = _sf_rest(org, 'GET', f'{API}/sobjects/{sobject}/describe')
    fld = next(f for f in desc['fields'] if f['name'] == field)
    return {v['value'] for v in fld.get('picklistValues', [])}


def provision_picklist_values(org, sobject, field, values, dry_run):
    """Add missing values to a restricted picklist via the Tooling API.

    Generalized from provision-content-templates.py. Subscriber orgs can extend
    a managed field's local value set. Idempotent — present values are skipped.
    Returns the sorted list of values that were missing (and added, when live).
    """
    have = picklist_values(org, sobject, field)
    missing = sorted(set(values) - have)
    if not missing or dry_run:
        return missing

    ns, dev = _field_parts(field)
    q_ns = f"AND NamespacePrefix='{ns}'" if ns else "AND NamespacePrefix=null"
    ent_soql = f"SELECT DurableId FROM EntityDefinition WHERE QualifiedApiName='{sobject}'"
    ent = _sf_rest(org, 'GET', f"{TOOLING}/query?q={quote(ent_soql)}")['records']
    durable = ent[0]['DurableId']
    fid = None
    cf_soql = f"SELECT Id, TableEnumOrId FROM CustomField WHERE DeveloperName='{dev}' {q_ns}"
    cf = _sf_rest(org, 'GET', f"{TOOLING}/query?q={quote(cf_soql)}")['records']
    for r in cf:
        if r['TableEnumOrId'].startswith(durable):
            fid = r['Id']
            break
    if not fid:
        raise RuntimeError(f"{field} CustomField not found on {sobject} in {org}")

    rec = _sf_rest(org, 'GET', f'{TOOLING}/sobjects/CustomField/{fid}')
    meta = _strip_nulls(rec['Metadata'])
    vs = meta['valueSet']['valueSetDefinition']['value']
    names = {v['valueName'] for v in vs}
    for m in missing:
        if m not in names:
            vs.append({'valueName': m, 'label': m, 'default': False})
    _sf_rest(org, 'PATCH', f'{TOOLING}/sobjects/CustomField/{fid}', {'Metadata': meta})
    return missing

#!/usr/bin/env python3
"""Import a crawled website into a StoreConnect store — new, or as a subdirectory.

Reads a staged `site.json` (see ../SITE_SCHEMA.md) and idempotently creates the
site's catalog + content into an EXISTING store under a URL `prefix`
(`/{prefix}/...`), reusing the store's taxonomy, pricebook, theme, and menus. This
is PLAYBOOK.md target C (existing store, subpath); target B (existing store, root)
is the same with an empty-ish prefix, and target A (new store) is out of scope for
this script — use the new-store flow in PLAYBOOK §2.

Design (see ../PLAYBOOK.md §0 and ../StoreConnect Schema.dbml considerations):
  * `s_c__Path__c` is a single per-level segment; the tree drives structure. We
    create ONE `{prefix}` root (category / landing page / article-category) and
    nest everything beneath it, so only that root competes in the top-level
    unique namespace — collision-safe.
  * Flat org-wide-unique keys ARE prefixed: Product ProductCode/Slug, page/article
    Slug, Media / Content_Block / Menu_Item identifiers (`keyed()`).
  * Idempotent (query-then-create). Dry-run by default; `--execute` writes.
    `--go-live` makes it visible (flips Available_On/Published, adds a menu item,
    bumps Cache_Version). Everything is prefix-identifiable for `--rollback`.

Usage:
    python3 scripts/import_site.py --site examples/site.example.json           # dry run
    python3 scripts/import_site.py --site site.json --execute                  # write, hidden
    python3 scripts/import_site.py --site site.json --execute --go-live        # write + publish
    python3 scripts/import_site.py --site site.json --only catalog             # one phase
    python3 scripts/import_site.py --site site.json --rollback --execute       # remove import
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from lib import (  # noqa: E402
    sf_query, slugify, create_record, update_record, delete_record,
    resolve_store, get_or_create, ensure_junction, head_verify,
    provision_picklist_values, keyed, norm_prefix, marker, _soql_escape,
)

REPO_ROOT = Path(__file__).parent.parent
PAST_DATE = '2020-01-01T00:00:00Z'   # go-live Available_On / Publish_On
DEFAULT_HOLD = '2999-01-01T00:00:00Z'  # pre-go-live hold (future = hidden)

PHASES = ['namespace', 'media', 'categories', 'catalog', 'traits',
          'articles', 'content', 'pages', 'routes', 'theme', 'menu']

# entry type (build_sitemap.py) -> legacy site.json bucket / ctx['maps'] key.
# Same names, kept as two constants because a future type could map differently.
TYPE_TO_BUCKET = {'category': 'categories', 'product': 'products', 'page': 'pages',
                   'article': 'articles', 'article_category': 'article_categories',
                   'content_block': 'content_blocks'}
TYPE_TO_MAP = {'category': 'category', 'product': 'product', 'page': 'page',
               'article': 'article', 'article_category': 'article_category',
               'content_block': 'content_block'}


# ── site.json / sitemap.json load + validate ────────────────────────────────

def load_site(path):
    p = Path(path)
    if not p.exists():
        sys.exit(f"site file not found: {path}")
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError as e:
        sys.exit(f"site file is not valid JSON: {e}")


def normalize_sitemap(site):
    """Bucket build_sitemap.py's flat `entries[]` into the legacy per-type arrays
    the phase functions expect (categories/products/pages/articles/...). Entries
    keep object identity, so status/record_id written during import are the same
    dicts as `site['entries']` — no separate propagation step needed. A `site.json`
    with no `entries` key (the original hand-built format) passes through unchanged.
    """
    entries = site.get('entries')
    if not entries:
        return site
    # the bucket arrays below are DERIVED from entries[] and get persisted back into
    # the file (phases read/write them by reference) — clear them first so reloading
    # an already-imported sitemap doesn't re-append entries on top of themselves.
    for bucket in set(TYPE_TO_BUCKET.values()):
        site[bucket] = []
    for e in entries:
        bucket = TYPE_TO_BUCKET.get(e.get('type'))
        if not bucket:
            continue
        if e['type'] == 'product':
            e.setdefault('code', e['key'])
            e.setdefault('slug', e['key'])
            e.setdefault('name', e.get('title') or e['key'])
        elif e['type'] in ('page', 'article'):
            e.setdefault('slug', e['key'])
            e.setdefault('title', e.get('title') or e['key'])
            # without this, phase_pages/phase_articles leave body_markdown unset and
            # every imported page/article renders as a bare title banner with no
            # content at all — the crawl's meta description is thin, but it's the
            # only body content build_sitemap.py currently captures.
            if not e.get('body_markdown') and e.get('description'):
                e['body_markdown'] = e['description']
        elif e['type'] in ('category', 'article_category'):
            e.setdefault('name', e.get('title') or e['key'])
        site.setdefault(bucket, []).append(e)
    return site


def check_decisions(site, dry):
    """Refuse --execute while any build_sitemap.py decision is unresolved."""
    if dry:
        return
    unresolved = [d for d in site.get('decisions', []) if not d.get('resolved')]
    if unresolved:
        print("\nUNRESOLVED DECISIONS — edit the site file, set decisions[].resolved, "
              "then re-run --execute:")
        for d in unresolved:
            print(f"  [{d['id']}] {d['question']}")
            print(f"      recommendation: {d['recommendation']}")
        sys.exit(1)


def _mark_namespace(ctx, name, record_id, dry):
    """Persist the once-per-import namespace records (root category / landing page /
    article root) into the site file, same reason as _mark() — these have no
    `entries[]` counterpart so prepopulate_maps() needs its own place to read them
    from on a `--from`-past-`namespace` resume."""
    if not dry:
        ctx['site'].setdefault('_namespace', {})[name] = record_id


def prepopulate_maps(ctx):
    """Resume support: entries/media/namespace records already marked 'imported'
    (from a prior run) seed ctx['maps'] up front, so a `--from`/`--only` resume
    doesn't start with empty maps (see the website-import handoff notes on the
    `--from` resume gap).
    """
    for name, rid in ctx['site'].get('_namespace', {}).items():
        ctx['maps'][name] = rid
    for e in ctx['site'].get('entries', []):
        m = TYPE_TO_MAP.get(e.get('type'))
        if m and e.get('status') == 'imported' and e.get('record_id'):
            ctx['maps'][m][e['key']] = e['record_id']
    for m in ctx['site'].get('media', []):
        if m.get('status') == 'imported' and m.get('record_id'):
            ctx['maps']['media'][m['key']] = m['record_id']


def _mark(item, record_id, dry):
    """Write import progress back onto a sitemap entry (no-op for legacy site.json
    items, which never have a 'status' key)."""
    if not dry and 'status' in item:
        item['status'] = 'imported'
        item['record_id'] = record_id


def _keys(items, field='key'):
    return {it[field] for it in items if it.get(field)}


def validate(ctx):
    """Fail fast on currency mismatch and dangling key references."""
    site, store = ctx['site'], ctx['store']
    problems = []

    want = site.get('currency')
    have = store.get('s_c__Currency__c')
    if want and have and want != have and site.get('products'):
        problems.append(f"currency mismatch: site.json={want!r} but store={have!r} "
                        f"(products attach to the store's pricebook — must match)")

    cat_keys = _keys(site.get('categories', []))
    media_keys = _keys(site.get('media', []))
    prod_keys = _keys(site.get('products', []))
    block_keys = _keys(site.get('content_blocks', []))
    artcat_keys = _keys(site.get('article_categories', []))
    page_keys = _keys(site.get('pages', []))
    art_keys = _keys(site.get('articles', []))

    def check(ref, pool, where):
        if ref and ref not in pool:
            problems.append(f"dangling reference: {where} -> {ref!r}")

    for c in site.get('categories', []):
        check(c.get('parent'), cat_keys, f"category {c.get('key')}.parent")
        check(c.get('hero'), media_keys, f"category {c.get('key')}.hero")
    for p in site.get('products', []):
        for ck in p.get('categories', []):
            check(ck, cat_keys, f"product {p.get('key')}.categories")
        check(p.get('primary_category'), cat_keys, f"product {p.get('key')}.primary_category")
        for mk in p.get('media', []):
            check(mk, media_keys, f"product {p.get('key')}.media")
        check(p.get('hero'), media_keys, f"product {p.get('key')}.hero")
    for a in site.get('articles', []):
        for ck in a.get('categories', []):
            check(ck, artcat_keys, f"article {a.get('key')}.categories")
        check(a.get('hero'), media_keys, f"article {a.get('key')}.hero")
    for ac in site.get('article_categories', []):
        check(ac.get('parent'), artcat_keys, f"article_category {ac.get('key')}.parent")
    for b in site.get('content_blocks', []):
        check(b.get('image'), media_keys, f"content_block {b.get('key')}.image")
        for pk in b.get('featured_products', []):
            check(pk, prod_keys, f"content_block {b.get('key')}.featured_products")
        for ck in b.get('featured_categories', []):
            check(ck, cat_keys, f"content_block {b.get('key')}.featured_categories")
    for pg in site.get('pages', []):
        check(pg.get('parent'), page_keys, f"page {pg.get('key')}.parent")
        for bk in pg.get('blocks', []):
            check(bk, block_keys, f"page {pg.get('key')}.blocks")
    for r in site.get('redirects', []):
        check(r.get('to_key'), page_keys | cat_keys | art_keys, f"redirect {r.get('from')}.to_key")
    tgt = (site.get('menu') or {}).get('target') or {}
    if tgt.get('key'):
        check(tgt['key'], page_keys | cat_keys, "menu.target.key")
    for bk in (site.get('home') or {}).get('blocks', []):
        check(bk, block_keys, "home.blocks")
    for bk in (site.get('chrome') or {}).get('header_blocks', []):
        check(bk, block_keys, "chrome.header_blocks")

    if problems:
        print("\nVALIDATION FAILED:")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)


def preflight(ctx):
    """Warn if the prefix root already collides with non-import content."""
    org, store, prefix = ctx['org'], ctx['store'], ctx['prefix']
    tax = store['_taxonomy_id']
    hits = []
    if tax:
        rows = sf_query(org, "SELECT Name FROM s_c__Product_Category__c "
                        f"WHERE s_c__Taxonomy_Id__c = '{tax}' AND s_c__Path__c = '{prefix}'")
        for r in rows:
            if not r['Name'].startswith(f'{prefix} -'):
                hits.append(f"category Path={prefix!r} already exists (Name={r['Name']!r})")
    rows = sf_query(org, "SELECT s_c__Slug__c FROM s_c__Page__c "
                    f"WHERE s_c__Store_Id__c = '{store['Id']}' AND s_c__Path__c = '{prefix}' "
                    f"AND s_c__Slug__c != '{prefix}-home'")
    for r in rows:
        hits.append(f"page Path={prefix!r} already exists (Slug={r['s_c__Slug__c']!r})")
    for h in hits:
        print(f"  ! preflight: {h}")
    return hits


# ── phases ─────────────────────────────────────────────────────────────────

def _n(ctx, key, created):
    ctx['counts'][key] = ctx['counts'].get(key, [0, 0])
    ctx['counts'][key][0 if created else 1] += 1


def phase_namespace(ctx):
    org, store, prefix, dry = ctx['org'], ctx['store'], ctx['prefix'], ctx['dry_run']
    tax = store['_taxonomy_id']
    if not tax:
        sys.exit(f"store {store['Id']} has no taxonomy — cannot import categories")
    rid, created = get_or_create(
        org, 's_c__Product_Category__c',
        {'s_c__Taxonomy_Id__c': tax, 's_c__Path__c': prefix},
        {'Name': f'{prefix} - (root)', 's_c__Display_Name__c': ctx['site'].get('label', prefix),
         's_c__Path__c': prefix, 's_c__Taxonomy_Id__c': tax}, dry)
    ctx['maps']['root_category'] = rid
    _n(ctx, 'root_category', created)
    _mark_namespace(ctx, 'root_category', rid, dry)

    pid, created = get_or_create(
        org, 's_c__Page__c',
        {'s_c__Store_Id__c': store['Id'], 's_c__Slug__c': f'{prefix}-home'},
        {'Name': f'{prefix} - Home', 's_c__Title__c': ctx['site'].get('label', prefix),
         's_c__Slug__c': f'{prefix}-home', 's_c__Path__c': prefix,
         's_c__Store_Id__c': store['Id']}, dry)
    ctx['maps']['landing_page'] = pid
    _n(ctx, 'landing_page', created)
    _mark_namespace(ctx, 'landing_page', pid, dry)

    if ctx['site'].get('article_categories'):
        aid, created = get_or_create(
            org, 's_c__Article_Category__c',
            {'s_c__Store_Id__c': store['Id'], 's_c__Path__c': prefix},
            {'Name': f'{prefix} - (articles root)', 's_c__Display_Name__c': prefix,
             's_c__Path__c': prefix, 's_c__Store_Id__c': store['Id']}, dry)
        ctx['maps']['article_root'] = aid
        _n(ctx, 'article_root', created)
        _mark_namespace(ctx, 'article_root', aid, dry)


def phase_media(ctx):
    org, prefix, dry = ctx['org'], ctx['prefix'], ctx['dry_run']
    for m in ctx['site'].get('media', []):
        if ctx['maps']['media'].get(m['key']):
            continue  # already resolved (prepopulated from a prior run, or this run)
        url = m.get('url')
        if not dry and not head_verify(url):
            print(f"  ! media {m['key']}: URL did not resolve, skipping ({url})")
            continue
        ident = keyed(m['key'], prefix)
        mid, created = get_or_create(
            org, 's_c__Media__c', {'s_c__Identifier__c': ident},
            {'Name': m.get('name', m['key'])[:80], 's_c__File_Type__c': 'image',
             's_c__Import_Url__c': url, 's_c__Identifier__c': ident,
             's_c__Alt_Text__c': m.get('alt')}, dry)
        ctx['maps']['media'][m['key']] = mid
        _n(ctx, 'media', created)
        _mark(m, mid, dry)


def phase_categories(ctx):
    org, store, prefix, dry = ctx['org'], ctx['store'], ctx['prefix'], ctx['dry_run']
    tax = store['_taxonomy_id']
    media = ctx['maps']['media']
    for c in ctx['site'].get('categories', []):
        name = f"{prefix} - {c['name']}"
        create = {'Name': name[:80], 's_c__Display_Name__c': c['name'],
                  's_c__Path__c': c['path'], 's_c__Taxonomy_Id__c': tax}
        if c.get('description'):
            create['s_c__Introduction_Markdown__c'] = c['description']
        if c.get('position') is not None:
            create['s_c__Position__c'] = c['position']
        if c.get('hero') and media.get(c['hero']) and not str(media[c['hero']]).startswith('DRY_'):
            create['s_c__Media_Id__c'] = media[c['hero']]
        cid, created = get_or_create(
            org, 's_c__Product_Category__c',
            {'s_c__Taxonomy_Id__c': tax, 'Name': name}, create, dry)
        ctx['maps']['category'][c['key']] = cid
        _n(ctx, 'category', created)
        _mark(c, cid, dry)
    # hierarchy: parent -> child (roots attach to the {prefix} root category)
    root = ctx['maps']['root_category']
    for c in ctx['site'].get('categories', []):
        child = ctx['maps']['category'][c['key']]
        parent = ctx['maps']['category'].get(c['parent']) if c.get('parent') else root
        extra = {'s_c__Position__c': c['position']} if c.get('position') is not None else None
        _, created = ensure_junction(
            org, 's_c__Product_Category_Hierarchy__c',
            's_c__Parent_Id__c', parent, 's_c__Child_Id__c', child, extra, dry)
        _n(ctx, 'cat_edge', created)


def phase_catalog(ctx):
    org, store, prefix, dry = ctx['org'], ctx['store'], ctx['prefix'], ctx['dry_run']
    pb = store['s_c__Pricebook_Id__c']
    hold = ctx['hold_until']
    media, cats = ctx['maps']['media'], ctx['maps']['category']
    for p in ctx['site'].get('products', []):
        code = keyed(p['code'], prefix)
        slug = keyed(p.get('slug', slugify(p['name'])), prefix)
        ptype = p.get('purchase_type', 'buy')
        create = {'Name': p['name'][:255], 'ProductCode': code, 's_c__Slug__c': slug,
                  'IsActive': True, 's_c__Is_Master__c': True,
                  's_c__Display_Name__c': p['name'][:255],
                  's_c__Available_On__c': p.get('available_on') or hold,
                  's_c__Charge_Subscription__c': (ptype != 'buy'),
                  's_c__Purchase_Type__c': ptype}
        if p.get('description'):
            create['s_c__Summary_Markdown__c'] = p['description']
        pid, created = get_or_create(org, 'Product2', {'ProductCode': code}, create, dry)
        ctx['maps']['product'][p['key']] = pid
        _n(ctx, 'product', created)
        _mark(p, pid, dry)

        # PricebookEntry on the store's pricebook
        prices = p.get('prices') or ([{'price': p['price']}] if p.get('price') is not None else [])
        for pr in prices:
            pbe_create = {'Pricebook2Id': pb, 'Product2Id': pid,
                          'UnitPrice': pr['price'], 'IsActive': True}
            if pr.get('buy_button_text'):
                pbe_create['s_c__Buy_It_Now_Text__c'] = pr['buy_button_text'][:128]
                pbe_create['s_c__Add_To_Cart_Text__c'] = pr['buy_button_text'][:128]
            if not (dry and str(pid).startswith('DRY_')):
                _, c2 = get_or_create(
                    org, 'PricebookEntry',
                    {'Pricebook2Id': pb, 'Product2Id': pid}, pbe_create, dry)
                _n(ctx, 'pbe', c2)

        # category links. A product with NO category link is invisible on the
        # storefront — its product page 404s and it never appears in listings or
        # featured-products blocks, even with an active PBE and past Available_On
        # (confirmed live on sc-events). So if the product declares no categories,
        # fall back to linking it to the {prefix} root category to guarantee
        # visibility.
        prod_cats = [cats[ck] for ck in p.get('categories', []) if cats.get(ck)]
        if not prod_cats and ctx['maps'].get('root_category'):
            prod_cats = [ctx['maps']['root_category']]
            primary_cid = ctx['maps']['root_category']
        else:
            primary_cid = cats.get(p.get('primary_category'))
        for cid in prod_cats:
            extra = {'s_c__Active__c': True, 's_c__Primary__c': (cid == primary_cid)}
            _, c3 = ensure_junction(
                org, 's_c__Products_Product_Categories__c',
                's_c__Product_Id__c', pid, 's_c__Category_Id__c', cid, extra, dry)
            _n(ctx, 'prod_cat', c3)

        # product media
        for i, mk in enumerate(p.get('media', []), start=1):
            mid = media.get(mk)
            if not mid:
                continue
            pos = 1 if mk == p.get('hero') else i
            _, c4 = ensure_junction(
                org, 's_c__Product_Media__c',
                's_c__Product_Id__c', pid, 's_c__Media_Id__c', mid,
                {'s_c__Position__c': pos}, dry)
            _n(ctx, 'prod_media', c4)


def phase_traits(ctx):
    org, prefix, dry = ctx['org'], ctx['prefix'], ctx['dry_run']
    products = [p for p in ctx['site'].get('products', []) if p.get('traits')]
    if not products:
        return
    cat_id, created = get_or_create(
        org, 's_c__Trait_Category__c', {'Name': f'{prefix} Filters'},
        {'Name': f'{prefix} Filters', 's_c__Display_Name__c': 'Filters'}, dry)
    _n(ctx, 'trait_category', created)
    type_ids, val_ids = {}, {}
    for p in products:
        pid = ctx['maps']['product'].get(p['key'])
        for tname, tval in p['traits'].items():
            if tname not in type_ids:
                tid, c = get_or_create(
                    org, 's_c__Trait_Type__c',
                    {'s_c__Trait_Category_Id__c': cat_id, 'Name': f'{prefix} - {tname}'},
                    {'Name': f'{prefix} - {tname}'[:80], 's_c__Display_Name__c': tname,
                     's_c__Trait_Category_Id__c': cat_id, 's_c__Display_As_Filter__c': True,
                     's_c__Value_Type__c': 'Text'}, dry)
                type_ids[tname] = tid
                _n(ctx, 'trait_type', c)
            tid = type_ids[tname]
            vkey = (tname, str(tval))
            if vkey not in val_ids:
                vid, c = get_or_create(
                    org, 's_c__Trait_Value__c',
                    {'s_c__Trait_Type_Id__c': tid, 's_c__Text__c': str(tval)},
                    {'Name': str(tval)[:80], 's_c__Display_Name__c': str(tval),
                     's_c__Text__c': str(tval), 's_c__Trait_Type_Id__c': tid}, dry)
                val_ids[vkey] = vid
                _n(ctx, 'trait_value', c)
            vid = val_ids[vkey]
            if pid and not str(pid).startswith('DRY_'):
                _, c = get_or_create(
                    org, 's_c__Trait__c',
                    {'s_c__Product_Id__c': pid, 's_c__Trait_Value_Id__c': vid},
                    {'s_c__Display_Name__c': str(tval), 's_c__Product_Id__c': pid,
                     's_c__Trait_Category_Id__c': cat_id, 's_c__Trait_Type_Id__c': tid,
                     's_c__Trait_Value_Id__c': vid}, dry)
                _n(ctx, 'trait', c)


def phase_articles(ctx):
    org, store, prefix, dry = ctx['org'], ctx['store'], ctx['prefix'], ctx['dry_run']
    hold = ctx['hold_until']
    root = ctx['maps'].get('article_root')
    media = ctx['maps']['media']
    for ac in ctx['site'].get('article_categories', []):
        name = f"{prefix} - {ac['name']}"
        aid, created = get_or_create(
            org, 's_c__Article_Category__c',
            {'s_c__Store_Id__c': store['Id'], 'Name': name},
            {'Name': name[:80], 's_c__Display_Name__c': ac['name'],
             # prefixed flat, same reasoning as phase_pages — Path uniqueness is a
             # store-wide domain regardless of the category tree.
             's_c__Path__c': keyed(ac['path'], prefix), 's_c__Store_Id__c': store['Id']}, dry)
        ctx['maps']['article_category'][ac['key']] = aid
        _n(ctx, 'article_category', created)
        _mark(ac, aid, dry)
    # wire article-category tree (roots -> article_root)
    for ac in ctx['site'].get('article_categories', []):
        cid = ctx['maps']['article_category'][ac['key']]
        parent = ctx['maps']['article_category'].get(ac['parent']) if ac.get('parent') else root
        if parent and not str(cid).startswith('DRY_') and not str(parent).startswith('DRY_'):
            update_record(org, 's_c__Article_Category__c', cid, {'s_c__Parent_Category_Id__c': parent})

    for a in ctx['site'].get('articles', []):
        slug = keyed(a.get('slug', slugify(a['title'])), prefix)
        create = {'Name': a['title'][:80], 's_c__Title__c': a['title'][:255],
                  's_c__Slug__c': slug, 's_c__Path__c': a['path'],
                  's_c__Store_Id__c': store['Id'], 's_c__Published__c': False,
                  's_c__Publish_On__c': hold}
        if a.get('body_markdown'):
            create['s_c__Body_Markdown__c'] = a['body_markdown']
        if a.get('hero') and media.get(a['hero']) and not str(media[a['hero']]).startswith('DRY_'):
            create['s_c__Hero_Image_Id__c'] = media[a['hero']]
        aid, created = get_or_create(org, 's_c__Article__c', {'s_c__Slug__c': slug}, create, dry)
        ctx['maps']['article'][a['key']] = aid
        _n(ctx, 'article', created)
        _mark(a, aid, dry)
        for ck in a.get('categories', []):
            cid = ctx['maps']['article_category'].get(ck)
            if cid:
                _, c = ensure_junction(
                    org, 's_c__Articles_Article_Categories__c',
                    's_c__Article_Id__c', aid, 's_c__Category_Id__c', cid, None, dry)
                _n(ctx, 'article_cat_link', c)


def phase_content(ctx):
    org, prefix, dry = ctx['org'], ctx['prefix'], ctx['dry_run']
    blocks = ctx['site'].get('content_blocks', [])
    if not blocks:
        return
    templates = {b['template'] for b in blocks if b.get('template')}
    added = provision_picklist_values(org, 's_c__Content_Block__c', 's_c__Template__c', templates, dry)
    if added:
        print(f"  {'(would add)' if dry else 'added'} template picklist values: {added}")
    media, prods, cats = ctx['maps']['media'], ctx['maps']['product'], ctx['maps']['category']
    for b in blocks:
        ident = keyed(b.get('identifier', b['key']), prefix)
        create = {'Name': (b.get('title') or b['key'])[:80], 's_c__Identifier__c': ident,
                  's_c__Template__c': b['template']}
        if b.get('title'):
            create['s_c__Title__c'] = b['title'][:255]
        if b.get('content'):
            create['s_c__Content_Markdown__c'] = b['content']
        if b.get('image') and media.get(b['image']) and not str(media[b['image']]).startswith('DRY_'):
            create['s_c__Media_Id__c'] = media[b['image']]
        bid, created = get_or_create(
            org, 's_c__Content_Block__c', {'s_c__Identifier__c': ident}, create, dry)
        ctx['maps']['content_block'][b['key']] = bid
        _n(ctx, 'content_block', created)
        _mark(b, bid, dry)
        for i, pk in enumerate(b.get('featured_products', []), start=1):
            pid = prods.get(pk)
            if pid:
                _, c = ensure_junction(
                    org, 's_c__Content_Blocks_Products__c',
                    's_c__Content_Block_Id__c', bid, 's_c__Product_Id__c', pid,
                    {'s_c__Position__c': i}, dry)
                _n(ctx, 'feat_product', c)
        for i, ck in enumerate(b.get('featured_categories', []), start=1):
            cid = cats.get(ck)
            if cid:
                _, c = ensure_junction(
                    org, 's_c__Content_Blocks_Product_Categories__c',
                    's_c__Cntnt_Blk_Id__c', bid, 's_c__Category_Id__c', cid,
                    {'s_c__Position__c': i}, dry)
                _n(ctx, 'feat_category', c)


def _blocks_body(ctx, block_keys):
    """Liquid body that renders each named content block, in order (by identifier)."""
    prefix = ctx['prefix']
    return '\n\n'.join(
        "{{ all_content_blocks['%s'].render }}" % keyed(
            next((b.get('identifier', b['key']) for b in ctx['site'].get('content_blocks', [])
                  if b['key'] == bk), bk), prefix)
        for bk in block_keys)


def _wire_page_blocks(ctx, page_id, block_keys):
    """Create the Content_Blocks_Pages junctions that make a page render its blocks."""
    org, dry = ctx['org'], ctx['dry_run']
    blocks = ctx['maps']['content_block']
    for i, bk in enumerate(block_keys, start=1):
        bid = blocks.get(bk)
        if bid:
            _, c = ensure_junction(
                org, 's_c__Content_Blocks_Pages__c',
                's_c__Page_Id__c', page_id, 's_c__Content_Block_Id__c', bid,
                {'s_c__Position__c': i, 's_c__Usage_Type__c': 'content'}, dry)
            _n(ctx, 'page_block', c)


def phase_pages(ctx):
    org, store, prefix, dry = ctx['org'], ctx['store'], ctx['prefix'], ctx['dry_run']
    landing = ctx['maps']['landing_page']
    # site chrome: content blocks (e.g. a nav bar) rendered at the TOP of every
    # page's body. Because StoreConnect's shared store header/footer can't be
    # replaced per-subpath, this is how an import gives its pages a consistent
    # site nav. Pair it with CSS hiding the default `.SC-PageHeader` title banner
    # (see SITE_SCHEMA css note) + a re-added `## title` heading so pages lead with
    # the nav, not the host store's banner.
    chrome_blocks = (ctx['site'].get('chrome') or {}).get('header_blocks', [])
    for pg in ctx['site'].get('pages', []):
        slug = keyed(pg.get('slug', slugify(pg['title'])), prefix)
        parent = ctx['maps']['page'].get(pg['parent']) if pg.get('parent') else landing
        body = pg.get('body_markdown')
        if not body and pg.get('blocks'):
            body = _blocks_body(ctx, pg['blocks'])
        if chrome_blocks:
            body = f"{_blocks_body(ctx, chrome_blocks)}\n\n## {pg['title']}\n\n{body or ''}"
        # Path is prefixed flat (keyed(), like Slug) — empirically, s_c__Page__c
        # resolves by its OWN bare Path value; Parent_Id nesting under the {prefix}
        # root has NO effect on the resolved URL, so a bare (unprefixed) Path here
        # would collide with the destination store's root namespace instead of
        # being subpath-scoped. See PLAYBOOK.md §0 note on this.
        create = {'Name': pg['title'][:80], 's_c__Title__c': pg['title'][:255],
                  's_c__Slug__c': slug, 's_c__Path__c': keyed(pg['path'], prefix),
                  's_c__Store_Id__c': store['Id']}
        if parent and not str(parent).startswith('DRY_'):
            create['s_c__Parent_Id__c'] = parent
        if body:
            create['s_c__Body_Markdown__c'] = body
        pid, created = get_or_create(org, 's_c__Page__c', {'s_c__Slug__c': slug}, create, dry)
        ctx['maps']['page'][pg['key']] = pid
        _n(ctx, 'page', created)
        _mark(pg, pid, dry)
        _wire_page_blocks(ctx, pid, pg.get('blocks', []))

    # Home page: attach content blocks + optional body to the {prefix} landing page
    # (created in phase_namespace, so it's not one of the `pages[]` entries). This is
    # how a site's actual homepage layout gets built — every site has one.
    home = ctx['site'].get('home') or {}
    home_blocks = home.get('blocks', [])
    if (home_blocks or home.get('body_markdown')) and not str(landing).startswith('DRY_'):
        body = home.get('body_markdown') or _blocks_body(ctx, home_blocks)
        if body:
            update_record(org, 's_c__Page__c', landing, {'s_c__Body_Markdown__c': body})
        _wire_page_blocks(ctx, landing, home_blocks)


def _storefront_path(ctx, key):
    """Resolve a to_key to its `/{prefix}/<path>` storefront URL (best-effort)."""
    prefix, site = ctx['prefix'], ctx['site']
    for pg in site.get('pages', []):
        if pg['key'] == key:
            return f"/{prefix}/{pg['path']}"
    for c in site.get('categories', []):
        if c['key'] == key:
            return f"/{prefix}/{c['path']}"
    for a in site.get('articles', []):
        if a['key'] == key:
            return f"/{prefix}/{a['path']}"
    return None


def phase_routes(ctx):
    org, store, dry = ctx['org'], ctx['store'], ctx['dry_run']
    for r in ctx['site'].get('redirects', []):
        frm = r['from'] if r['from'].startswith('/') else '/' + r['from']
        to = r.get('to_path') or _storefront_path(ctx, r.get('to_key'))
        if not to:
            print(f"  ! redirect {frm}: unresolved target, skipping")
            continue
        create = {'s_c__From__c': frm,
                  's_c__To__c': to, 's_c__Status_Code__c': str(r.get('status_code', '301')),
                  's_c__Store_Id__c': store['Id']}
        if r.get('sobject_type'):
            create['s_c__sObject_Type__c'] = r['sobject_type']
        _, created = get_or_create(
            org, 's_c__Route_Mapping__c',
            {'s_c__Store_Id__c': store['Id'], 's_c__From__c': frm}, create, dry)
        _n(ctx, 'route', created)


def phase_theme(ctx):
    org, store, prefix, dry = ctx['org'], ctx['store'], ctx['prefix'], ctx['dry_run']
    css = ctx['site'].get('css')
    if not css:
        return
    begin, end = f"/* BEGIN {marker(prefix)} */", f"/* END {marker(prefix)} */"
    # Real isolation: StoreConnect wraps every page body in
    # `<article id="SC-page-{slug}">`, and all our records are slug-prefixed, so
    # every page in this import matches `[id^="SC-page-{prefix}"]` and nothing in
    # the rest of the (shared) store does. Wrap the author's CSS under that scope
    # via native CSS nesting so it CANNOT restyle the parent store. (Author CSS as
    # plain rule blocks / @media; top-level :root/@font-face don't nest — declare
    # brand variables on the scope selector or inline instead.)
    scope = f'[id^="SC-page-{prefix}"]'
    scoped = f"{begin}\n{scope} {{\n{css}\n}}\n{end}"
    current = store.get('s_c__Custom_Styles__c') or ''
    if begin in current and end in current:
        pre = current.split(begin)[0]
        post = current.split(end, 1)[1]
        new = pre + scoped + post
    else:
        new = (current + '\n\n' + scoped) if current else scoped
    if dry:
        print(f"  (dry) would write {len(new)} chars of Custom_Styles "
              f"(marker-wrapped, scoped under {scope})")
    else:
        update_record(org, 's_c__Store__c', store['Id'], {'s_c__Custom_Styles__c': new})
    _n(ctx, 'theme_css', True)


def phase_menu(ctx):
    """Add ONE nav item + go-live actions. Only runs its writes on --go-live."""
    org, store, prefix, dry = ctx['org'], ctx['store'], ctx['prefix'], ctx['dry_run']
    if not ctx['go_live']:
        print("  (skipped — pass --go-live to add nav + publish)")
        return
    menu = ctx['site'].get('menu') or {}
    attach = menu.get('attach_to', 'header')
    menu_field = 's_c__Header_Menu_Id__c' if attach == 'header' else 's_c__Footer_Menu_Id__c'
    menu_id = store.get(menu_field)
    if not menu_id and menu.get('label'):
        if ctx['create_menu']:
            if dry:
                print(f"  (dry) would create a {attach} menu for the store (none exists)")
                menu_id = f'DRY_menu_{attach}'
            else:
                menu_id = create_record(org, 's_c__Menu__c', {
                    'Name': f"{store['Name']} - {attach.title()}"[:80],
                    's_c__Identifier__c': attach, 's_c__Store_Id__c': store['Id']})
                update_record(org, 's_c__Store__c', store['Id'], {menu_field: menu_id})
                print(f"  created {attach} menu {menu_id} for the store (none existed)")
            _n(ctx, 'menu_created', True)
        else:
            print(f"  ! store has no {attach} menu — nav item NOT added "
                  f"(re-run with --create-menu to create one for this store)")
    if menu_id and menu.get('label'):
        tgt = menu.get('target') or {}
        ident = keyed('menu-' + slugify(menu['label']), prefix)
        create = {'Name': menu['label'][:80], 's_c__Display_Name__c': menu['label'],
                  's_c__Identifier__c': ident, 's_c__Menu_Id__c': menu_id}
        if tgt.get('type') == 'category':
            create['s_c__Product_Category_Id__c'] = ctx['maps']['category'].get(tgt.get('key'), ctx['maps']['root_category'])
        else:
            create['s_c__Page_Id__c'] = ctx['maps']['page'].get(tgt.get('key'), ctx['maps']['landing_page'])
        _, created = get_or_create(
            org, 's_c__Menu_Item__c',
            {'s_c__Menu_Id__c': menu_id, 's_c__Identifier__c': ident}, create, dry)
        _n(ctx, 'menu_item', created)

    # flip visibility
    for pid in ctx['maps']['product'].values():
        if not str(pid).startswith('DRY_'):
            update_record(org, 'Product2', pid, {'s_c__Available_On__c': PAST_DATE})
    for aid in ctx['maps']['article'].values():
        if not str(aid).startswith('DRY_'):
            update_record(org, 's_c__Article__c', aid, {'s_c__Published__c': True, 's_c__Publish_On__c': PAST_DATE})
    # bump cache
    cv = store.get('s_c__Cache_Version__c') or '0'
    try:
        nxt = str(int(cv) + 1)
    except (TypeError, ValueError):
        nxt = '1'
    update_record(org, 's_c__Store__c', store['Id'], {'s_c__Cache_Version__c': nxt})
    print(f"  go-live: products/articles published, Cache_Version -> {nxt}")


PHASE_FN = {
    'namespace': phase_namespace, 'media': phase_media, 'categories': phase_categories,
    'catalog': phase_catalog, 'traits': phase_traits, 'articles': phase_articles,
    'content': phase_content, 'pages': phase_pages, 'routes': phase_routes,
    'theme': phase_theme, 'menu': phase_menu,
}


# ── rollback ────────────────────────────────────────────────────────────────

def rollback(ctx):
    org, store, prefix, dry = ctx['org'], ctx['store'], ctx['prefix'], ctx['dry_run']
    tax = store['_taxonomy_id']
    print(f"[{'DRY RUN' if dry else 'LIVE'}] rollback prefix {prefix!r} from store {store['Id']}")
    like = f"{prefix}-%"

    def purge(sobject, where, label):
        rows = sf_query(org, f"SELECT Id FROM {sobject} WHERE {where}")
        print(f"  {label}: {len(rows)}")
        if not dry:
            for r in rows:
                delete_record(org, sobject, r['Id'])

    # menu items, routes, content blocks, media, products (+cascade children), pages, articles, categories
    for mid in [store.get('s_c__Header_Menu_Id__c'), store.get('s_c__Footer_Menu_Id__c')]:
        if mid:
            purge('s_c__Menu_Item__c', f"s_c__Menu_Id__c = '{mid}' AND s_c__Identifier__c LIKE '{like}'", 'menu items')
    purge('s_c__Route_Mapping__c', f"s_c__Store_Id__c = '{store['Id']}' AND s_c__To__c LIKE '/{prefix}/%'", 'routes')
    # Content_Block__c refuses deletion while its junction rows still reference it
    # (unlike Product2/Media, which cascade fine) — purge the junctions first.
    cb_ids = [r['Id'] for r in sf_query(org, f"SELECT Id FROM s_c__Content_Block__c WHERE s_c__Identifier__c LIKE '{like}'")]
    if cb_ids:
        id_list = "','".join(cb_ids)
        purge('s_c__Content_Blocks_Pages__c', f"s_c__Content_Block_Id__c IN ('{id_list}')", 'content block <-> page links')
        purge('s_c__Content_Blocks_Products__c', f"s_c__Content_Block_Id__c IN ('{id_list}')", 'content block <-> product links')
        purge('s_c__Content_Blocks_Product_Categories__c', f"s_c__Cntnt_Blk_Id__c IN ('{id_list}')", 'content block <-> category links')
    purge('s_c__Content_Block__c', f"s_c__Identifier__c LIKE '{like}'", 'content blocks')
    purge('Product2', f"ProductCode LIKE '{like}'", 'products')
    purge('s_c__Page__c', f"s_c__Store_Id__c = '{store['Id']}' AND s_c__Slug__c LIKE '{like}'", 'pages')
    # articles/categories reference Media via a direct hero-image lookup — must go
    # before Media__c itself, which otherwise refuses deletion while referenced.
    purge('s_c__Article__c', f"s_c__Store_Id__c = '{store['Id']}' AND s_c__Slug__c LIKE '{like}'", 'articles')
    purge('s_c__Article_Category__c', f"s_c__Store_Id__c = '{store['Id']}' AND Name LIKE '{prefix} - %'", 'article categories')
    if tax:
        cat_ids = [r['Id'] for r in sf_query(
            org, f"SELECT Id FROM s_c__Product_Category__c "
                 f"WHERE s_c__Taxonomy_Id__c = '{tax}' AND Name LIKE '{prefix} - %'")]
        if cat_ids:
            id_list = "','".join(cat_ids)
            purge('s_c__Product_Category_Hierarchy__c',
                  f"s_c__Parent_Id__c IN ('{id_list}') OR s_c__Child_Id__c IN ('{id_list}')",
                  'category hierarchy links')
            purge('s_c__Products_Product_Categories__c',
                  f"s_c__Category_Id__c IN ('{id_list}')", 'product <-> category links')
        purge('s_c__Product_Category__c', f"s_c__Taxonomy_Id__c = '{tax}' AND (Name LIKE '{prefix} - %')", 'categories')
    # media last — everything that can hold a direct hero-image lookup to it
    # (articles, categories) must be gone first, or the delete is refused.
    purge('s_c__Media__c', f"s_c__Identifier__c LIKE '{like}'", 'media')
    # strip marked CSS
    current = store.get('s_c__Custom_Styles__c') or ''
    begin, end = f"/* BEGIN {marker(prefix)} */", f"/* END {marker(prefix)} */"
    if begin in current and end in current and not dry:
        new = current.split(begin)[0] + current.split(end, 1)[1]
        update_record(org, 's_c__Store__c', store['Id'], {'s_c__Custom_Styles__c': new})
        print("  stripped scoped CSS block")
    print("Done." if not dry else "Dry run complete (nothing deleted).")


# ── state ────────────────────────────────────────────────────────────────────

def save_state(ctx):
    out = REPO_ROOT / 'orgs' / ctx['org'] / f"import-{ctx['prefix']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        'org': ctx['org'], 'store_id': ctx['store']['Id'], 'prefix': ctx['prefix'],
        'go_live': ctx['go_live'], 'maps': ctx['maps'], 'counts': ctx['counts'],
    }, indent=2))
    print(f"\nstate -> {out.relative_to(REPO_ROOT)}")


# ── main ─────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(description="Import a website into a StoreConnect store (subpath).")
    ap.add_argument('--site', required=True, help='path to site.json')
    ap.add_argument('--org', help='sf org alias (overrides site.store.org)')
    ap.add_argument('--store', help='store Id or Path (overrides site.store.id/path)')
    ap.add_argument('--prefix', help='URL prefix (overrides site.prefix)')
    ap.add_argument('--execute', action='store_true', help='write (default is dry-run)')
    ap.add_argument('--go-live', action='store_true', help='add nav + publish + bump cache')
    ap.add_argument('--create-menu', action='store_true',
                     help="create the store's header/footer menu if it doesn't have one "
                          "(only relevant with --go-live and site.json's menu.attach_to)")
    ap.add_argument('--only', help='run only this phase')
    ap.add_argument('--from', dest='from_phase', help='run from this phase onward')
    ap.add_argument('--rollback', action='store_true', help='remove a prior import (by prefix)')
    args = ap.parse_args()

    site = load_site(args.site)
    site = normalize_sitemap(site)
    org = args.org or (site.get('store') or {}).get('org')
    prefix = norm_prefix(args.prefix or site.get('prefix') or '')
    store_ref = args.store or (site.get('store') or {}).get('id') or (site.get('store') or {}).get('path')
    if not org or not store_ref or not prefix:
        sys.exit("need org, store (id/path), and prefix (via flags or site.json)")

    if site.get('curated'):
        print("! this site file is a CURATED (non-exhaustive) crawl:")
        for note in site.get('curation_notes', []):
            print(f"    - {note}")

    dry = not args.execute
    store = resolve_store(org, store_ref)
    ctx = {
        'org': org, 'store': store, 'prefix': prefix, 'dry_run': dry,
        'go_live': args.go_live, 'create_menu': args.create_menu,
        'hold_until': site.get('hold_until', DEFAULT_HOLD),
        'site': site, 'counts': {},
        'maps': {'media': {}, 'category': {}, 'product': {}, 'content_block': {},
                 'page': {}, 'article': {}, 'article_category': {}},
    }
    prepopulate_maps(ctx)

    mode = 'DRY RUN' if dry else 'LIVE'
    print(f"[{mode}] website-import -> org={org} store={store['Name']!r} ({store['Id']}) "
          f"prefix=/{prefix}{'  +GO-LIVE' if args.go_live else ''}")

    if args.rollback:
        rollback(ctx)
        return

    check_decisions(site, dry)
    validate(ctx)
    preflight(ctx)

    phases = PHASES
    if args.only:
        phases = [args.only]
    elif args.from_phase:
        phases = PHASES[PHASES.index(args.from_phase):]

    def save_progress():
        if not dry and (site.get('entries') or site.get('media')):
            Path(args.site).write_text(json.dumps(site, indent=2))

    for name in phases:
        print(f"\n== {name} ==")
        try:
            PHASE_FN[name](ctx)
        finally:
            # write progress even if this phase raises, so a mid-run failure (e.g. a
            # bad record further down the list) doesn't lose everything already done —
            # a re-run resumes past what's already marked 'imported'.
            save_progress()

    print("\n── summary ──")
    for k, (created, existed) in sorted(ctx['counts'].items()):
        print(f"  {k:16} +{created} created, {existed} existed")
    if not dry:
        save_state(ctx)
        if site.get('entries') or site.get('media'):
            pending = sum(1 for e in site.get('entries', []) if e.get('status') != 'imported')
            pending += sum(1 for m in site.get('media', []) if m.get('status') != 'imported')
            print(f"progress -> {args.site} ({pending} entries still pending)")
    else:
        print("\n(dry run — nothing written; re-run with --execute)")


if __name__ == '__main__':
    main()

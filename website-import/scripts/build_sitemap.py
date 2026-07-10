#!/usr/bin/env python3
"""Crawl a source site's sitemap.xml into an exhaustive, resumable `sitemap.json`.

This is the FIRST step of a website-import — it replaces hand-building `site.json`
(see PLAYBOOK.md §1). It produces one file that is, in order:
  1. An exhaustive inventory of every URL the site's sitemap.xml declares.
  2. A companion media list (every image found per page).
  3. A gate: any judgment call the crawl can't make alone is written as an
     unresolved `decisions[]` entry — `import_site.py` refuses to `--execute`
     against a sitemap with unresolved decisions.
  4. The progress tracker: `import_site.py` writes `status`/`record_id` back onto
     each entry as it imports it, so re-running (or `--from`) resumes cleanly
     instead of silently no-oping (see the website-import handoff notes).

DEFAULT SCOPE IS EXHAUSTIVE — every URL in every sub-sitemap is included and
every page is detail-fetched. Anything less than that (`--limit`, `--exclude`,
`--no-fetch-details`) is a deliberate curation and is called out at the TOP of
both the stdout summary and the written JSON (`curated: true` + `curation_notes`)
so nobody mistakes a partial crawl for a full one.

Usage:
    python3 scripts/build_sitemap.py --url https://www.example.com \\
        --org <sf-org-alias> --store <store-id> --prefix mysite \\
        --label "My Site" --out sitemap-mysite.json
"""

import argparse
import html
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urljoin, urlparse

sys.path.insert(0, str(Path(__file__).parent))
from lib import slugify, norm_prefix  # noqa: E402

# sub-sitemap filename fragment -> entry type. First match wins. Unmatched
# sub-sitemaps still get crawled, classified 'page', and flagged as a decision.
TYPE_BY_SITEMAP = [
    ('store-products', 'product'),
    ('booking-services', 'page'),
    ('blog-posts', 'article'),
    ('blog-categories', 'article_category'),
    ('pages-sitemap', 'page'),
]

UA = 'Mozilla/5.0 (compatible; sc-theme-tools-sitemap-crawler/1.0)'


def curl(url, max_time=20):
    r = subprocess.run(
        ['curl', '-sL', '-A', UA, '--max-time', str(max_time), url],
        capture_output=True, text=True,
    )
    return r.stdout if r.returncode == 0 else ''


def fetch_sitemap_urls(base_url):
    """Return [(url, source_sitemap_filename), ...] from sitemap.xml (recursing sub-sitemaps)."""
    root = urljoin(base_url, '/sitemap.xml')
    body = curl(root)
    if not body:
        sys.exit(f"could not fetch {root}")
    locs = re.findall(r'<loc>([^<]+)</loc>', body)
    if not locs:
        sys.exit(f"{root} had no <loc> entries — not a sitemap index or urlset")

    # sitemap index (points at sub-sitemaps) vs a direct urlset (leaf URLs)
    sub_sitemaps = [loc for loc in locs if loc.rstrip('/').endswith('.xml')]
    out = []
    if sub_sitemaps:
        for sm in sub_sitemaps:
            fname = urlparse(sm).path.rsplit('/', 1)[-1]
            sub_body = curl(sm)
            for loc in re.findall(r'<loc>([^<]+)</loc>', sub_body):
                out.append((loc, fname))
    else:
        for loc in locs:
            out.append((loc, 'sitemap.xml'))
    # dedup, keep first source
    seen, deduped = set(), []
    for url, src in out:
        if url not in seen:
            seen.add(url)
            deduped.append((url, src))
    return deduped


def classify(source_filename):
    for frag, etype in TYPE_BY_SITEMAP:
        if frag in source_filename:
            return etype
    return 'page'


def key_from_url(url, base_url):
    path = urlparse(url).path.strip('/')
    if not path:
        return 'home'
    return slugify(path.rsplit('/', 1)[-1]) or slugify(path)


def path_from_url(url):
    path = urlparse(url).path.strip('/')
    return path.rsplit('/', 1)[-1] if path else ''


IMG_RE = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.I)
OG_IMAGE_RE = re.compile(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', re.I)
TITLE_RE = re.compile(r'<title>([^<]*)</title>', re.I)
DESC_RE = re.compile(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)["\']', re.I)
H1_RE = re.compile(r'<h1[^>]*>([^<]*)</h1>', re.I)


def fetch_detail(url, max_images=6):
    """Best-effort: title, description, first h1, and up to max_images image URLs."""
    body = curl(url)
    if not body:
        return {}
    title_m = TITLE_RE.search(body)
    desc_m = DESC_RE.search(body)
    h1_m = H1_RE.search(body)
    images = []
    og = OG_IMAGE_RE.search(body)
    if og:
        images.append(og.group(1))
    for m in IMG_RE.finditer(body):
        src = m.group(1)
        if src.startswith('data:') or src in images:
            continue
        images.append(src)
        if len(images) >= max_images:
            break
    return {
        'title': html.unescape(title_m.group(1)).strip() if title_m else None,
        'description': html.unescape(desc_m.group(1)).strip() if desc_m else None,
        'h1': html.unescape(h1_m.group(1)).strip() if h1_m else None,
        'images': [urljoin(url, i) for i in images],
    }


def build(args):
    curation_notes = []
    urls = fetch_sitemap_urls(args.url)
    total_found = len(urls)

    if args.exclude:
        excluded_types = set(args.exclude.split(','))
        before = len(urls)
        urls = [(u, s) for (u, s) in urls if classify(s) not in excluded_types]
        curation_notes.append(
            f"--exclude {args.exclude!r} dropped {before - len(urls)} of {before} URLs "
            f"found in the sitemap")

    if args.limit and len(urls) > args.limit:
        curation_notes.append(
            f"--limit {args.limit} truncated the crawl to {args.limit} of {len(urls)} URLs "
            f"found in the sitemap — this is NOT an exhaustive import")
        urls = urls[:args.limit]

    if not args.fetch_details:
        curation_notes.append(
            "--no-fetch-details: entries have no title/description/images from the live "
            "pages — only bare URL + type. A media list could not be built.")

    entries = []
    unknown_sitemaps = set()
    for url, src in urls:
        etype = classify(src)
        if not any(frag in src for frag, _ in TYPE_BY_SITEMAP) and src not in ('sitemap.xml',):
            unknown_sitemaps.add(src)
        entries.append({
            # type-prefixed: a book's product page, its own promo page, and its blog
            # category commonly reuse the same last URL segment (e.g. /shop/x, /x,
            # /chapters/categories/x) — without the type prefix those keys collide,
            # and since media[] keys off entry key regardless of type, colliding
            # entries silently share (mis-attribute) each other's images.
            'key': f"{etype}-{key_from_url(url, args.url)}",
            'type': etype,
            'source_url': url,
            'source_sitemap': src,
            'path': path_from_url(url),
            'status': 'pending',
        })

    if unknown_sitemaps:
        curation_notes.append(
            f"unrecognized sub-sitemap(s) {sorted(unknown_sitemaps)} — their URLs were "
            f"classified as 'page' by default; review before import")

    media = []
    if args.fetch_details:
        print(f"fetching page details for {len(entries)} URLs "
              f"({args.workers} concurrent, timeout {args.timeout}s each)...")
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(fetch_detail, e['source_url'], args.max_images): e
                       for e in entries}
            done = 0
            for fut in as_completed(futures):
                e = futures[fut]
                done += 1
                if done % 25 == 0 or done == len(entries):
                    print(f"  {done}/{len(entries)}")
                try:
                    detail = fut.result(timeout=args.timeout + 5)
                except Exception:
                    detail = {}
                title = detail.get('title') or detail.get('h1') or e['key']
                e['title'] = title
                e['name'] = title
                if detail.get('description'):
                    e['description'] = detail['description']
                media_keys = []
                for i, img_url in enumerate(detail.get('images', [])):
                    mkey = f"{e['key']}-img{i + 1}"
                    media.append({
                        'key': mkey, 'url': img_url, 'alt': title,
                        'source_key': e['key'], 'status': 'pending',
                    })
                    media_keys.append(mkey)
                if media_keys:
                    e['media'] = media_keys
                    e['hero'] = media_keys[0]

    counts = {}
    for e in entries:
        counts[e['type']] = counts.get(e['type'], 0) + 1

    decisions = [{
        'id': 'scope',
        'question': f"Crawl found {total_found} URLs across the site's sitemap.xml "
                    f"({', '.join(f'{v} {k}' for k, v in sorted(counts.items()))}). "
                    f"Import everything, or exclude some content types "
                    f"(e.g. blog posts/categories)?",
        'recommendation': 'import everything (default)',
        'resolved': None if not args.exclude else f"excluded: {args.exclude}",
    }]
    if any(e['type'] == 'product' for e in entries):
        decisions.append({
            'id': 'purchase_type',
            'question': "Default purchase_type for imported products — 'buy' (one-time) "
                        "or 'rent' (subscription)? Package default is subscription; "
                        "PLAYBOOK.md recommends 'buy' unless the site sells recurring "
                        "services.",
            'recommendation': 'buy',
            'resolved': None,
        })
    decisions.append({
        'id': 'target',
        'question': "Import target — B (existing store, at the root) or C (existing "
                    "store, under /{prefix})? See PLAYBOOK.md §0.",
        'recommendation': 'C (subpath) — collision-safe',
        'resolved': None,
    })

    out = {
        'source_url': args.url,
        'store': {'org': args.org, 'id': args.store},
        'prefix': norm_prefix(args.prefix),
        'label': args.label or args.prefix,
        'generated_from': 'build_sitemap.py crawl of sitemap.xml',
        'curated': bool(curation_notes),
        'curation_notes': curation_notes,
        'decisions': decisions,
        'entries': entries,
        'media': media,
    }
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--url', required=True, help='source site base URL, e.g. https://www.example.com')
    ap.add_argument('--org', required=True, help='destination sf org alias')
    ap.add_argument('--store', required=True, help='destination store Id or Path')
    ap.add_argument('--prefix', required=True, help='URL prefix for the import')
    ap.add_argument('--label', help='display label (defaults to prefix)')
    ap.add_argument('--out', help='output path (default sitemap-<prefix>.json)')
    ap.add_argument('--exclude', help='comma-separated entry types to drop (curation — flagged in output)')
    ap.add_argument('--limit', type=int, help='cap total URLs (curation — flagged in output)')
    ap.add_argument('--no-fetch-details', dest='fetch_details', action='store_false',
                     help='skip per-page detail fetch (fast but no title/description/media — curation)')
    ap.add_argument('--workers', type=int, default=8, help='concurrent detail fetches (default 8)')
    ap.add_argument('--timeout', type=int, default=15, help='per-page fetch timeout seconds (default 15)')
    ap.add_argument('--max-images', type=int, default=6, help='max images captured per page (default 6)')
    args = ap.parse_args()

    result = build(args)

    out_path = Path(args.out or f"sitemap-{result['prefix']}.json")
    out_path.write_text(json.dumps(result, indent=2))

    print(f"\n{'=' * 70}")
    if result['curated']:
        print("CURATED CRAWL — this is NOT exhaustive:")
        for note in result['curation_notes']:
            print(f"  ! {note}")
    else:
        print("EXHAUSTIVE CRAWL — every URL in sitemap.xml is included.")
    print(f"{'=' * 70}")
    counts = {}
    for e in result['entries']:
        counts[e['type']] = counts.get(e['type'], 0) + 1
    print(f"\n{len(result['entries'])} entries, {len(result['media'])} media URLs -> {out_path}")
    for t, c in sorted(counts.items()):
        print(f"  {t:18} {c}")
    print("\nDECISIONS NEEDED before --execute (edit the file, set decisions[].resolved):")
    for d in result['decisions']:
        status = d['resolved'] or 'UNRESOLVED'
        print(f"  [{d['id']}] {status}")
        print(f"      {d['question']}")
        print(f"      recommendation: {d['recommendation']}")


if __name__ == '__main__':
    main()

/**
 * Installs the StoreConnect storefront pieces of the agenda tool:
 *   - snippets/agenda_body                   (s_c__Theme_Template__c) - upsert by key
 *   - controllers/accounts/profiles/update   (s_c__Theme_Template__c) - upsert by key
 *                                              (favourites write-back controller hook)
 *   - pages/page dispatcher                  - inserts an agenda branch before {%- else -%}
 *   - s_c__Page__c slug=<pageSlug>           - created HIDDEN from nav (reachable at
 *                                              /pages/<slug>). Its Body_Markdown delegates to
 *                                              the snippet, because a Page record overrides the
 *                                              pages/<slug> theme template.
 *
 * Reads themeId, storeId, pageSlug and siteBaseUrl from agenda.config.json.
 * Backs up the current pages/page content before patching it.
 * Idempotent: re-running re-PATCHes existing templates and leaves an existing page untouched.
 *
 * Usage: node scripts/install-templates.js [orgAlias]
 */
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { API_VERSION, loadConfig, getOrg, makeRequest } = require('./lib/sf-rest');

const cfg = loadConfig();
const org = getOrg(cfg.orgAlias);

const THEME_ID = cfg.themeId;
const STORE_ID = cfg.storeId;
const PAGE_SLUG = cfg.pageSlug || 'agenda';
const SITE_BASE_URL = cfg.siteBaseUrl || '';

if (!THEME_ID || !STORE_ID) {
  console.error('agenda.config.json must set both "themeId" and "storeId".');
  console.error('Find them with:  sf data query -o <org> -q "SELECT Id, Name FROM s_c__Theme__c"');
  console.error('           and:  sf data query -o <org> -q "SELECT Id, Name FROM s_c__Store__c"');
  process.exit(1);
}

const SNIPPET_KEY = 'snippets/agenda_body';
const CONTROLLER_KEY = 'controllers/accounts/profiles/update';
const PAGE_DISPATCHER_KEY = 'pages/page';

const REPO_ROOT = path.join(__dirname, '..');
const SNIPPET_FILE = path.join(REPO_ROOT, 'theme-templates', 'snippets', 'agenda_body.liquid');
const CONTROLLER_FILE = path.join(REPO_ROOT, 'theme-templates', 'controllers', 'accounts', 'profiles', 'update.liquid');

async function upsertTemplate(key, contentFile) {
  const content = fs.readFileSync(contentFile, 'utf8');
  const q = `SELECT Id, s_c__sC_Id__c FROM s_c__Theme_Template__c WHERE s_c__Key__c = '${key}' AND s_c__Theme_Id__c = '${THEME_ID}' LIMIT 1`;
  const found = await makeRequest(org, 'GET', `/services/data/${API_VERSION}/query?q=` + encodeURIComponent(q));
  const existing = ((found.body && found.body.records) || [])[0];

  if (existing) {
    const patch = await makeRequest(org, 'PATCH',
      `/services/data/${API_VERSION}/sobjects/s_c__Theme_Template__c/${existing.Id}`,
      { s_c__Content__c: content });
    if (patch.status !== 204) throw new Error(`PATCH ${key} failed: ${JSON.stringify(patch.body)}`);
    console.log(`  updated  ${key.padEnd(38)} ${existing.Id}`);
    return { id: existing.Id, scId: existing.s_c__sC_Id__c };
  }

  const scId = crypto.randomUUID();
  const create = await makeRequest(org, 'POST',
    `/services/data/${API_VERSION}/sobjects/s_c__Theme_Template__c`, {
      s_c__Key__c: key,
      s_c__Theme_Id__c: THEME_ID,
      s_c__sC_Id__c: scId,
      s_c__Content__c: content
    });
  if (create.status !== 201) throw new Error(`POST ${key} failed: ${JSON.stringify(create.body)}`);
  console.log(`  created  ${key.padEnd(38)} ${create.body.id}`);
  return { id: create.body.id, scId };
}

async function patchDispatcher() {
  const q = `SELECT Id, s_c__Content__c FROM s_c__Theme_Template__c WHERE s_c__Key__c = '${PAGE_DISPATCHER_KEY}' AND s_c__Theme_Id__c = '${THEME_ID}' LIMIT 1`;
  const found = await makeRequest(org, 'GET', `/services/data/${API_VERSION}/query?q=` + encodeURIComponent(q));
  const existing = ((found.body && found.body.records) || [])[0];
  if (!existing) {
    console.log(`  SKIP     pages/page template not found - wire the agenda page via a Page record instead (see docs/INSTALL.md).`);
    return;
  }

  let content = existing.s_c__Content__c;

  const ts = new Date().toISOString().replace(/[:.]/g, '-');
  const backupPath = path.join(REPO_ROOT, 'scripts', `_backup_pages_page.${ts}.liquid`);
  fs.writeFileSync(backupPath, content);
  console.log(`  backup   pages/page -> ${path.relative(REPO_ROOT, backupPath)}`);

  if (content.includes(`'/pages/${PAGE_SLUG}'`)) {
    console.log(`  =        ${PAGE_DISPATCHER_KEY.padEnd(38)} ${existing.Id}  (agenda branch already present)`);
    return;
  }

  // Match the existing line-ending style so the inserted branch is consistent.
  const sep = content.includes('\r\r\n') ? '\r\r\n' : (content.includes('\r\n') ? '\r\n' : '\n');
  const branch =
    `{%- elsif current_request.path == '/pages/${PAGE_SLUG}' -%}${sep}` +
    `  {%- render "agenda_body" -%}${sep}`;

  const elseMarker = '{%- else -%}';
  const idx = content.indexOf(elseMarker);
  if (idx === -1) {
    console.log('  SKIP     could not find {%- else -%} marker in pages/page - wire via a Page record instead.');
    return;
  }
  content = content.slice(0, idx) + branch + content.slice(idx);

  const patch = await makeRequest(org, 'PATCH',
    `/services/data/${API_VERSION}/sobjects/s_c__Theme_Template__c/${existing.Id}`,
    { s_c__Content__c: content });
  if (patch.status !== 204) throw new Error(`PATCH dispatcher failed: ${JSON.stringify(patch.body)}`);
  console.log(`  updated  ${PAGE_DISPATCHER_KEY.padEnd(38)} ${existing.Id}  (agenda branch inserted)`);
}

async function upsertPage() {
  const q = `SELECT Id, s_c__Visible__c FROM s_c__Page__c WHERE s_c__Slug__c = '${PAGE_SLUG}' AND s_c__Store_Id__c = '${STORE_ID}' LIMIT 1`;
  const found = await makeRequest(org, 'GET', `/services/data/${API_VERSION}/query?q=` + encodeURIComponent(q));
  const existing = ((found.body && found.body.records) || [])[0];

  if (existing) {
    console.log(`  =        page slug=${PAGE_SLUG}  ${existing.Id}  (exists, untouched - Visible=${existing.s_c__Visible__c})`);
    return existing.Id;
  }

  // Reachable at /pages/<slug> but hidden from nav until sessions are published.
  const create = await makeRequest(org, 'POST', `/services/data/${API_VERSION}/sobjects/s_c__Page__c`, {
    Name: 'Agenda',
    s_c__Slug__c: PAGE_SLUG,
    s_c__Path__c: `pages/${PAGE_SLUG}`,
    s_c__Title__c: 'Agenda',
    s_c__Store_Id__c: STORE_ID,
    s_c__Visible__c: false,
    s_c__Hide__c: true,
    s_c__Require_Login__c: false,
    s_c__Body_Markdown__c: '{%- render "agenda_body" -%}'
  });
  if (create.status !== 201) throw new Error(`POST page failed: ${JSON.stringify(create.body)}`);
  console.log(`  created  page slug=${PAGE_SLUG}  ${create.body.id}  (HIDDEN from nav)`);
  return create.body.id;
}

(async () => {
  console.log(`Target org: ${cfg.orgAlias} (${org.instanceUrl})`);
  console.log(`Theme:      ${THEME_ID}`);
  console.log(`Store:      ${STORE_ID}\n`);

  const snippet = await upsertTemplate(SNIPPET_KEY, SNIPPET_FILE);
  const controller = await upsertTemplate(CONTROLLER_KEY, CONTROLLER_FILE);
  await patchDispatcher();
  const pageId = await upsertPage();

  console.log('\n--- Results ---');
  console.log(`snippets/agenda_body                    id=${snippet.id}`);
  console.log(`controllers/accounts/profiles/update    id=${controller.id}`);
  console.log(`s_c__Page__c ${PAGE_SLUG}                        id=${pageId}`);
  if (SITE_BASE_URL) {
    console.log(`\nReachable (hidden from nav) at: ${SITE_BASE_URL.replace(/\/$/, '')}/pages/${PAGE_SLUG}`);
  }
  console.log('When ready to publish, set the Page record Visible=true / Hide=false.');
})().catch(e => { console.error(e); process.exit(1); });

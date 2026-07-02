/**
 * Shared helpers for the install scripts:
 *   - loadConfig()  reads agenda.config.json from the repo root (falls back to CLI/env)
 *   - getOrg()      resolves an access token + instance URL for an org via the sf CLI
 *   - makeRequest() a thin promise wrapper around the Salesforce REST API
 *
 * No third-party dependencies - Node 18+ built-ins only.
 */
const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const https = require('https');

const API_VERSION = 'v66.0';
const CONFIG_PATH = path.join(__dirname, '..', '..', 'agenda.config.json');

function loadConfig() {
  let cfg = {};
  if (fs.existsSync(CONFIG_PATH)) {
    try {
      cfg = JSON.parse(fs.readFileSync(CONFIG_PATH, 'utf8'));
    } catch (e) {
      throw new Error(`Could not parse agenda.config.json: ${e.message}`);
    }
  }
  // CLI arg (first non-flag) and env override the config file for orgAlias.
  const argAlias = process.argv.slice(2).find(a => !a.startsWith('--'));
  cfg.orgAlias = argAlias || process.env.SF_ORG_ALIAS || cfg.orgAlias;
  if (!cfg.orgAlias) {
    throw new Error(
      'No org alias. Set "orgAlias" in agenda.config.json, pass it as the first argument, ' +
      'or set SF_ORG_ALIAS. (Copy agenda.config.example.json to agenda.config.json to start.)'
    );
  }
  return cfg;
}

/**
 * Resolve an access token + instance URL for the given org alias.
 * The sf CLI redacts the accessToken in `sf org display` output (late-2025 security
 * change), so the token is fetched via the dedicated `org auth show-access-token`
 * command; instanceUrl is not redacted and is read from `org display`.
 */
function getOrg(orgAlias) {
  const accessToken = JSON.parse(
    execSync(`sf org auth show-access-token --target-org ${orgAlias} --no-prompt --json`).toString()
  ).result.accessToken;
  const instanceUrl = JSON.parse(
    execSync(`sf org display --target-org ${orgAlias} --json`).toString()
  ).result.instanceUrl;
  return { accessToken, instanceUrl };
}

function makeRequest(org, method, urlPath, body) {
  return new Promise((resolve, reject) => {
    const u = new URL(urlPath, org.instanceUrl);
    const bodyStr = body ? JSON.stringify(body) : undefined;
    const req = https.request({
      hostname: u.hostname,
      path: u.pathname + (u.search || ''),
      method,
      headers: {
        Authorization: 'Bearer ' + org.accessToken,
        'Content-Type': 'application/json',
        ...(bodyStr ? { 'Content-Length': Buffer.byteLength(bodyStr) } : {})
      }
    }, res => {
      let data = '';
      res.on('data', c => (data += c));
      res.on('end', () => {
        try { resolve({ status: res.statusCode, body: data ? JSON.parse(data) : null }); }
        catch { resolve({ status: res.statusCode, body: data }); }
      });
    });
    req.on('error', reject);
    if (bodyStr) req.write(bodyStr);
    req.end();
  });
}

/** Convenience: SOQL query returning the records array. */
async function query(org, soql) {
  const res = await makeRequest(org, 'GET',
    `/services/data/${API_VERSION}/query?q=` + encodeURIComponent(soql));
  return (res.body && res.body.records) || [];
}

module.exports = { API_VERSION, loadConfig, getOrg, makeRequest, query };

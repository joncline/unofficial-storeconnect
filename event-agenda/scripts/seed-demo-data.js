/**
 * Seeds a small, self-contained demo agenda so you can see the storefront page and
 * the LWC builder render real data immediately after install. OPTIONAL.
 *
 * Creates one active event, three locations, four speakers, several published sessions
 * across two days, and the speaker junctions - all by chaining the IDs it creates, so
 * there are no hardcoded record IDs. Safe to delete afterwards (see --wipe).
 *
 * Usage:
 *   node scripts/seed-demo-data.js [orgAlias]          # create demo data
 *   node scripts/seed-demo-data.js [orgAlias] --wipe   # delete demo data created by this script
 *
 * All datetimes are written in UTC (Salesforce stores datetimes in UTC).
 */
const { API_VERSION, loadConfig, getOrg, makeRequest } = require('./lib/sf-rest');

const WIPE = process.argv.includes('--wipe');
const cfg = loadConfig();
const org = getOrg(cfg.orgAlias);

// A marker so --wipe only removes rows this script created.
const TAG = '[demo-seed]';

async function create(sobject, values) {
  const res = await makeRequest(org, 'POST',
    `/services/data/${API_VERSION}/sobjects/${sobject}`, values);
  if (res.status !== 201) throw new Error(`create ${sobject} failed: ${JSON.stringify(res.body)}`);
  return res.body.id;
}

// Build a UTC datetime string N days from today at the given UTC hour.
function utcDateTime(dayOffset, hour, minute = 0) {
  const d = new Date();
  d.setUTCDate(d.getUTCDate() + dayOffset);
  d.setUTCHours(hour, minute, 0, 0);
  return d.toISOString();
}
function utcDate(dayOffset) {
  return utcDateTime(dayOffset, 0).slice(0, 10);
}

async function wipe() {
  console.log(`Wiping demo data tagged "${TAG}" in ${cfg.orgAlias}...`);
  // Delete children first, then parents.
  for (const obj of ['AgendaSessionSpeaker__c', 'AgendaSession__c', 'AgendaLocation__c', 'AgendaSpeaker__c', 'AgendaEvent__c']) {
    const field = obj === 'AgendaSessionSpeaker__c' ? 'Role__c'
      : obj === 'AgendaSpeaker__c' ? 'Bio__c'
      : 'Description__c';
    const rows = await makeRequest(org, 'GET', `/services/data/${API_VERSION}/query?q=` +
      encodeURIComponent(`SELECT Id FROM ${obj} WHERE ${field} LIKE '%${TAG}%'`));
    for (const r of (rows.body.records || [])) {
      await makeRequest(org, 'DELETE', `/services/data/${API_VERSION}/sobjects/${obj}/${r.Id}`);
    }
    console.log(`  deleted ${(rows.body.records || []).length} ${obj}`);
  }
  console.log('Done.');
}

async function seed() {
  console.log(`Seeding demo agenda in ${cfg.orgAlias}...\n`);

  const eventId = await create('AgendaEvent__c', {
    Name: 'Demo Conference 2026',
    Description__c: `A sample two-day conference. ${TAG}`,
    IsActive__c: true,
    StartDate__c: utcDate(1),
    EndDate__c: utcDate(2),
    Location__c: 'Sample Convention Centre',
    TimeZone__c: 'UTC'
  });
  console.log(`  event    ${eventId}`);

  const locMain = await create('AgendaLocation__c', {
    Name: 'Main Stage', AgendaEvent__c: eventId, SortOrder__c: 1, Capacity__c: 500,
    Description__c: `Plenary hall. ${TAG}`
  });
  const locWs1 = await create('AgendaLocation__c', {
    Name: 'Workshop Room 1', AgendaEvent__c: eventId, SortOrder__c: 2, Capacity__c: 60,
    Description__c: `Hands-on room. ${TAG}`
  });
  const locWs2 = await create('AgendaLocation__c', {
    Name: 'Workshop Room 2', AgendaEvent__c: eventId, SortOrder__c: 3, Capacity__c: 60,
    Description__c: `Hands-on room. ${TAG}`
  });
  console.log(`  3 locations`);

  const speakers = [];
  for (const s of [
    { Name: 'Alex Rivera', Title__c: 'Chief Technology Officer', Company__c: 'Northwind' },
    { Name: 'Priya Nair',  Title__c: 'Principal Engineer',       Company__c: 'Acme Cloud' },
    { Name: 'Sam Okoro',   Title__c: 'Head of Product',          Company__c: 'Bright Labs' },
    { Name: 'Mei Lin',     Title__c: 'Developer Advocate',       Company__c: 'Contoso' }
  ]) {
    speakers.push(await create('AgendaSpeaker__c', { ...s, Bio__c: `Demo speaker bio. ${TAG}` }));
  }
  console.log(`  4 speakers`);

  // (title, type, track, color, location, dayOffset, startHour, endHour)
  const sessionSpecs = [
    ['Opening Keynote', 'Keynote', null, null, null, 1, 9, 10, [0]],
    ['Scaling on the Platform', 'Breakout', 'Developer', '#3B82F6', locWs1, 1, 10, 11, [1]],
    ['Designing for Admins', 'Breakout', 'Admin', '#10B981', locWs2, 1, 10, 11, [2]],
    ['Security Deep Dive', 'Workshop', 'Security', '#EF4444', locWs1, 1, 11, 12, [1, 3]],
    ['Networking Lunch', 'Networking', null, null, null, 1, 12, 13, []],
    ['Day 2 Keynote', 'Keynote', null, null, null, 2, 9, 10, [2]],
    ['Automation Panel', 'Panel', 'Developer', '#3B82F6', locMain, 2, 10, 11, [0, 1]],
    ['Closing Remarks', 'Global', null, null, null, 2, 15, 16, [0]]
  ];

  let sessionCount = 0, junctionCount = 0;
  for (const [title, type, track, color, loc, day, sh, eh, speakerIdx] of sessionSpecs) {
    const sessionId = await create('AgendaSession__c', {
      Title__c: title,
      AgendaEvent__c: eventId,
      AgendaLocation__c: loc,
      SessionType__c: type,
      TrackName__c: track,
      TrackColor__c: color,
      Description__c: `Demo session description. ${TAG}`,
      IsPublished__c: true,
      StartDateTime__c: utcDateTime(day, sh),
      EndDateTime__c: utcDateTime(day, eh)
    });
    sessionCount++;
    let sort = 1;
    for (const idx of speakerIdx) {
      await create('AgendaSessionSpeaker__c', {
        AgendaSession__c: sessionId,
        AgendaSpeaker__c: speakers[idx],
        Role__c: sort === 1 ? 'Primary Speaker' : 'Co-Presenter',
        SortOrder__c: sort++
      });
      junctionCount++;
    }
  }
  console.log(`  ${sessionCount} sessions, ${junctionCount} speaker links`);
  console.log('\nDone. The active demo event is ready. Run with --wipe to remove it.');
}

(WIPE ? wipe() : seed()).catch(e => { console.error(e); process.exit(1); });

/**
 * Creates the StoreConnect Custom Data Mappings (s_c__Custom_Data_Mapping__c) that
 * expose the agenda objects/fields to the storefront Liquid `{% query %}` layer and
 * let the storefront persist favourites.
 *
 * Usage:
 *   node scripts/create-agenda-mappings.js [orgAlias] [--reset]
 *
 * orgAlias resolves from (in order): CLI arg, SF_ORG_ALIAS env, agenda.config.json.
 * --reset deletes existing agenda mappings before recreating them.
 */
const { API_VERSION, loadConfig, getOrg, makeRequest } = require('./lib/sf-rest');

const RESET = process.argv.includes('--reset');
const cfg = loadConfig();
const org = getOrg(cfg.orgAlias);

const MAPPINGS = [
  // AgendaEvent__c
  { obj: 'AgendaEvent__c', field: 'Id',                access: 'Read' },
  { obj: 'AgendaEvent__c', field: 'BannerImageUrl__c', access: 'Read' },
  { obj: 'AgendaEvent__c', field: 'Location__c',       access: 'Read' },
  { obj: 'AgendaEvent__c', field: 'StartDate__c',      access: 'Read' },
  { obj: 'AgendaEvent__c', field: 'EndDate__c',        access: 'Read' },
  { obj: 'AgendaEvent__c', field: 'StartTime__c',      access: 'Read' },
  { obj: 'AgendaEvent__c', field: 'EndTime__c',        access: 'Read' },
  { obj: 'AgendaEvent__c', field: 'TimeZone__c',       access: 'Read' },
  { obj: 'AgendaEvent__c', field: 'IsActive__c',       access: 'Read' },
  // AgendaSession__c
  { obj: 'AgendaSession__c', field: 'Id',               access: 'Read' },
  { obj: 'AgendaSession__c', field: 'Title__c',         access: 'Read' },
  { obj: 'AgendaSession__c', field: 'StartDateTime__c', access: 'Read' },
  { obj: 'AgendaSession__c', field: 'EndDateTime__c',   access: 'Read' },
  { obj: 'AgendaSession__c', field: 'SessionType__c',   access: 'Read' },
  { obj: 'AgendaSession__c', field: 'TrackName__c',     access: 'Read' },
  { obj: 'AgendaSession__c', field: 'TrackColor__c',    access: 'Read' },
  { obj: 'AgendaSession__c', field: 'Description__c',   access: 'Read' },
  { obj: 'AgendaSession__c', field: 'AgendaLocation__c',access: 'Read' },
  { obj: 'AgendaSession__c', field: 'AgendaEvent__c',   access: 'Read' },
  { obj: 'AgendaSession__c', field: 'Capacity__c',      access: 'Read' },
  { obj: 'AgendaSession__c', field: 'IsPublished__c',   access: 'Read' },
  { obj: 'AgendaSession__c', field: 'SlidesUrl__c',     access: 'Read' },
  { obj: 'AgendaSession__c', field: 'VideoUrl__c',      access: 'Read' },
  // AgendaSpeaker__c
  { obj: 'AgendaSpeaker__c', field: 'Id',              access: 'Read' },
  { obj: 'AgendaSpeaker__c', field: 'Name',            access: 'Read' },
  { obj: 'AgendaSpeaker__c', field: 'Title__c',        access: 'Read' },
  { obj: 'AgendaSpeaker__c', field: 'Company__c',      access: 'Read' },
  { obj: 'AgendaSpeaker__c', field: 'Bio__c',          access: 'Read' },
  { obj: 'AgendaSpeaker__c', field: 'PhotoUrl__c',     access: 'Read' },
  { obj: 'AgendaSpeaker__c', field: 'LinkedInUrl__c',  access: 'Read' },
  { obj: 'AgendaSpeaker__c', field: 'TwitterHandle__c',access: 'Read' },
  // AgendaLocation__c
  { obj: 'AgendaLocation__c', field: 'Id',                access: 'Read' },
  { obj: 'AgendaLocation__c', field: 'Name',              access: 'Read' },
  { obj: 'AgendaLocation__c', field: 'FloorOrBuilding__c', access: 'Read' },
  { obj: 'AgendaLocation__c', field: 'Capacity__c',        access: 'Read' },
  { obj: 'AgendaLocation__c', field: 'IsVirtual__c',       access: 'Read' },
  { obj: 'AgendaLocation__c', field: 'SortOrder__c',       access: 'Read' },
  { obj: 'AgendaLocation__c', field: 'StreamUrl__c',       access: 'Read' },
  // AgendaSessionSpeaker__c (junction)
  { obj: 'AgendaSessionSpeaker__c', field: 'AgendaSession__c', access: 'Read' },
  { obj: 'AgendaSessionSpeaker__c', field: 'AgendaSpeaker__c', access: 'Read' },
  { obj: 'AgendaSessionSpeaker__c', field: 'Role__c',          access: 'Read' },
  { obj: 'AgendaSessionSpeaker__c', field: 'SortOrder__c',     access: 'Read' },
  // AgendaFavorite__c (junction) - read_write so the storefront can create/delete favourites.
  // (The s_c__Access_Level__c restricted picklist has no `read_edit` value - use `read_write`.)
  { obj: 'AgendaFavorite__c', field: 'AgendaSession__c', access: 'read_write' },
  { obj: 'AgendaFavorite__c', field: 'Contact__c',       access: 'read_write' },
  { obj: 'AgendaFavorite__c', field: 'FavoritedAt__c',   access: 'read_write' },
  // Contact - read_write so the storefront can persist the attendee's personal agenda.
  // SC writes this field via `update current_customer` (as the authenticated customer);
  // the ContactAgendaFavoriteSync trigger fans it out to AgendaFavorite__c rows.
  { obj: 'Contact', field: 'AgendaFavorites__c', access: 'read_write' },
];

const AGENDA_OBJECTS = new Set(MAPPINGS.map(m => m.obj));

async function main() {
  console.log(`Target org: ${cfg.orgAlias} (${org.instanceUrl})\n`);

  const objList = [...AGENDA_OBJECTS].map(o => `'${o}'`).join(',');
  const existingRes = await makeRequest(org, 'GET',
    `/services/data/${API_VERSION}/query?q=` +
    encodeURIComponent(`SELECT Id, s_c__Object_API_Name__c, s_c__Field_API_Name__c, s_c__Access_Level__c FROM s_c__Custom_Data_Mapping__c WHERE s_c__Object_API_Name__c IN (${objList})`)
  );
  const existingRecords = existingRes.body.records || [];
  console.log(`Found ${existingRecords.length} existing agenda mappings.`);

  if (RESET && existingRecords.length > 0) {
    console.log('--reset: deleting existing mappings...');
    for (const r of existingRecords) {
      const del = await makeRequest(org, 'DELETE',
        `/services/data/${API_VERSION}/sobjects/s_c__Custom_Data_Mapping__c/${r.Id}`);
      console.log(del.status === 204
        ? `  deleted  ${r.s_c__Object_API_Name__c}.${r.s_c__Field_API_Name__c}`
        : `  FAILED   ${r.s_c__Object_API_Name__c}.${r.s_c__Field_API_Name__c} - ${JSON.stringify(del.body)}`);
    }
    existingRecords.length = 0;
  }

  const existingByKey = new Map(
    existingRecords.map(r => [`${r.s_c__Object_API_Name__c}|${r.s_c__Field_API_Name__c}`, r])
  );

  let created = 0, skipped = 0, updated = 0;
  for (const m of MAPPINGS) {
    const existing = existingByKey.get(`${m.obj}|${m.field}`);
    if (existing) {
      if ((existing.s_c__Access_Level__c || '').toLowerCase() === m.access.toLowerCase()) {
        console.log(`  skip  ${m.obj}.${m.field} (${existing.s_c__Access_Level__c})`);
        skipped++;
      } else {
        const res = await makeRequest(org, 'PATCH',
          `/services/data/${API_VERSION}/sobjects/s_c__Custom_Data_Mapping__c/${existing.Id}`,
          { s_c__Access_Level__c: m.access });
        console.log(res.status === 204
          ? `  update ${m.obj}.${m.field} (${existing.s_c__Access_Level__c} -> ${m.access})`
          : `  FAILED update ${m.obj}.${m.field} - ${JSON.stringify(res.body)}`);
        if (res.status === 204) updated++;
      }
      continue;
    }
    const res = await makeRequest(org, 'POST',
      `/services/data/${API_VERSION}/sobjects/s_c__Custom_Data_Mapping__c`, {
        s_c__Object_API_Name__c: m.obj,
        s_c__Field_API_Name__c:  m.field,
        s_c__Access_Level__c:    m.access
      });
    console.log(res.status === 201
      ? `  create ${m.obj}.${m.field} (${m.access})`
      : `  FAILED ${m.obj}.${m.field} - ${JSON.stringify(res.body)}`);
    if (res.status === 201) created++;
  }
  console.log(`\nDone. Created: ${created}, Updated: ${updated}, Skipped: ${skipped}`);
  console.log('\nNote: newly-created mappings can take minutes to hours before the storefront');
  console.log('stops returning "undefined variable" for the mapped fields. Be patient on first run.');
}

main().catch(err => { console.error(err); process.exit(1); });

#!/usr/bin/env bash
#
# End-to-end installer for the StoreConnect Agenda tool.
#
# Prerequisites:
#   - Salesforce CLI (sf) authenticated to your target org
#   - StoreConnect installed in that org
#   - Node.js 18+
#   - A completed agenda.config.json (copy from agenda.config.example.json)
#
# Usage:  ./scripts/install.sh [orgAlias]
#         orgAlias overrides the "orgAlias" in agenda.config.json.
#
set -euo pipefail
cd "$(dirname "$0")/.."

CONFIG="agenda.config.json"
if [[ ! -f "$CONFIG" ]]; then
  echo "ERROR: $CONFIG not found. Copy agenda.config.example.json to $CONFIG and fill it in."
  exit 1
fi

# Resolve org alias: CLI arg > config file.
ORG="${1:-$(node -e "process.stdout.write(require('./agenda.config.json').orgAlias||'')")}"
if [[ -z "$ORG" ]]; then
  echo "ERROR: no orgAlias. Pass one as an argument or set it in $CONFIG."
  exit 1
fi
echo "==> Target org: $ORG"

echo
echo "==> Step 1/5: Deploy Salesforce metadata (runs local Apex tests)"
sf project deploy start --target-org "$ORG" --test-level RunLocalTests --wait 30

echo
echo "==> Step 2/5: Assign the admin permission-set group to the running user"
sf org assign permset --target-org "$ORG" --name Agb_AdminGroup || \
  echo "    (already assigned, or assign manually in Setup)"

echo
echo "==> Step 3/5: Create StoreConnect Custom Data Mappings"
node scripts/create-agenda-mappings.js "$ORG"

echo
echo "==> Step 4/5: Install storefront templates + agenda page"
node scripts/install-templates.js "$ORG"

echo
echo "==> Step 5/5: Manual follow-ups"
cat <<'EOF'

  Almost done. A few steps must be completed by hand:

  1. FLOWS: Confirm the 12 SC_Agenda* record-sync flows are ACTIVE
     (Setup > Flows). Flows can deploy inactive depending on org settings.

  2. STOREFRONT USER: Assign these permission sets to the storefront/community
     (guest or authenticated) user who serves the page:
       - Agb_Attendee_Read           (read agenda data)
       - Agb_Attendee_Write          (create/delete own favourites)
       - Agb_StorefrontFavorites_Write  (FLS on Contact.AgendaFavorites__c)

  3. DATA: Create your event, locations, speakers, sessions, and junctions.
     See docs/DATA_SETUP.md. Or run:  node scripts/seed-demo-data.js <org>

  4. CDM SYNC LAG: New Custom Data Mappings can take minutes to hours before the
     storefront stops reporting "undefined variable" for mapped fields. Be patient
     on first install before assuming something is broken.

  5. PUBLISH: When ready, set the agenda Page record Visible=true / Hide=false.

EOF
echo "Install script finished."

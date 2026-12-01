#!/usr/bin/env bash
# Scheduled-pricing metadata deploy. Default: dry-run validation (no writes).
# Real deploy: ./scripts/deploy_metadata.sh --deploy <org-alias>
# with env SP_META_CONFIRMED=1.
set -euo pipefail
ORG="${2:-}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$HERE/force-app/main/default"
if [[ -z "$ORG" ]]; then
  echo "usage: ./scripts/deploy_metadata.sh [--deploy] <org-alias>"
  echo "  default is a dry-run validation; --deploy requires SP_META_CONFIRMED=1"
  exit 1
fi
if [[ "${1:-}" == "--deploy" ]]; then
  if [[ "${SP_META_CONFIRMED:-}" != "1" ]]; then
    echo "REFUSED: --deploy requires SP_META_CONFIRMED=1"
    exit 1
  fi
  echo "== DEPLOY (real) -> $ORG =="
  sf project deploy start --source-dir "$SRC" -o "$ORG" -w 15
else
  echo "== VALIDATE only (dry-run) -> $ORG =="
  sf project deploy start --dry-run --source-dir "$SRC" -o "$ORG" -w 15
fi

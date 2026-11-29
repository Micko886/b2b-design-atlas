#!/usr/bin/env bash
# V50: verify encrypted backup and optionally restore into a separate disposable DB.
set -Eeuo pipefail
umask 077
archive="${1:?Usage: verify-postgres-backup.sh FILE.dump.age [restore-to-disposable-db]}"
manifest="$archive.sha256"
[[ -r "$archive" && -r "$manifest" ]] || { echo "Backup or checksum missing" >&2; exit 2; }
for program in age pg_restore sha256sum; do
  command -v "$program" >/dev/null || { echo "Missing $program" >&2; exit 2; }
done
(cd "$(dirname "$archive")" && sha256sum --check "$(basename "$manifest")")
: "${ATLAS_BACKUP_AGE_IDENTITY:?Set ATLAS_BACKUP_AGE_IDENTITY to your private age identity FILE}"
tmp="$(mktemp "${TMPDIR:-/tmp}/atlas-restore-XXXXXXXX.dump")"
trap 'rm -f -- "$tmp"' EXIT
age -d -i "$ATLAS_BACKUP_AGE_IDENTITY" -o "$tmp" "$archive"
pg_restore --list "$tmp" >/dev/null
echo "Backup checksum and PostgreSQL archive structure verified."
if [[ "${2:-}" == "restore-to-disposable-db" ]]; then
  : "${ATLAS_RESTORE_DATABASE_URL:?Set ATLAS_RESTORE_DATABASE_URL to a NEW EMPTY disposable database}"
  [[ "${ATLAS_RESTORE_CONFIRM:-}" == "DISPOSABLE_DATABASE_ONLY" ]] || {
    echo "Refusing restore. Set ATLAS_RESTORE_CONFIRM=DISPOSABLE_DATABASE_ONLY." >&2; exit 2;
  }
  # Reject production-like DB names BEFORE any restore writes.
  python3 "$(dirname "$0")/guard_restore.py"
  # Run from a trusted, isolated migration host; never enable shell xtrace.
  command -v psql >/dev/null || { echo "Missing psql" >&2; exit 2; }
  # Remove inherited connection overrides; inspect the actual target before writing.
  (
    unset PGHOSTADDR PGSERVICE PGSERVICEFILE PGOPTIONS
    empty="$(psql -X -w --dbname="$ATLAS_RESTORE_DATABASE_URL" -Atq --set=ON_ERROR_STOP=1 -c "SELECT CASE WHEN current_database() ~ '^(atlas_restore|disposable_atlas)_[a-z0-9_]{1,45}
fi
 AND NOT EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND n.nspname NOT LIKE 'pg_toast%' AND n.nspname NOT LIKE 'pg_temp%' AND c.relkind IN ('r','p','v','m','S','f')) THEN 'empty' ELSE 'blocked' END")"
    [[ "$empty" == "empty" ]] || { echo "Restore denied: target is not an empty disposable database" >&2; exit 2; }
    # Explicit --dbname is required: otherwise pg_restore emits plaintext SQL.
    pg_restore --dbname="$ATLAS_RESTORE_DATABASE_URL" --no-password --exit-on-error --single-transaction --no-owner --no-privileges "$tmp"
  )
  echo "Disposable restore complete. Validate counts and app flows before production migration."
fi

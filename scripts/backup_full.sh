#!/bin/bash
set -euo pipefail

DB_NAME="${1:-aw_mauritius_demo}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_DIR="backups/full_${DB_NAME}_${TIMESTAMP}"
SQL_FILE="${BACKUP_DIR}/${DB_NAME}.sql"
FILESTORE_TAR="${BACKUP_DIR}/${DB_NAME}_filestore.tar.gz"
MANIFEST_FILE="${BACKUP_DIR}/MANIFEST.txt"

mkdir -p "${BACKUP_DIR}"

echo "Creating PostgreSQL dump for '${DB_NAME}' -> ${SQL_FILE}..."
docker exec aw_postgres pg_dump -U odoo "${DB_NAME}" > "${SQL_FILE}"

if ! grep -q "PostgreSQL database dump complete" "${SQL_FILE}"; then
    echo "ERROR: SQL dump verification failed (missing completion marker)." >&2
    exit 1
fi

echo "Archiving Odoo filestore for '${DB_NAME}' -> ${FILESTORE_TAR}..."
docker exec aw_odoo tar -czf - -C /var/lib/odoo/.local/share/Odoo/filestore "${DB_NAME}" > "${FILESTORE_TAR}"

echo "Verifying filestore archive..."
FILE_COUNT=$(tar -tzf "${FILESTORE_TAR}" | wc -l)
if [ "${FILE_COUNT}" -le 1 ]; then
    echo "ERROR: Filestore archive appears empty (${FILE_COUNT} entries)." >&2
    exit 1
fi

{
    echo "Database: ${DB_NAME}"
    echo "Timestamp: ${TIMESTAMP}"
    echo "SQL Size: $(du -h "${SQL_FILE}" | cut -f1)"
    echo "Filestore Archive Entries: ${FILE_COUNT}"
    echo "Filestore Archive Size: $(du -h "${FILESTORE_TAR}" | cut -f1)"
    sha256sum "${SQL_FILE}" "${FILESTORE_TAR}"
} > "${MANIFEST_FILE}"

echo "Full backup complete in ${BACKUP_DIR}"
cat "${MANIFEST_FILE}"

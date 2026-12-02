#!/bin/bash

TIMESTAMP=$(date +"%Y%m%d_%H%M%S")

BACKUP_FILE="backups/aw_mauritius_demo_${TIMESTAMP}.sql"

echo "Creating database backup: ${BACKUP_FILE}..."

docker exec aw_postgres pg_dump -U odoo aw_mauritius_demo > "${BACKUP_FILE}"

echo "Backup complete!"

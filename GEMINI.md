# AW Mauritius Odoo 18 Assessment

## Environment
- Odoo 18.0 Community Edition runs in Docker.
- Odoo container: aw_odoo
- Odoo port: 8069
- PostgreSQL 16 runs in Docker.
- PostgreSQL container: aw_postgres
- Database: aw_mauritius_demo
- Custom modules are stored in ./addons/
- Custom addons are mounted at /mnt/extra-addons.

## Scope
This project demonstrates two business use cases:

### UC2: Commercial Order-to-Cash
- 16% margin guardrail.
- Mandatory peer review.

### UC4: Foreign Procurement
- Vendor code mapping.
- Customs tracking.
- Shared-container landed costs.

## Safety Rules
- Always ask before modifying files or running destructive commands.
- Prefer read-only database inspection.
- Never run DROP, TRUNCATE, or DELETE against Odoo tables directly.
- Never read, print, or commit .env.
- Never read, print, or commit config/odoo.conf.
- Never expose passwords, API keys, or other credentials.
- Never commit confidential client data from client_data/.

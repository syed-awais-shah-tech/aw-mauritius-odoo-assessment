# AW Mauritius – Odoo 18.0 Community Edition Implementation

Complete implementation and client demonstration for **AW Mauritius (AW Wong Ltd)** on **Odoo 18.0 Community Edition** covering **UC2 (Commercial Order-to-Cash)** and **UC4 (Foreign Procurement & Customs Tracking)**.

---

## 1. Project Overview & Architecture

- **Odoo Version:** `Odoo 18.0` Community Edition (`odoo:18.0` Docker image)
- **Database Engine:** `PostgreSQL 16` (`postgres:16` Docker image)
- **Company:** `AW Wong Ltd` (Mauritius, Company Currency `MUR`, `l10n_mu_account`)
- **Docker Services (`docker-compose.yml`):**
  - `aw_odoo` (`web`): Odoo 18 application server on port `8069` (`./addons` mounted to `/mnt/extra-addons`, `./config` mounted to `/etc/odoo`)
  - `aw_postgres` (`db`): PostgreSQL 16 database server (`odoo-db-data` volume)
- **Databases:**
  - **`aw_mauritius_work`**: Verified, corrected working/demonstration database containing all Stage 2–5 fixes, reconciled landed costs, and tested UC2/UC4 workflows.
  - **`aw_mauritius_demo`**: Preserved original pre-fix snapshot (kept untouched for audit comparison).

---

## 2. Environment Setup & Installation

1. Copy `.env.example` to `.env` and supply local PostgreSQL variables (`POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`). Never commit `.env` or `config/odoo.conf`.
2. Start services:
   ```bash
   docker compose up -d
   ```
3. Open Odoo at `http://localhost:8069/web/database/selector` and select **`aw_mauritius_work`**.
4. Upgrade custom modules when deploying updates:
   ```bash
   docker exec aw_odoo odoo -d aw_mauritius_work -u aw_mauritius_uc2,aw_mauritius_uc4 --no-http --stop-after-init
   ```

---

## 3. Custom Modules

### 3.1 `addons/aw_mauritius_uc2` (`18.0.2.0.0`) – Commercial Order-to-Cash
- **Depends:** `sale_management`, `sale_margin`, `account`, `stock`, `sale_stock`
- **Features:**
  - **16% Gross Margin Guardrail:** Automatically evaluates gross margin on quotation `create()`/`write()` and submission; holds orders `< 16%` in `Low-Margin Hold` (`margin_hold`), resets approvals if lines/prices change, and blocks manual cost overrides or direct state bypasses.
  - **BDM Margin & Credit Overrides:** Dedicated security group (`UC2 BDM / MD Margin & Credit Approver`) restricts exception approvals to authorized BDM/MD users (`Marc`), stamping approver, timestamp, and Chatter audit notes.
  - **Mandatory Independent Peer Review (SoD):** Dedicated group (`UC2 Independent Peer Reviewer`) + server-side `create_uid != env.user` check ensures the preparer (`Jean-Luc`) cannot confirm their own quotation; independent peer (`Priya`) validates & confirms (`Peer Validate & Confirm`).
  - **Credit-Limit & Account Delivery Hold:** Checks `credit + credit_to_invoice + order_total_company > credit_limit` on confirmation and enforces **Account Delivery Hold** on outgoing `stock.picking` validation unless overridden by BDM/MD.

### 3.2 `addons/aw_mauritius_uc4` (`18.0.2.0.0`) – Foreign Procurement & Customs Tracking
- **Depends:** `purchase_stock`, `stock_landed_costs`, `mail`
- **Features:**
  - **Supplier Cross-Referencing & PDF Reports:** Prints `Supplier Ref` (`339C`, `529C`, `822A` for Ginnva; `-` for LINPAC without fabricating missing codes) and shipment tracking on Purchase Order PDFs, while keeping internal AW SKUs visible in back-office lines.
  - **Customs & Shared-Container Tracking:** Tracks Import Ref, Vessel/Voyage, B/L, Container No., Seal No., Port ETA, Store ETS, TradeNet BOE, MACCS Release Notice, and Environmental Permit Expiry (with daily `ir.cron` alert & `mail.activity` reminders and explicit pending-document tracking).
  - **Import Forecast Advisor (`aw.import.forecast`):** Implements `MAX(0, (Avg Daily Demand × (Lead Time + Buffer Days) × Seasonal Multiplier) - Available - Incoming)` with 14-day (conventional) / 30-day (compostable) buffers and `1.3x` Nov-Dec seasonal multiplier, explicitly flagging `Demo Assumption` vs `Missing` historical data.
  - **Receiving & Quality Checklist (`stock.picking`):** Captures the 7 receiving inspection criteria on incoming receipts.
  - **Real-Time Valuation & Landed Costs:** `1 USD = 49.23 MUR` verified rate, `real_time` inventory valuation (`110100`/`110200`/`110300`/`STJ`), `LC/2026/0005` reconciling `154,736.65 MUR` (`118,473.21` LINPAC / `36,263.44` Ginnva), and Aqualine bill `BILL/2026/08/0001` (`SFI 099750`).

---

## 4. Backup & Restore Procedure

- **SQL-only legacy script:** `./scripts/backup.sh` (dumps SQL only; retained unchanged).
- **Full backup (PostgreSQL + Odoo filestore + SHA-256 manifest):**
  ```bash
  ./scripts/backup_full.sh aw_mauritius_work
  ```
  Outputs timestamped SQL dump, filestore `.tar.gz`, and `MANIFEST.txt` under `backups/` (gitignored).

---

## 5. Testing Procedure

Run the full automated UC2 & UC4 test suite against `aw_mauritius_work`:
```bash
docker exec aw_odoo odoo -d aw_mauritius_work --http-port 8079 --test-tags /aw_mauritius_uc2,/aw_mauritius_uc4 --stop-after-init
```
Expected result: `0 failed, 0 error(s) of 7 tests`.

---

## 6. Known Limitations & Pending Client Information

1. **TradeNet BOE, MACCS Release & Environmental Permit Dates:** Not provided in source documents; marked as pending on `P00002` and `P00003`.
2. **DDL Ltd Transport Supporting Invoice (`MUR 7,930.00`):** Absent from client package; included in `LC/2026/0005` per `05_Cost_Apportionment.xlsx`, with no fabricated vendor bill created.
3. **Source Discrepancies Pending Client Decision:** Ginnva `$0.24` PO vs. Commercial Invoice variance (`$8,426.04` vs `$8,425.80`) and LINPAC payment terms (`50/50` PO vs `30/70` invoice).
4. **Demo Assumptions:** `[DEMO ASSUMPTION] AW Standard MUR Pricelist (Test Pricing)`, `[DEMO TEST] Credit Test Customer`, and 2 illustrative `aw.import.forecast` demand/lead-time rows are explicitly labelled as test assumptions pending client sales history, contract prices, and customer master profiles.
5. **Returned Cheques & QC Tolerances:** Returned-cheque register and item measurement tolerances were not supplied; Account Delivery Hold enforces credit-limit breaches only.

---

## 7. Demonstration & Project Documentation

- [FINAL_CLIENT_DEMO_GUIDE.md](file:///workspaces/aw-mauritius-odoo-assessment/documentation/FINAL_CLIENT_DEMO_GUIDE.md) – Step-by-step presenter script for Michel Ah-See
- [FINAL_ACCEPTANCE_TESTS.md](file:///workspaces/aw-mauritius-odoo-assessment/documentation/FINAL_ACCEPTANCE_TESTS.md) – Full regression & Playwright test matrix
- [FINAL_PROJECT_STATUS.md](file:///workspaces/aw-mauritius-odoo-assessment/documentation/FINAL_PROJECT_STATUS.md) – Honest status breakdown across UC2 & UC4
- Stage reports: [Stage 1](file:///workspaces/aw-mauritius-odoo-assessment/documentation/STAGE_1_SYSTEM_AUDIT.md), [Stage 2](file:///workspaces/aw-mauritius-odoo-assessment/documentation/STAGE_2_DATA_AND_CURRENCY.md), [Stage 3](file:///workspaces/aw-mauritius-odoo-assessment/documentation/STAGE_3_UC4_IMPLEMENTATION.md), [Stage 4](file:///workspaces/aw-mauritius-odoo-assessment/documentation/STAGE_4_UC2_IMPLEMENTATION.md)

# Stage 3 – Complete UC4: Foreign Procurement, Customs & Shared-Container Landed Costs

**Project:** AW Mauritius Odoo 18.0 Implementation Assessment  
**Working Database:** `aw_mauritius_work` (`aw_mauritius_demo` preserved untouched)  
**Module:** `addons/aw_mauritius_uc4/` (`18.0.2.0.0`)  
**Date:** 2026-12-02

---

## 1. Implemented Functionality

1. **Supplier Product-Code Cross-Referencing & PO PDF Report:**
   - Added computed fields on `purchase.order.line`: `aw_internal_sku` (back-office AW SKU `default_code`), `aw_supplier_code` (from matching `product.supplierinfo.product_code`, blank when none exists), and `aw_supplier_product_name`.
   - Updated the Purchase Order form view to show `aw_internal_sku` and `aw_supplier_code` in back-office order lines.
   - Inherited `purchase.report_purchaseorder_document` to print a **Supplier Ref** column (`339C`, `529C`, `822A` for Ginnva; `-` for LINPAC without fabricating codes), supplier product description, quantities, prices, and an Import & Customs Tracking summary banner.
2. **Customs, Shipment Tracking & Environmental Permit Reminders:**
   - Added `aw_seal_number`, `aw_permit_status`, and `aw_customs_pending_note` on `purchase.order`.
   - Added list-view columns and search filters for `aw_import_ref`, `aw_container_no`, `aw_bl_number`, and `aw_vessel_name`.
   - Added `action_check_env_permit_expiry()` and daily scheduled job `ir_cron_aw_env_permit_expiry` (`_cron_check_env_permit_expiry`) that creates deduplicated `mail.activity` reminders and Chatter alerts when `aw_env_permit_expiry` is expired or within 30 days.
   - Added form warning/danger banners for expiring/expired permits and explicit pending-document tracking (`TradeNet BOE Ref`, `MACCS Release Notice`, `Env. Permit Expiry`).
3. **Import Forecasting & Reorder Advisor (`aw.import.forecast`):**
   - Updated `purchase.order._compute_forecast_note()` to use `aw_port_eta` / `date_planned` with 14-day (`conventional`) or 30-day (`compostable`) buffers and `1.3x` Nov-Dec seasonal multiplier.
   - Created `aw.import.forecast` model and views (*Purchase -> Orders -> Import Forecast Advisor*) implementing:
     `Reorder Qty = MAX(0, (Avg Daily Demand × (Lead Time + Buffer Days) × Seasonal Multiplier) - Available Stock - Incoming Stock)`
   - Explicitly flags missing historical data (`demand_source`, `lead_time_source`: `missing` / `demo_assumption` / `verified_history`) and never creates POs automatically.
4. **Receiving & Quality Checklist (`stock.picking`):**
   - Added the 7 inspection criteria from `client_data/06_Receiving_and_Quality_Example.pdf` on incoming pickings (*Receiving & Quality Checklist* tab).
5. **Real-Time Inventory Valuation, Landed-Cost Replay & Aqualine Vendor Bill:**
   - Configured `Food Packaging` (`id=4`) and `Industrial Packaging` (`id=5`) to `real_time` inventory valuation (`110100 Stock Valuation`, `110200 Stock Interim (Received)`, `110300 Stock Interim (Delivered)`, journal `STJ`), and set `110200` on landed-cost service products (`id=2..5`).
   - Reversed prior distorted receipts (`WH/IN/00001`, `WH/IN/00002` + intermediate replay) via Odoo `stock.return.picking` (`to_refund=True`), re-received `P00002` (`WH/IN/00011`) and `P00003` (`WH/IN/00012`) at the corrected `1 USD = 49.23 MUR` rate, and validated **`LC/2026/0005`** (`MUR 154,736.65`).
   - Posted Aqualine Logistics Ltd vendor bill **`BILL/2026/08/0001`** (`SFI 099750`, `2026-08-05`) for `MUR 147,567.90` (`146,806.65` excl. VAT + `761.25` recoverable VAT).

---

## 2. Files Modified / Added

- [addons/aw_mauritius_uc4/__manifest__.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/__manifest__.py)
- [addons/aw_mauritius_uc4/models/__init__.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/models/__init__.py)
- [addons/aw_mauritius_uc4/models/purchase_order.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/models/purchase_order.py)
- [addons/aw_mauritius_uc4/models/import_forecast.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/models/import_forecast.py)
- [addons/aw_mauritius_uc4/models/stock_picking.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/models/stock_picking.py)
- [addons/aw_mauritius_uc4/security/ir.model.access.csv](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/security/ir.model.access.csv)
- [addons/aw_mauritius_uc4/data/ir_cron_data.xml](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/data/ir_cron_data.xml)
- [addons/aw_mauritius_uc4/views/purchase_order_views.xml](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/views/purchase_order_views.xml)
- [addons/aw_mauritius_uc4/views/purchase_report_templates.xml](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/views/purchase_report_templates.xml)
- [addons/aw_mauritius_uc4/views/import_forecast_views.xml](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/views/import_forecast_views.xml)
- [addons/aw_mauritius_uc4/views/stock_picking_views.xml](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/views/stock_picking_views.xml)
- [addons/aw_mauritius_uc4/tests/__init__.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/tests/__init__.py)
- [addons/aw_mauritius_uc4/tests/test_uc4_procurement.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/tests/test_uc4_procurement.py)

---

## 3. Odoo Records Affected & Customs Evidence (`aw_mauritius_work`)

| Record | Partner / Scope | Verified Values |
| --- | --- | --- |
| `P00002` (`id=2`) | `LINPAC Packaging (Changzhou) Co., Ltd` | Ref `14485`, `USD 27,528.00`, `FOB`, Import Ref `LP02JU26`, Vessel `CCNI ANDES Voy 629S`, B/L `JC202607036`, Container `MNBU4027030`, Seal `ML-CN7951038`, ETA `2026-08-09`, ETS `2026-08-25`, PDF attached (`id=526`). |
| `P00003` (`id=3`) | `Hongkong Ginnva Holdings Limited` | Ref `14486`, `USD 8,426.04`, Import Ref `GV01JU26`, Vessel `CCNI ANDES Voy 629S`, B/L `JC202607036`, Container `MNBU4027030`, Seal `ML-CN7951038`, ETA `2026-08-09`, ETS `2026-08-26`, `04_CoLoaded_Import_Documents.pdf` attached in Chatter. |
| `WH/IN/00011`, `WH/IN/00012` | Final PO Receipts (`done`) | Re-received `2,712` LINPAC rolls (`1,355,203.44` MUR) + `14,000` Ginnva rolls (`414,813.95` MUR) + Receiving & Quality Checklist captured. |
| `LC/2026/0005` | Shared-Container Landed Cost (`done`) | `WH/IN/00011` (`118,473.21 MUR`) + `WH/IN/00012` (`36,263.44 MUR`) = `154,736.65 MUR`. |
| `BILL/2026/08/0001` | `Aqualine Logistics Ltd` (`posted`) | Ref `SFI 099750`, Date `2026-08-05`: `116,921.25` (0% Exempt) + `24,810.40` (0% Exempt) + `5,075.00` (15% VAT) + `761.25` VAT = **`147,567.90 MUR`**, debited to `110200` (no double-counting). |
| `aw.import.forecast` | All 11 SKUs | 2 demo-assumption SKUs (`CFLP350MM(B)`, `TAMK24X40 339C`) + 9 explicitly marked `missing` historical data. |

---

## 4. Supplier-Code PDF & Landed-Cost Reconciliation Evidence

### 4.1 PO PDF Rendering Tests (`ir.actions.report`)
- **`P00002` (LINPAC):** Generated `41,205` byte PDF; `aw_supplier_code = False` (prints `-`, no fabricated code), `aw_supplier_product_name` rendered (`LINCLAIR PVC cling film ...`), Container `MNBU4027030` & Seal `ML-CN7951038` present.
- **`P00003` (Ginnva):** Generated `42,084` byte PDF; `aw_supplier_code` rendered (`339C`, `529C`, `822A`), `aw_supplier_product_name` rendered (`GINNVA masking/washi tape ...`), Container `MNBU4027030` & Seal `ML-CN7951038` present.

### 4.2 Landed-Cost Reconciliation (`LC/2026/0001` vs. `LC/2026/0005` vs. Excel)
- **Why `LC/2026/0001` differed by MUR 1.03:** Under the inverted USD rate (`49.23` instead of `0.0203128`), `former_cost` values in `WH/IN/00001` (`559.17` MUR) and `WH/IN/00002` (`171.15` MUR) were 2,423.59x too small and rounded to 2 decimals per line, shifting the `by_current_cost_price` ratio (`76.5651%` vs `76.5644%`).
- **Reconciled Result (`LC/2026/0005` at `1 USD = 49.23 MUR`):**
  - `WH/IN/00011` (LINPAC): **`MUR 118,473.21`** (exact match to Excel `118,473.21`)
  - `WH/IN/00012` (Ginnva): **`MUR 36,263.44`** (exact match to Excel `36,263.44`)
  - Total: **`MUR 154,736.65`**
- **Accounting Balance Check:**
  - `110100 Stock Valuation` = **`1,924,754.30 MUR`** (`1,770,017.65` receipts + `154,736.65` landed costs)
  - `110200 Stock Interim (Received)` = **`-1,777,946.72 MUR`** (unbilled LINPAC + Ginnva goods `1,770,017.39` + unbilled DDL `7,930.00`, confirming Aqualine `146,806.65` cleared cleanly).

### 4.3 Forecast Calculation Samples
- `CFLP350MM(B)` (`conventional`, `14d` buffer, `1.3x` peak, `Demo Assumption`: `25/day`, `61d` lead time, `1,260` on hand):
  `MAX(0, (25.0 × (61 + 14) × 1.3) - 1,260 - 0) = MAX(0, 2,437.5 - 1,260) = 1,177.50`
- `TAMK24X40 339C` (`conventional`, `14d` buffer, `1.0x`, `Demo Assumption`: `90/day`, `61d` lead time, `5,200` on hand):
  `MAX(0, (90.0 × (61 + 14) × 1.0) - 5,200 - 0) = MAX(0, 6,750.0 - 5,200) = 1,550.00`

---

## 5. Automated Test Results

Executed `odoo -d aw_mauritius_work --http-port 8079 --test-tags /aw_mauritius_uc4 --stop-after-init`:
- `test_01_supplier_cross_reference_no_fabrication` — **PASSED**
- `test_02_env_permit_expiry_alert_and_cron` — **PASSED**
- `test_03_import_forecast_formula` — **PASSED**
- Result: **`0 failed, 0 error(s) of 3 tests`** (`aw_mauritius_uc4`).

---

## 6. Remaining Missing Client Information

1. **TradeNet BOE Ref, MACCS Release Notice, Environmental Permit Expiry:** Not supplied; left blank (`aw_customs_pending_note` flags them as pending).
2. **DDL Ltd Inland Transport Supporting Invoice (`MUR 7,930.00`):** Absent from source package; no fabricated vendor bill created.
3. **Ginnva `$0.24` Invoice Variance & LINPAC Payment Terms (`50/50` vs `30/70`):** Pending client confirmation; no supplier bills created for LINPAC/Ginnva yet.
4. **Historical Daily Sales & Supplier SLA Lead Times:** Not supplied; demo calculations are explicitly tagged `Demo Assumption`.
5. **QC Measurement Tolerances:** Pending confirmation per `06_Receiving_and_Quality_Example.pdf`.

---

## 7. Demonstration Instructions (UC4)

1. Open **Purchase -> Orders -> Purchase Orders** on `aw_mauritius_work` and inspect `P00002` (LINPAC) and `P00003` (Ginnva).
2. Show the **Import & Customs Tracking** tab (shared container `MNBU4027030`, seal `ML-CN7951038`, B/L `JC202607036`, vessel `CCNI ANDES Voy 629S`, ETA/ETS, pending BOE/MACCS/Permit banner) and Chatter PDF attachments.
3. Click **Print -> Purchase Order** on both `P00002` and `P00003` to show **Supplier Ref** (`-` vs `339C/529C/822A`) and shipment summary.
4. Open **Inventory / Receipts** `WH/IN/00011` and `WH/IN/00012` -> **Receiving & Quality Checklist** tab.
5. Open **Inventory -> Operations -> Landed Costs -> `LC/2026/0005`** to show the exact `118,473.21` / `36,263.44` split, and **Accounting -> Vendors -> Bills -> `BILL/2026/08/0001`** (`SFI 099750`).
6. Open **Purchase -> Orders -> Import Forecast Advisor** to inspect the live formula and explicit `Demo Assumption` vs `Missing` tags.

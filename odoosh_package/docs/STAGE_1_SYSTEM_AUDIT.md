# Stage 1 – Complete System Audit and Requirement Gap Analysis

**Project:** AW Mauritius Odoo 18.0 Implementation Assessment (UC2 & UC4)  
**Database:** `aw_mauritius_demo`  
**Audit Date:** 2026-12-02  
**Mode:** Read-Only Audit (no Python, XML, configuration, or database records modified)

---

## 1. Environment Audit

| Item | Observed State | Notes / Findings |
| --- | --- | --- |
| **Repository Path** | `/workspaces/aw-mauritius-odoo-assessment` | — |
| **Git Branch & Status** | `main` (`f9d9ff0`); `M README.md`; untracked `addons/` | Custom modules in `addons/` are **not yet committed** to Git; `README.md` has uncommitted edits. |
| **Docker Services** | `aw_odoo` (`odoo:18.0`, port `8069`), `aw_postgres` (`postgres:16`, healthy) | Both containers running and healthy. |
| **Odoo Version** | `Odoo Server 18.0-20261124` | Community Edition. |
| **PostgreSQL Version** | `PostgreSQL 16.16` | Running in `aw_postgres`. |
| **Databases** | `aw_mauritius_demo`, `postgres`, `template0`, `template1` | `aw_mauritius_demo` is the active demo database; no working/test copy database exists yet. |
| **Addons Path** | `/usr/lib/python3/dist-packages/odoo/addons`, `/var/lib/odoo/.local/share/Odoo/addons/18.0`, `/mnt/extra-addons` | Verified via `odoo.tools.config`; `./addons` is mounted at `/mnt/extra-addons`. |
| **Odoo Data Dir / Filestore** | `/var/lib/odoo/.local/share/Odoo/filestore/aw_mauritius_demo` | Contains 212 subdirectories (including Chatter PDF attachments). |
| **Database Connection** | Host `db`, port `5432`, user `odoo` | Verified via `odoo shell` and `psql`. |
| **Existing Backups** | `backups/aw_mauritius_demo_20261202_101433.sql` (3.9 MB)<br>`backups/aw_mauritius_demo_20261202_131746.sql` (16.4 MB)<br>`backups/aw_mauritius_demo_20261202_135750.sql` (16.4 MB) | Note: Latest backup (`13:57:50`) was taken **before** the `14:43` PO/receipt/landed-cost transactions. |
| **Backup Script (`scripts/backup.sh`)** | Runs `docker exec aw_postgres pg_dump -U odoo aw_mauritius_demo > "${BACKUP_FILE}"` | **GAP:** Backs up **PostgreSQL SQL only**. It does **not** back up the Odoo filestore (`/var/lib/odoo/.local/share/Odoo/filestore/aw_mauritius_demo`), risking attachment loss on restore. |
| **Odoo Container Logs** | Inspected last 100 lines of `docker logs aw_odoo` | No errors, tracebacks, or warnings in recent logs. |
| **Client Reference Docs Check** | `client_data/` contains 8 files (`01`–`08`) | Client's separate Use Cases PDF and Odoo Demo Presentation are **not present** in the repository. |

---

## 2. Custom Module Audit

### 2.1 `addons/aw_mauritius_uc2` (`18.0.1.0.0`) – Commercial Order-to-Cash

- **Files Present:**
  - `__manifest__.py`, `__init__.py`
  - `models/__init__.py`, `models/sale_order.py`
  - `views/sale_order_views.xml`
- **Dependencies:** `sale_management`, `sale_margin`, `account`
- **Missing Folders/Files:** No `security/` (relies on `sales_team.group_sale_manager`), no `tests/` (no automated unit/workflow tests), no `data/` (no automated notifications/activities).
- **Implemented Fields (`sale.order`):**
  - `state` (extended): `margin_hold` (*Low-Margin Hold*), `peer_review` (*Pending Peer Review*)
  - `margin_approved` (`Boolean`, `copy=False`, `tracking=True`)
  - `margin_approved_by` (`Many2one('res.users')`, `readonly=True`, `copy=False`)
  - `credit_override_approved` (`Boolean`, `copy=False`, `tracking=True`)
  - `peer_reviewed_by` (`Many2one('res.users')`, `readonly=True`, `copy=False`)
- **Implemented Methods & View Logic:**
  - `action_submit_peer_review()`: Checks `order_line` non-empty. If `amount_untaxed > 0`, `margin_percent < 0.16`, and `not margin_approved`, sets `state = 'margin_hold'` and posts Chatter escalation. Otherwise sets `state = 'peer_review'`.
  - `action_approve_margin_bdm()`: Restricted to `sales_team.group_sale_manager`. Sets `margin_approved = True`, `margin_approved_by = env.user.id`, `state = 'peer_review'`, posts Chatter note.
  - `action_approve_credit_override()`: Restricted to `sales_team.group_sale_manager`. Sets `credit_override_approved = True`, posts Chatter note.
  - `action_confirm()`: Validates `state == 'peer_review'`, margin `>= 16%` (or `margin_approved`), credit limit (`partner.credit + order.amount_total <= partner.credit_limit` unless `credit_override_approved`), and Segregation of Duties (`order.create_uid != env.user`). Writes `state = 'draft'`, `peer_reviewed_by = env.user.id`, posts Chatter note, calls `super().action_confirm()`.
  - `sale_order_views.xml`: Adds 3 header buttons, renames `action_confirm[1]` to **Peer Validate & Confirm** (visible only in `peer_review`), hides `action_confirm[2]`, updates statusbar (`draft,margin_hold,peer_review,sale`), adds `margin_hold` (danger) and `peer_review` (info) alert banners, and displays approval fields.
- **Identified Gaps / Bugs in `aw_mauritius_uc2`:**
  1. **Guardrail Bypass via Order Line Edits / Cancel-Reset:** `order_line`, `pricelist_id`, and `partner_id` are not locked in `margin_hold` or `peer_review`, and editing lines or cancelling/resetting to draft (`action_draft`) does **not** reset `margin_approved`, `margin_approved_by`, `credit_override_approved`, or `peer_reviewed_by`. A rep could get BDM margin approval on a 15% order and then lower the price to 2% before peer confirmation.
  2. **Chatter HTML Escaping Bug:** `message_post(body=_("<b>...</b>"))` passes a plain string rather than `markupsafe.Markup` — in Odoo 18 `mail`, plain strings are HTML-escaped, so the DB Chatter shows literal `<b>LOW-MARGIN HOLD:</b>` tags!
  3. **Credit Limit Calculation & Currency Edge Cases:** Checks only `partner.credit + order.amount_total > partner.credit_limit`. Does not include unbilled confirmed orders (`credit_to_invoice`), does not convert foreign-currency `order.amount_total` to company currency (MUR), and does not enforce an **Account Delivery Hold** on `stock.picking` if a customer exceeds credit limit *after* SO confirmation (between confirmation and delivery).
  4. **Access Control / Segregation Gap:** `action_approve_margin_bdm` and `action_approve_credit_override` check `sales_team.group_sale_manager` (which Marc has), and `action_confirm` checks `order.create_uid != env.user` (SoD), but there is no check preventing a BDM who *created* the order from approving their own margin/credit exception, and `send_quotation` / portal confirmation behavior is untested.
  5. **No Automated Tests:** Zero test files exist.

### 2.2 `addons/aw_mauritius_uc4` (`18.0.1.0.0`) – Foreign Procurement & Customs Tracking

- **Files Present:**
  - `__manifest__.py`, `__init__.py`
  - `models/__init__.py`, `models/purchase_order.py`
  - `views/purchase_order_views.xml`
- **Dependencies:** `purchase_stock`, `stock_landed_costs`
- **Missing Folders/Files:** No `security/`, no `data/` (no scheduled cron for permit expiry alerts), no `tests/`, no `stock.picking` or `stock.landed.cost` extensions.
- **Implemented Fields (`purchase.order`):**
  - Customs & Shipment (`tracking=True`): `aw_import_ref`, `aw_vessel_name`, `aw_bl_number`, `aw_container_no`, `aw_port_eta`, `aw_store_ets`, `aw_tradenet_boe`, `aw_maccs_release`, `aw_env_permit_expiry`.
  - Forecasting: `aw_product_class` (`conventional` / `compostable`), `aw_peak_season` (`Boolean`), `aw_forecast_note` (`Char`, computed).
- **Identified Gaps / Bugs in `aw_mauritius_uc4`:**
  1. **Permit Expiry Alerts Missing:** Despite the module summary claiming *"Permit Alerts"*, there is **zero** alert logic, scheduled action (`ir.cron`), activity creation, or visual banner when `aw_env_permit_expiry` is approaching or expired.
  2. **Forecast Helper Incomplete:** `_compute_forecast_note` declares `@api.depends('aw_product_class', 'aw_peak_season', 'date_planned')` but ignores `date_planned` completely and returns only a static string (`"Lead time + 14 days safety buffer | Seasonal factor: 1.0x (Standard)"`), with no computed suggested reorder date or peak-adjusted quantity calculation.
  3. **No Receiving & Quality Inspection Capture:** None of the 7 criteria from `06_Receiving_and_Quality_Example.pdf` (shipment identity vs packing list, arrival condition photos, shortage/excess/damage, product identity, measurements/pass-fail, defects & evidence, storage location/disposition) exist on `stock.picking` or a dedicated inspection model.
  4. **No Shared-Container / Customs Helpers:** No container/B/L search/filter in PO tree/search views, no automatic linking or validation across co-loaded POs/landed costs.
  5. **No Automated Tests:** Zero test files exist.

---

## 3. Database Audit (`aw_mauritius_demo`)

### 3.1 Company, Localization, Currency & Warehouses
- **Company (`id=1`):** `My Company` (Country: Mauritius, Fiscal Country: Mauritius, Chart: `mu` / `l10n_mu_account` installed, Currency: `MUR`).
  - **Gap:** Company name is still `My Company` with personal phone `03143198880` and email `shahsyedawais78@gmail.com` instead of **AW Wong Ltd**, `AW Building, La Tour Koenig Industrial Estate, Pointe Aux Sables 11109, Mauritius`, Tel `(230) 271 1640/44`, VAT `VAT20169109`, BRN `C07019085`.
- **Warehouse (`id=1`):** `My Company` (`WH`), stock location `WH/Stock`.
- **CRITICAL – USD Currency Rate (`res.currency.rate` `id=1`, `2026-08-05`):**
  - Stored as `rate = 49.23` (`company_rate = 49.23`, `inverse_company_rate = 0.020312817...`).
  - In Odoo, `rate` represents **foreign currency units per 1 company currency unit** (`1 MUR = 49.23 USD`). Therefore, Odoo currently treats `1 USD = 0.020313 MUR` instead of `1 USD = 49.23 MUR` — **inverted by a factor of 49.23² = 2,423.59x**!

### 3.2 Users & Access Rights (`res.users`)
| ID | Name | Login | Active | Relevant Groups | Security Audit Finding |
| --- | --- | --- | --- | --- | --- |
| `2` | Administrator | `shahsyedawais78@gmail.com` | Yes | Full Admin (`Access Rights`, `Settings`, `Sales/Purchase/Inventory/Invoicing Admin`) | OK for admin. |
| `6` | Jean-Luc (Sales Rep) | `rep@awmauritius.com` | Yes | `Sales / User: Own Documents Only`, **plus** `Purchase / Admin`, `Invoicing / Admin`, `Inventory / Admin` | **Over-privileged:** Inherited Purchase/Invoicing/Inventory Admin from `Default User Template` (`id=3`). |
| `7` | Priya (Sales Peer) | `peer@awmauritius.com` | Yes | `Sales / User: All Documents`, **plus** `Purchase / Admin`, `Invoicing / Admin`, `Inventory / Admin` | **Over-privileged:** Should not have Purchase/Invoicing/Inventory Admin. |
| `8` | Marc (BDM) | `bdm@awmauritius.com` | Yes | `Sales / Administrator`, **plus** `Purchase / Admin`, `Invoicing / Admin`, `Inventory / Admin` | Has `group_sale_manager` (required for BDM buttons); also over-privileged in Purchase/Inventory/Invoicing. |

### 3.3 Product Categories & Catalog (`product.category`, `product.template`)
- **Categories:**
  - `Food Packaging` (`id=4`): `costing = average` (AVCO), `valuation = manual_periodic` (Periodic).
  - `Industrial Packaging` (`id=5`): `costing = average` (AVCO), `valuation = manual_periodic` (Periodic).
  - *Note:* Because valuation is `manual_periodic`, `stock_in` / `stock_out` accounts are unset and **0 accounting journal entries (`account.move`)** have been generated by receipts or landed costs.
- **Catalog Clutter:** Duplicate service/consumable templates `id=6, 7, 8, 9` (`Import Sea Freight`, `Port & Handling Charges (Non-VAT)`) exist with `cost=0.0` (`id=7` is even `consu`/`is_storable=True`). Active landed-cost service products are `id=2..5` (`landed_cost_ok=True`, `split_method_landed_cost='by_current_cost_price'`).
- **All 11 Sample Products (`id=1, 10..19`):**
  - All are `type='consu'`, `is_storable=True`, UoM `Units` (note: client data specifies `ROLL`), Purchase UoM `Units`, with `seller_ids` matching `02_Products.csv` USD prices.
  - **Selling Prices Missing:** Only `CFLP350MM(B)` (`id=1`) has `list_price = 750.00` MUR; the other 10 products (`id=10..19`) have default `list_price = 1.00` MUR.
  - **Corrupted AVCO Costs (due to inverted USD rate):**
    - Pre-LC receipt SVLs (`id=1..11`) were valued at `USD / 49.23` (total `730.32 MUR` instead of `1,770,017.39 MUR`).
    - Post-LC AVCO `standard_price` values (`15.78`–`57.94 MUR` for cling film; `1.57`–`5.90 MUR` for tape) reflect **only** the allocated landed cost (`~56.83 MUR/roll` for `CFLP350MM(B)`? Wait: `44.76 MUR` LC + `0.21 MUR` base = `44.97 MUR/roll`) instead of `~556.75 MUR/roll`!

### 3.4 UC2 Transactions (`S00001`, `WH/OUT/00001`)
- **`S00001` (`id=1`):** Customer `RT Knits Ltd` (`credit_limit=100,000.00`, `use_partner_credit_limit=True`, `credit=0.0`), created by `Jean-Luc (Sales Rep)`.
  - Line: `10 x CFLP350MM(B)` @ `600.00 MUR` untaxed (`6,000.00` + `15%` VAT `900.00` = `6,900.00 MUR`).
  - Workflow state: `sale` (`margin_approved=True` by `Marc (BDM)`, `peer_reviewed_by=Priya (Sales Peer)`, `credit_override_approved=False`).
  - **Historical Data Distortion:** At `13:08:42`, Chatter logged `"LOW-MARGIN HOLD: Gross margin is 6.67%"` (meaning cost was ~`560.00 MUR`). However, at `14:43:02.571577` when `WH/IN/00001` ran with the inverted USD rate, `S00001` line's `purchase_price` was overwritten to **`0.211253 MUR`**, changing stored `margin` to **`5,997.89 MUR` (`99.96%`)**!
  - **Incomplete O2C Cycle:** `WH/OUT/00001` is still in `assigned` (not validated/delivered), and `invoices` is `[]` (no customer invoice created).
  - **No Credit-Hold / Non-Exception Test Evidence:** Only one SO exists (`S00001`), which tested the margin-hold + BDM approval + peer-review path; no tested SO exists for `>=16%` direct pass, SoD self-approval block, or credit-limit block/override.

### 3.5 UC4 Transactions (`P00002`, `P00003`, `WH/IN/00001`, `WH/IN/00002`, `LC/2026/0001`)
- **`P00002` (LINPAC, `ref='14485'`):** `state='purchase'`, `USD 27,528.00` (0% tax), `WH/IN/00001` `done` (`2026-12-02 14:43:03`), `04_CoLoaded_Import_Documents.pdf` attached (`id=526`).
  - `aw_import_ref='LP02JU26'`, `aw_vessel_name='CCNI ANDES Voy 629S'`, `aw_bl_number='JC202607036'`, `aw_container_no='MNBU4027030'` (**missing seal `ML-CN7951038`**), `aw_port_eta=2026-08-09`, `aw_store_ets=2026-08-25`.
  - Blank fields: `payment_term_id`, `incoterm_id`, `aw_tradenet_boe`, `aw_maccs_release`, `aw_env_permit_expiry`.
  - Vendor bills: `[]` (none created).
- **`P00003` (Ginnva, `ref='14486'`):** `state='purchase'`, `USD 8,426.04` (0% tax), `WH/IN/00002` `done` (`2026-12-02 14:43:27`), `attachments=[]`.
  - `aw_import_ref='GV01JU26'`, `aw_vessel_name='CCNI ANDES Voy 629S'`, `aw_bl_number='JC202607036'`, `aw_container_no='MNBU4027030'` (**missing seal `ML-CN7951038`**), **`aw_port_eta=False` (missing)**, `aw_store_ets=2026-08-26`.
  - Blank fields: `payment_term_id`, `incoterm_id`, `aw_tradenet_boe`, `aw_maccs_release`, `aw_env_permit_expiry`.
  - Vendor bills: `[]` (none created).
- **`LC/2026/0001`:** `state='done'`, pickings `['WH/IN/00001', 'WH/IN/00002']`, `split_method='by_current_cost_price'`, total `MUR 154,736.65` across 4 lines (`116,921.25 + 24,810.40 + 5,075.00 + 7,930.00`).
  - **Result:** `WH/IN/00001 = 118,474.24 MUR`, `WH/IN/00002 = 36,262.41 MUR` (`SVL id=12..55`).
  - No vendor bills exist for Aqualine Logistics Ltd (`SFI 099750`) or DDL Ltd (`7,930.00`), and `Account moves count: 0`.

---

## 4. Product, Supplier & Source Data Audit (`client_data/`)

All 8 files in `client_data/` were inspected:
1. `01_Demo_Samples.xlsx` – 11 SKUs (total PO USD `35,954.04`), selling prices blank, 2 supplier profiles.
2. `02_Products.csv` – Same 11 SKUs with dimensions, thickness/colour, `ROLL` UoM, PO qty, USD price, PO `14485`/`14486`, import refs `LP02JU26`/`GV01JU26`.
3. `03_Suppliers.csv` – LINPAC and Ginnva master details (address, phone, fax, email, USD currency, payment/delivery terms notes).
4. `04_CoLoaded_Import_Documents.pdf` (9 pages):
   - p. 1: LINPAC Commercial Invoice `LP02JU26` (`2026/7/6`), USD `27,528.00`, `30% TT before production, 70% TT against B/L copy`, `FOB Shanghai Port`.
   - p. 2: Ginnva Commercial Invoice `AW2601` (`7th July 2026`), USD `8,425.80` (14,000 rolls, 418.8 cartons).
   - p. 3: LINPAC Packing List `LP02JU26` (33 pallets, 2,712 rolls, 17,868.12 kg net, 21,441.74 kg gross).
   - p. 4: Ginnva Packing List `AW2601` (418.75 cartons + 3 pallets, 14,000 rolls, 1,896 kg net, 2,323 kg gross, 6.600 CBM).
   - p. 5: Aqualine VAT Invoice `SFI 099750` (`05/08/2026`), File `SFI340826`, ETA `09/08/2026`, House B/L `JC202607036`, Container `MNBU4027030`, G.Wt `23,764.740`, Vol `56.600`, Freight `USD 2,375.00 @ 49.23000 = MUR 116,921.25` (0%), Exempt Landing/Marine/Thc `24,810.40`, Taxable Ccs/Doc/Agency `5,075.00` + `15% VAT 761.25` = Net Invoice **MUR `147,567.90`**.
   - p. 6: JC Link B/L `JC202607036` (`2026/07/24`), Vessel `CCNI ANDES 629S`, Container/Seal `MNBU4027030/ML-CN7951038/40' NOR/452PACKAGES/23764.74KGS/56.60CBM`.
   - p. 7: AW PO `14485` (`9 June 2026`, signed `15 June 2026`) to LINPAC, USD `27,528.00`, `FOB`, `50% confirmation & 50% B/L presentation`, ETA `23 Aug 2026`, ETS `25 Aug 2026`.
   - p. 8: AW PO `14486` (`9 June 2026`, signed `16 June 2026`) to Ginnva, USD `8,426.04`, ETA `23 Aug 2026`, ETS `26 Aug 2026`.
   - p. 9: Aqualine Estimate (`23.07.26`), `ROE 49.330`, Total Excl VAT `147,082.15`, Total `147,843.40`.
5. `05_Cost_Apportionment.xlsx` – Allocation by USD value (`27,528.00 / 35,954.04` = `76.5644%` vs `8,426.04 / 35,954.04` = `23.4356%`) across Freight `116,921.25`, Non-VAT `24,810.40`, VAT-excl Agency/Other `5,075.00`, VAT `761.25`, Transport DDL `7,930.00`, Duty `0`. Total Excl VAT = `154,736.65` (`118,473.21` LINPAC / `36,263.44` Ginnva).
6. `06_Receiving_and_Quality_Example.pdf` – 7 receiving & quality criteria + scope clarification (no automated sampling % or BDM QC hold/release needed) + July 2025 RT Knits PO `94651` return example (15 rolls greyish vs white heatseal plotter paper; 14 rolls collection requested).
7. `07_Package_Notes.pdf` – Documents coverage, missing client data (3–5 customer profiles, selling prices, Sage supplier codes, full manufacturer SKUs, current stock/bins, inland transport invoice, completed receiving record, AW Property), and original document discrepancies.
8. `08_Quality_Photo_PO94651.png` – Customer comparison photo ("OK" white vs "Not ok" greyish).

### Product & Supplier Comparison Gaps
- **UoM Mismatch:** All 11 SKUs use `Units` in Odoo vs `ROLL` in `02_Products.csv` / POs.
- **LINPAC Vendor Codes:** `product.supplierinfo.product_code` is blank (per `02_Products.csv`, LINPAC prints no separate SKU); Ginnva `supplier_model` (`339C`, `529C`, `822A`) is populated on `product.supplierinfo`.
- **Supplier Master Gaps:**
  - LINPAC & Ginnva: Missing Sage account codes, BRN, VAT, and configured payment/delivery terms; `credit_limit = 50,000.00` set on all 4 suppliers.
  - Aqualine Logistics Ltd (`id=13`): Missing address (`3rd Floor Fon Sing Building, Edith Cavell Street, Port Louis 11302`), BRN (`C06022047`), phone, email, website.
  - DDL Ltd (`id=14`): Name only; no BRN, VAT, address, or contact details.
  - RT Knits Ltd (`id=10`): Only customer in DB; `credit_limit = 100,000.00`, missing BRN, VAT, address, sales rep assignment, district.

---

## 5. Financial & Source Discrepancies (Do Not Silently Resolve)

1. **GINNVA PO vs. Commercial Invoice Difference (USD 0.24):**
   - PO `14486`, `01_Demo_Samples.xlsx`, `02_Products.csv`, `05_Cost_Apportionment.xlsx`, and Odoo `P00003` use **USD 8,426.04** (`1,200` rolls of Washi Tape `822A` @ `USD 0.6802/roll` = `USD 816.24`).
   - Ginnva Commercial Invoice `AW2601` (`04_CoLoaded_Import_Documents.pdf` p. 2) bills `25 cartons` (`1,200` rolls) @ `USD 32.64/ctn` (`0.6800/roll`) = **USD 816.00**, giving invoice total **USD 8,425.80** (`-USD 0.24`).
   - Requires client decision on whether to retain PO valuation (`8,426.04`) or adjust vendor bill/variance to match `AW2601` (`8,425.80`).

2. **LINPAC Payment-Term Discrepancy:**
   - AW PO `14485` (`p. 7`) states: **`50% confirmation & 50% B/L presentation`**.
   - LINPAC Commercial Invoice `LP02JU26` (`p. 1`) states: **`30% TT before production, 70% TT against B/L copy`**.
   - Neither term is configured in `account.payment.term` or on partner `id=11` / PO `P00002`. Client confirmation required.

3. **Aqualine Freight Invoice (`SFI 099750`) & Exchange Rate (`49.23`):**
   - Estimate (`p. 9`, `23.07.26`) used provisional ROE `49.330` (Total MUR `147,843.40`).
   - Final VAT Invoice `SFI 099750` (`p. 5`, `05/08/2026`) used actual ROE **`49.23000`** (`1 USD = 49.23 MUR`): Exempt Freight `116,921.25` + Exempt Port/Landing/THC `24,810.40` + Taxable Ccs/Doc/Agency `5,075.00` + `15%` VAT `761.25` = **MUR `147,567.90`** (`146,806.65` excl. VAT).
   - In Odoo (`res.currency.rate` `id=1`), `rate = 49.23` was entered inverted (`1 MUR = 49.23 USD`), causing USD POs to be valued at `1/49.23` of their true MUR value. Also, no Aqualine vendor bill exists in Odoo.

4. **DDL Inland Transport Expense (MUR 7,930.00) & Missing Supporting Document:**
   - `05_Cost_Apportionment.xlsx` includes `Transport Cost - DDL LTD = MUR 7,930.00`, and Odoo `LC/2026/0001` includes `Inland Container Transport = 7,930.00`.
   - `07_Package_Notes.pdf` explicitly states the supporting DDL invoice is **not included** (and whether `7,930.00` is VAT-excl or VAT-incl / whether DDL is VAT-registered is unverified).

5. **Excel vs. Odoo Landed-Cost Allocation Difference (MUR 1.03):**
   - `05_Cost_Apportionment.xlsx` allocates **MUR 118,473.21** (`76.5644%`) to LINPAC and **MUR 36,263.44** (`23.4356%`) to Ginnva.
   - Odoo `LC/2026/0001` allocates **MUR 118,474.24** (`76.5651%`) to `WH/IN/00001` and **MUR 36,262.41** (`23.4349%`) to `WH/IN/00002` — a **MUR 1.03 shift**.
   - **Root Cause:** Because the USD rate was inverted (`1 USD = 0.0203128 MUR`), Odoo rounded each stock move's `former_cost` (`SVL 1..11`) to 2 decimal places on tiny MUR amounts (total `559.17` vs `171.15`, e.g. `6.62` instead of `16,039.13`), magnifying rounding drift in `by_current_cost_price` plus per-line penny rounding across 44 adjustment lines. Fixing the USD rate to `1 USD = 49.23 MUR` eliminates the scale distortion.

---

## 6. Critical Bugs Summary

1. **[CRITICAL] Inverted USD Exchange Rate (`res.currency.rate` `id=1`):** `rate = 49.23` instead of `0.020312817387771687` (`1 / 49.23`). All USD receipts (`P00002`, `P00003`), SVLs (`1..11`), AVCO costs, and `S00001` current margin (`99.96%`) are financially invalid.
2. **[CRITICAL] UC2 Margin Guardrail Bypass & Chatter HTML Escaping (`aw_mauritius_uc2`):** Order lines can be modified after BDM approval or while in `peer_review`, and `action_draft` does not reset `margin_approved` / `credit_override_approved` / `peer_reviewed_by`; Chatter notes display raw `<b>` HTML tags.
3. **[HIGH] Over-Privileged Demo Users:** `Jean-Luc`, `Priya`, and `Marc` all have `Purchase / Administrator`, `Invoicing / Administrator`, and `Inventory / Administrator` inherited from `Default User Template`.
4. **[HIGH] Incomplete Backups (`scripts/backup.sh`):** SQL-only `pg_dump` omits Odoo filestore (`/var/lib/odoo/.local/share/Odoo/filestore/aw_mauritius_demo`).
5. **[HIGH] Missing UC4 Features:** No `aw_env_permit_expiry` alerts/cron, no receiving/quality inspection record on `stock.picking`, incomplete `_compute_forecast_note`, missing Seal No. (`ML-CN7951038`) and `P00003` Port ETA, and no vendor bills/customer invoices posted.
6. **[MEDIUM] Master Data & Catalog Hygiene:** Company named `My Company`, UoM `Units` instead of `ROLL`, 4 duplicate landed-cost product templates (`id=6..9`), 10 products missing selling prices (`list_price=1.0`).

---

## 7. Requirement Coverage Report (UC2 & UC4)

### 7.1 UC2 – Commercial Order-to-Cash

| Client requirement | Existing implementation | Database evidence | Test evidence | Missing work | Priority | Completion status |
| --- | --- | --- | --- | --- | --- | --- |
| **16% Gross Margin Guardrail** (hold orders `<16%`, escalate to BDM) | `action_submit_peer_review()` & `action_confirm()` in `sale_order.py` check `margin_percent < 0.16` | `S00001` Chatter logged `6.67%` hold (`13:08:42`), later corrupted to `99.96%` by inverted USD receipt | Manual run on `S00001` only; no automated tests; bypass bug on line edit/reset | Lock lines in `margin_hold`/`peer_review` or reset approvals on line edit/cancel; fix HTML escaping; fix USD rate/AVCO; add tests | Critical | **PARTIALLY IMPLEMENTED** |
| **BDM Margin Exception Approval** | `action_approve_margin_bdm()` restricted to `group_sale_manager`, sets `margin_approved`, `margin_approved_by`, moves to `peer_review` | `S00001` shows `margin_approved=True`, `margin_approved_by=Marc (BDM)` | Manual run on `S00001` only; no automated tests | Prevent self-approval if BDM created order; reset on cancel/line edit; add negative/permission tests | High | **PARTIALLY IMPLEMENTED** |
| **Mandatory Peer Review & Segregation of Duties** | `action_confirm()` requires `state == 'peer_review'` and `create_uid != env.user`, sets `peer_reviewed_by` | `S00001` created by `Jean-Luc`, confirmed by `Priya` (`peer_reviewed_by=Priya`) | Positive path seen on `S00001`; self-approval block and `>=16%` direct path not evidenced in DB/tests | Test self-approval block, `>=16%` path, and restrict `Default User Template` / user permissions; add automated tests | High | **PARTIALLY IMPLEMENTED** |
| **Customer Credit Limit Check & BDM/MD Override** | `action_confirm()` checks `partner.credit + order.amount_total > partner.credit_limit`; `action_approve_credit_override()` sets flag | `RT Knits Ltd` has `credit_limit=100,000`; `S00001` is `6,900` (`credit_override_approved=False`) | **None** — credit limit was never exceeded or overridden | Include unbilled confirmed SOs & currency conversion; enforce delivery hold on `stock.picking` if exceeded; test block & override | High | **IMPLEMENTED BUT NOT TESTED** |
| **Sales Pricing & Customer Master Profiles** (3–5 customers with BRN/VAT/credit/rep, selling prices) | `RT Knits Ltd` (`credit_limit=100,000`) and `CFLP350MM(B)` (`list_price=750.0`) only | `10` of `11` products have `list_price=1.0`; only 1 customer exists (no BRN/VAT/rep) | N/A | Obtain client selling prices, price tiers/discounts, and 3–5 customer profiles (or use explicitly labelled demo assumptions after client check) | High | **BLOCKED BY MISSING CLIENT INFORMATION** |
| **End-to-End O2C Delivery & Customer Invoicing** | Standard Odoo `sale_management` + `account` (`l10n_mu_account`) | `WH/OUT/00001` stuck in `assigned`; `0` invoices (`account.move` count = `0`) | N/A | Validate delivery `WH/OUT/00001`, generate/post customer invoice, test credit exposure update | Medium | **NOT IMPLEMENTED** |

### 7.2 UC4 – Foreign Procurement & Customs Tracking

| Client requirement | Existing implementation | Database evidence | Test evidence | Missing work | Priority | Completion status |
| --- | --- | --- | --- | --- | --- | --- |
| **Multi-Currency USD Purchasing & Accurate Valuation** | Standard `purchase_stock`, `USD` currency active | `P00002` (`27,528 USD`), `P00003` (`8,426.04 USD`); **inverted USD rate (`49.23` instead of `0.0203128`)** corrupted SVLs `1..11` | Failed financial accuracy check (`730.32 MUR` instead of `1.77M MUR`) | Fix `res.currency.rate` to `1 / 49.23` (`company_rate = 49.23`) in working copy DB and replay PO receipts & landed cost | Critical | **PARTIALLY IMPLEMENTED** |
| **Co-Loaded Import & Customs Milestone Tracking** | 9 fields on `purchase.order` + **Import & Customs Tracking** tab (`aw_mauritius_uc4`) | `P00002` & `P00003` populated with Vessel/BL/Container; missing Seal `ML-CN7951038`, `P00003` Port ETA, BOE, MACCS, Env Permit | Fields stored in DB; no search filters or view/workflow tests | Add Seal No. & `P00003` ETA; add demo/client BOE, MACCS, Env Permit values; add container/BL tree & search filters | High | **PARTIALLY IMPLEMENTED** |
| **Environmental Permit Expiry Alerts** | Only `aw_env_permit_expiry` Date field exists | Both POs have `aw_env_permit_expiry = False`; no `ir.cron` or alert logic | **None** | Implement scheduled expiry check (`ir.cron` / activity / form warning banner) and test with sample expiry date | Medium | **NOT IMPLEMENTED** |
| **Import Forecasting Helper (2-wk/1-mo buffer + 1.3x Nov-Dec peak)** | `aw_product_class`, `aw_peak_season`, `aw_forecast_note` on `purchase.order` | Both POs show static string `"Lead time + 14 days safety buffer \| Seasonal factor: 1.0x (Standard)"` | Computed field renders; ignores `date_planned` | Use `date_planned` / lead time to compute actual target order/arrival buffer dates & peak-adjusted qty note; add tests | Medium | **PARTIALLY IMPLEMENTED** |
| **Shared-Container Landed Cost Apportionment** | Standard `stock_landed_costs` (`by_current_cost_price`) | `LC/2026/0001` (`done`) split `154,736.65 MUR` across `WH/IN/00001` (`118,474.24`) & `WH/IN/00002` (`36,262.41`) | Executed once, but shifted `1.03 MUR` vs Excel (`118,473.21` / `36,263.44`) due to inverted USD rate | Replay `LC/2026/0001` with corrected USD rate (`49.23`) and verify exact alignment with `05_Cost_Apportionment.xlsx` | Critical | **PARTIALLY IMPLEMENTED** |
| **Vendor Code Mapping & Master Data** | `product.supplierinfo` configured for all 11 SKUs; Ginnva `339C/529C/822A` mapped | LINPAC `product_code` blank; UoM is `Units` instead of `ROLL`; duplicate templates `id=6..9` | Verified in DB | Fix UoM (`ROLL` vs `Units` check), clean up duplicate templates `id=6..9`, add BRN/VAT/contacts for suppliers & `AW Wong Ltd` | Medium | **PARTIALLY IMPLEMENTED** |
| **Vendor Bills & Accounting Integration** | `l10n_mu_account` & `15%` purchase tax exist | `0` vendor bills (`account.move` count = `0`); missing Aqualine `SFI 099750` & DDL `7,930` bills | **None** | Confirm Ginnva `$0.24` variance, LINPAC payment terms (`50/50` vs `30/70`), & DDL invoice; create & post vendor bills | High | **BLOCKED BY MISSING CLIENT INFORMATION** |
| **Receiving & Quality Inspection Criteria + Historical Return Example** | **No implementation** in `aw_mauritius_uc4` or `stock.picking`; `WH/IN/00001` & `00002` have empty `note` & `0` attachments | `0` inspection records or quality photos in DB | **None** | Add Receiving & Quality checklist fields/tab on `stock.picking` (7 criteria from `06_Receiving_and_Quality_Example.pdf`), attach sample/photo for RT Knits PO `94651` return demo | High | **NOT IMPLEMENTED** |
| **Import Documents Attachment & Tracking** | Chatter attachment on `P00002` (`04_CoLoaded_Import_Documents.pdf`) | Attached on `P00002` (`id=526`), missing on `P00003` & `LC/2026/0001` | Attachment exists in filestore | Attach/link import docs on `P00003` and `LC/2026/0001`; verify filestore backup | Low | **PARTIALLY IMPLEMENTED** |

---

## 8. Recommended Implementation Order (For Stage 2 Onward)

1. **Backup & Safe Working Database Setup (Prerequisite):**
   - Enhance `scripts/backup.sh` to archive **both** `pg_dump` SQL and the Odoo filestore (`/var/lib/odoo/.local/share/Odoo/filestore/aw_mauritius_demo`).
   - Take a full verified backup of the current state.
   - Clone `aw_mauritius_demo` into a separate working/test database (e.g., `aw_mauritius_work`) so financial corrections and transaction replays are validated safely before touching or promoting the demo database.
   - Commit the current baseline `addons/` and documentation to Git so history is preserved before edits.

2. **Client Clarifications / Explicit Demo Assumptions:**
   - Resolve or document explicit demo assumptions for: Ginnva USD `0.24` difference (`8,426.04` vs `8,425.80`), LINPAC payment terms (`50/50` vs `30/70`), DDL `7,930` supporting invoice/VAT status, selling prices for the 10 remaining products, 2–4 additional customer profiles, and sample BOE / MACCS / Env. Permit dates.

3. **Master Data & Security Hygiene Fixes (in working DB):**
   - Fix `USD` `res.currency.rate` to `rate = 1 / 49.23` (`company_rate = 49.23`, `2026-08-05`).
   - Update `res.company` (`AW Wong Ltd`, address, VAT `VAT20169109`, BRN `C07019085`) and supplier/customer partner records (`Aqualine`, `DDL`, `LINPAC`, `Ginnva`, `RT Knits`).
   - Fix `Default User Template` (`id=3`) and remove over-privileged `Purchase/Inventory/Invoicing Admin` groups from `Jean-Luc`, `Priya`, and `Marc`.
   - Clean up duplicate product templates (`id=6..9`), configure UoM (`ROLL`) and demo selling prices (`list_price`) so margins are realistic (`>16%` and `<16%` test cases).

4. **Custom Module Enhancements & Bug Fixes:**
   - **`aw_mauritius_uc2`:** Fix Chatter `Markup`, prevent guardrail bypass (lock/reset approvals on line edit or `action_draft`), prevent BDM self-approval on own orders, refine credit-limit check (include `credit_to_invoice`, currency conversion, and delivery hold on `stock.picking`), and add automated Odoo tests.
   - **`aw_mauritius_uc4`:** Add `aw_env_permit_expiry` scheduled alert (`ir.cron` + form warning), enhance `_compute_forecast_note` to calculate buffer dates from `date_planned` and peak factor, add Container/B/L search filters, add Receiving & Quality Inspection checklist on `stock.picking` (7 criteria from `06_Receiving_and_Quality_Example.pdf`), and add automated Odoo tests.

5. **Financial Transaction Replay & End-to-End Verification (in working DB):**
   - Replay UC4 (`P00002`, `P00003` with Seal No. `ML-CN7951038` & ETA `2026-08-09`, `WH/IN/00001`, `WH/IN/00002`, `LC/2026/0001`) under the corrected `49.23` USD rate; verify SVLs, AVCO unit costs, and `05_Cost_Apportionment.xlsx` alignment; post vendor bills (`LINPAC`, `Ginnva`, `Aqualine`, `DDL`).
   - Replay/test all UC2 scenarios (`>=16%` direct pass, `<16%` BDM hold + approval, SoD self-approval block, line-edit bypass block, credit limit block + override, delivery validation, customer invoicing).
   - Run automated test suite, verify zero errors in Odoo logs, and prepare the final client demo database and backup.

# AW Mauritius — Odoo 20.0 Migration Test Report

**Test Date:** 2026-12-03  
**Branch Tested:** `migration/odoo-20`  
**Isolated Test Harness:** Ephemeral `odoo:20.0` + `postgres:16` Docker containers (`--rm`, `--network aw_test_net20`), mounting `./addons:/mnt/extra-addons:ro` and `./odoosh_package/addons:/mnt/extra-addons:ro` with `PYTHONDONTWRITEBYTECODE=1`.  
**Existing Odoo 18 Environment:** Untouched (`aw_odoo` `odoo:18.0`, `aw_postgres`, `aw_mauritius_demo`, `aw_mauritius_work`).

---

## 1. Tested Environment Versions

| Component | Observed Version |
| --- | --- |
| **Odoo Server** | `Odoo 20.0-20261123` (`docker.io/library/odoo:20.0`) |
| **Python Runtime** | `Python 3.12.3` |
| **Database Engine** | `PostgreSQL 16.16` (`Debian 16.16-1.pgdg13+1`) |

---

## 2. Static, Installation & Upgrade Validation Results

| Check | Scope | Result | Status |
| --- | --- | --- | --- |
| **Python Syntax Check** | All 15 `.py` files under `addons/` (`ast.parse`) | 15 / 15 valid, 0 syntax errors | **PASSED** |
| **XML Syntax & RNG Validation** | All 8 `.xml` files + Odoo 20 view/security/data load | Loaded cleanly during Odoo 20 install & upgrade | **PASSED** |
| **CSV Access Validation** | `addons/aw_mauritius_uc4/security/ir.access.csv` | 4 rows (`ir.access` schema) loaded cleanly | **PASSED** |
| **Manifest Validation** | `aw_mauritius_uc2` & `aw_mauritius_uc4` (`20.0.2.0.0`) | Dependencies & `author` verified, zero manifest warnings | **PASSED** |
| **Independent UC2 Install** | `db_uc2`: `-i aw_mauritius_uc2 --test-tags /aw_mauritius_uc2` | `0 failed, 0 error(s) of 7 tests` (5 UC2 + 2 `web`) | **PASSED** |
| **Independent UC4 Install** | `db_uc4`: `-i aw_mauritius_uc4 --test-tags /aw_mauritius_uc4` | `0 failed, 0 error(s) of 6 tests` (4 UC4 + 2 `web`) | **PASSED** |
| **Combined Install** | `db_combined`: `-i aw_mauritius_uc2,aw_mauritius_uc4` | `0 failed, 0 error(s) of 11 tests` | **PASSED** |
| **Module Upgrade (`-u`)** | `db_combined`: `-u aw_mauritius_uc2,aw_mauritius_uc4` | `0 failed, 0 error(s) of 9 tests` | **PASSED** |
| **Phase 5 Workflow Suite** | `db_phase5`: `-i aw_mauritius_uc2,aw_mauritius_uc4 --test-tags /aw_mauritius_uc2,/aw_mauritius_uc4` | `0 failed, 0 error(s) of 12 tests` (5 UC2 + 5 UC4 + 2 `web`) | **PASSED** |
| **Odoo.sh Package Verification** | `db_pkg_verify`: mounted `odoosh_package/addons` | `0 failed, 0 error(s) of 12 tests` (5 UC2 + 5 UC4 + 2 `web`) | **PASSED** |

---

## 3. Business Workflow Test Results

### 3.1 UC2 (`addons/aw_mauritius_uc2/tests/test_uc2_workflow.py`)

| Test Case | Business Scenario Verified | Status |
| --- | --- | --- |
| `test_01_high_margin_peer_review_and_sod` | Margin > 16% (`28.57%`) stays `draft`, submits to `peer_review`, blocks Rep self-confirm (`UserError`), Peer confirms (`sale`), assigns stock, validates outgoing delivery (`state == 'done'`). | **PASSED** |
| `test_02_low_margin_auto_hold_bdm_approve_and_bypass_blocked` | Margin < 16% (`9.09%`) auto-holds (`margin_hold`), blocks Rep & Peer from `action_approve_margin_bdm()`, blocks Peer confirm while held, BDM approves (`peer_review`, `margin_approved_by`, `margin_approved_at`), price drop resets `margin_approved` and re-holds, BDM re-approves & Peer confirms. | **PASSED** |
| `test_03_credit_limit_block_and_override` | Projected exposure > `credit_limit` (`7,000 > 5,000`) blocks Peer confirmation and Rep override attempts until BDM approves credit override, then confirms. | **PASSED** |
| `test_04_peer_cannot_self_confirm_and_delivery_hold_blocks` | Blocks Peer self-confirmation (`Segregation of Duties Violation`); blocks outgoing `stock.picking.button_validate()` (`Account Delivery Hold`) when exposure (`3,500`) exceeds lowered limit (`2,000`); validates delivery to `done` after BDM credit override. | **PASSED** |
| `test_05_rpc_bypass_and_line_recompute_odoo20` | Blocks direct `create()` in `sale` or with `margin_approved=True`; blocks `write()` on protected approval fields and `state='sale'`/`'sent'` and `action_quotation_send()` while held; recomputes spoofed line `margin`/`margin_percent`; resets `margin_approved` on Odoo 20 `tax_ids` & `product_uom_id` edits. | **PASSED** |

### 3.2 UC4 (`addons/aw_mauritius_uc4/tests/test_uc4_procurement.py`)

| Test Case | Business Scenario Verified | Status |
| --- | --- | --- |
| `test_01_supplier_cross_reference_no_fabrication` | Verifies Ginnva supplier code (`339C`), internal SKU (`TEST-TAPE`), missing LINPAC supplier code (`False` without fabrication), and LINPAC PO QWeb HTML rendering (`-` and `LINCLAIR PVC cling film test`). | **PASSED** |
| `test_02_env_permit_expiry_alert_and_cron` | Verifies `expiring_soon` status, runs `aw_mauritius_uc4.ir_cron_aw_env_permit_expiry` (`cron.ir_actions_server_id.run()`), verifies zero duplicate `activity_ids` and zero duplicate Chatter `message_ids` on second run, and verifies transition to `expired` triggers an `EXPIRED` alert. | **PASSED** |
| `test_03_import_forecast_formula` | Verifies `14d` conventional / `30d` compostable buffers, `1.3x` peak multiplier, and live subtraction of `stock.quant` available stock (`100.0`) and confirmed incoming PO quantity (`60.0`). | **PASSED** |
| `test_04_multi_company_forecast_and_po_report_odoo20` | Verifies `ir.access` multi-company isolation (`AccessError` for Subsidiary B user reading Company A forecast) and Ginnva QWeb PO report HTML rendering (`339C`, `GINNVA masking tape test`, container `MNBU4027030`). | **PASSED** |
| `test_05_customs_receiving_qc_stock_and_landed_cost` | Creates shared-container (`MNBU4027030`) USD POs for LINPAC & Ginnva, verifies customs milestone fields and `aw_customs_pending_note`, confirms POs, records all 7 Receiving QC criteria, validates receipts (`done`, `qty_available` increased), and computes/validates shared `stock.landed.cost` (`500.0` split across both receipts, `state == 'done'`). | **PASSED** |

---

## 4. Failed Items, Known Limitations & Not-Tested Items

### Failed Items
- **None** in the final migration state (`0 failed, 0 error(s)` across all runs after final edits).

### Known Limitations
- **Fresh Odoo 20 DB vs. Legacy Odoo 18 DB In-Place Upgrade:** Automated tests ran against freshly initialized Odoo 20 databases (matching the client's fresh Odoo.sh `20.0` branches). An in-place upgrade of an existing Odoo 18 PostgreSQL database (such as `aw_mauritius_work`) requires Odoo's database migration scripts (`ir.model.access` → `ir.access`, `res.groups.privilege`) prior to `-u aw_mauritius_uc2,aw_mauritius_uc4`.
- **`markdown2` Optional Dependency Notice:** Odoo 20's core `mail` controller logs `WARNING ... markdown2 is not installed, markdown will not be rendered` inside the stock `odoo:20.0` container (unrelated to UC2/UC4).

### Not-Tested Items (Remaining for Odoo.sh `loa-dev` / `staging`)
- **Live Interactive Browser Clicks on Odoo 20 ("Frost" UI):** Form/list views and QWeb HTML rendering were validated by Odoo 20's server/RNG validator and automated test suite, but interactive browser visual inspection on Odoo 20's Odoo.sh web client has not yet been performed (planned upon deployment to `loa-dev`).
- **Odoo.sh CI/CD Build & Production Database Neutralization:** Actual Odoo.sh `loa-dev` and `staging` builds on `aw-wintegra` will be verified after authorized push to `mahsee-wintegra/AW`.

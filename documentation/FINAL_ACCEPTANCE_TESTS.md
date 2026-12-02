# Final Acceptance Tests Matrix – AW Mauritius (Odoo 18.0)

**Database Tested:** `aw_mauritius_work`  
**Test Date:** 2026-12-02  
**Test Methods:** Odoo 18 Automated Test Runner (`--test-tags /aw_mauritius_uc2,/aw_mauritius_uc4`), Odoo Shell User-Session Replay, QWeb PDF Generation, and Playwright MCP Browser Verification.

---

## 1. Automated & Regression Test Matrix

| Test ID | Requirement | Procedure | Expected Result | Actual Result | Pass/Fail | Evidence Location |
| --- | --- | --- | --- | --- | --- | --- |
| **INF-01** | Docker services, DB & filestore backups | Checked `docker compose ps`, executed `backup_full.sh`, verified `MANIFEST.txt` SHA-256 & `aw_mauritius_work` restore. | `aw_odoo` & `aw_postgres` healthy; SQL + filestore archives valid. | Containers up; `17 MB` SQL + `4.5 MB` tar (`862` entries) SHA-256 `OK`. | **PASS** | [backup_full.sh](file:///workspaces/aw-mauritius-odoo-assessment/scripts/backup_full.sh) |
| **CUR-01** | USD/MUR Rate `1 USD = 49.23 MUR` | Corrected `res.currency.rate` (`0.0203128...`) on `2026-08-05`; ran `usd._convert()` for `1`, `100`, `2375`. | `49.23`, `4923.00`, `116921.25` MUR. | Exact outputs: `49.23`, `4923.0`, `116921.25` MUR. | **PASS** | [STAGE_2_DATA_AND_CURRENCY.md](file:///workspaces/aw-mauritius-odoo-assessment/documentation/STAGE_2_DATA_AND_CURRENCY.md) |
| **UC4-01** | 11 Sample Products & Master Suppliers | Verified 11 SKUs vs `02_Products.csv`, archived 4 duplicates, verified 4 suppliers & `ROLL` PO UoM. | Exact SKUs, prices, Ginnva codes (`339C/529C/822A`), no fabricated LINPAC codes. | Verified 11 active SKUs, 4 LC services, 4 suppliers, `ROLL` PO UoM. | **PASS** | [uc4_product_catalog.png](file:///workspaces/aw-mauritius-odoo-assessment/documentation/evidence/uc4_product_catalog.png) |
| **UC4-02** | Supplier Cross-Ref & PO PDFs | Automated `test_01_supplier_cross_reference_no_fabrication` + rendered `P00002` & `P00003` QWeb PDFs. | Ginnva PDF prints `339C/529C/822A`; LINPAC prints `-`; container/seal shown. | `P00002` (`41,205 B`) & `P00003` (`42,084 B`) PDFs verified; automated test passed. | **PASS** | [test_uc4_procurement.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/tests/test_uc4_procurement.py) |
| **UC4-03** | Customs, Shared Shipment & Chatter | Inspected `P00002` & `P00003` tracking tab & Chatter attachments in shell & Playwright UI. | Container `MNBU4027030`, Seal `ML-CN7951038`, B/L `JC202607036`, PDF attached on both. | All fields & Chatter PDFs present; pending BOE/MACCS/Permit flagged. | **PASS** | [uc4_customs_tracking_p00002.png](file:///workspaces/aw-mauritius-odoo-assessment/documentation/evidence/uc4_customs_tracking_p00002.png) |
| **UC4-04** | Env. Permit Expiry Reminder Cron | Automated `test_02_env_permit_expiry_alert_and_cron` (10-day expiry -> run cron twice). | Status `expiring_soon`, Chatter alert & 1 deduplicated activity created. | Passed (`0` errors, no duplicate activity on 2nd run). | **PASS** | [test_uc4_procurement.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc4/tests/test_uc4_procurement.py) |
| **UC4-05** | Import Forecast Formula & Advisor UI | Automated `test_03_import_forecast_formula` + verified 11 live records in Playwright UI. | 14d/30d buffer & 1.3x peak calculated; missing vs demo assumptions marked. | `CFLP350MM(B)` = `1,182.50` reorder (live after 5-unit delivery); automated test passed. | **PASS** | [uc4_import_forecast_advisor.png](file:///workspaces/aw-mauritius-odoo-assessment/documentation/evidence/uc4_import_forecast_advisor.png) |
| **UC4-06** | Shared Landed Cost & Aqualine Bill | Replayed `WH/IN/00011` & `00012`, validated `LC/2026/0005`, posted `BILL/2026/08/0001` (`SFI 099750`). | Split matches Excel (`118,473.21` / `36,263.44`); Aqualine `147,567.90` posted without double-counting. | Exact `118,473.21` / `36,263.44` split; `110100 = 1,924,754.30`; `CFLP350MM(B) AVCO = 556.75`. | **PASS** | [uc4_landed_cost_lc0005.png](file:///workspaces/aw-mauritius-odoo-assessment/documentation/evidence/uc4_landed_cost_lc0005.png) |
| **UC2-01** | Normal Quotation >= 16% Margin | Jean-Luc creates `S00015` via Demo Pricelist (`750.00`, `25.77%`) & submits; + `test_01`. | Enters `peer_review` without BDM hold. | `S00015` entered `peer_review` (`25.77%`); `test_01` passed. | **PASS** | [test_uc2_workflow.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc2/tests/test_uc2_workflow.py) |
| **UC2-02** | Low-Margin Auto Hold (< 16%) | Jean-Luc creates `S00016` (`600.00`, `7.21%`) + `test_02` (incl. price-drop bypass attempt). | Automatically enters `margin_hold`; lowering price resets `margin_approved`. | `S00016` auto-held at `7.21%`; bypass attempt re-held in `test_02`. | **PASS** | [test_uc2_workflow.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc2/tests/test_uc2_workflow.py) |
| **UC2-03** | BDM Margin Exception Approval | Marc approves `S00016` (`action_approve_margin_bdm`); Jean-Luc & Priya blocked. | Moves to `peer_review`, records `Marc (BDM)` + timestamp + Chatter. | `S00016` approved by Marc; Rep & Peer blocked with `UserError`. | **PASS** | [uc2_sales_order_s00016.png](file:///workspaces/aw-mauritius-odoo-assessment/documentation/evidence/uc2_sales_order_s00016.png) |
| **UC2-04** | Segregation of Duties (Self-Confirm Block) | Jean-Luc attempts `action_confirm()` on `S00015` + `test_04` Peer self-confirm check. | Server-side `UserError` rejection. | Both Jean-Luc & self-creating Peer rejected on server side. | **PASS** | [test_uc2_workflow.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc2/tests/test_uc2_workflow.py) |
| **UC2-05** | Peer Validation, SO & Delivery | Priya confirms `S00015`, `S00016`, `S00017`; `WH/OUT/00021` validated (`5` rolls). | Sales Order confirmed, `peer_reviewed_by=Priya`, `WH/OUT/...` created & delivered. | `S00015–17` confirmed; `WH/OUT/00021` `done` (`1,260 -> 1,255` stock). | **PASS** | [uc2_sales_order_s00016.png](file:///workspaces/aw-mauritius-odoo-assessment/documentation/evidence/uc2_sales_order_s00016.png) |
| **UC2-06** | Credit-Limit Block, Override & Delivery Hold | `S00017` (`7,500 > 5,000` limit) blocked for Priya -> Marc overrides -> Priya confirms; + `test_03` & `test_04`. | Confirmation & picking validation blocked unless `credit_override_approved`. | Confirmation blocked, override by Marc logged, `test_03` & `test_04` passed. | **PASS** | [test_uc2_workflow.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc2/tests/test_uc2_workflow.py) |
| **UI-01** | Playwright MCP Browser Verification | Logged into `aw_mauritius_work`, navigated POs `P00002`/`P00003`, Forecast, `LC/2026/0005`, Products, `S00016`. | Screens load with zero JS/XML errors and render custom fields/badges/tabs. | All 6 screens loaded cleanly; screenshots saved. | **PASS** | [evidence/](file:///workspaces/aw-mauritius-odoo-assessment/documentation/evidence) |

---

## 2. Combined Odoo Automated Suite Run Output

Command executed:
`docker exec aw_odoo odoo -d aw_mauritius_work --http-port 8079 --test-tags /aw_mauritius_uc2,/aw_mauritius_uc4 --stop-after-init`

- **`aw_mauritius_uc2`:** 4 test methods (`test_01`–`test_04`) — **0 failed, 0 errors**
- **`aw_mauritius_uc4`:** 3 test methods (`test_01`–`test_03`) — **0 failed, 0 errors**
- **Total:** **`0 failed, 0 error(s) of 7 tests`**

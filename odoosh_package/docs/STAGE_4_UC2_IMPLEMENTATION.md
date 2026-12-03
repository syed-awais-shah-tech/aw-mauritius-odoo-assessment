# Stage 4 – Complete UC2: Commercial Order-to-Cash and Margin Guardrails

**Project:** AW Mauritius Odoo 18.0 Implementation Assessment  
**Working Database:** `aw_mauritius_work` (`aw_mauritius_demo` preserved untouched)  
**Module:** `addons/aw_mauritius_uc2/` (`18.0.2.0.0`)  
**Date:** 2026-12-02

---

## 1. Root Cause of Original Low-Margin Failures

Inspection of Odoo 18's `sale_margin` (`SaleOrder._compute_margin`, `SaleOrderLine._compute_purchase_price`) and the original `aw_mauritius_uc2` revealed four compounding root causes:

1. **No Automatic Evaluation on Pricing Changes:** `action_submit_peer_review()` was the only place checking `margin_percent < 0.16`. Creating or editing low-margin quotations left them in `draft`, and editing `order_line` prices/discounts after BDM approval (`margin_approved=True`) **did not reset `margin_approved`** — allowing a Sales Rep to lower a price into negative margin (`-39.19%` reproduced in testing) while keeping `state='peer_review'` and confirming a loss-making order.
2. **Stale / Inverted Product Costs (`purchase_price`):** `sale.order.line.purchase_price` is stored (`store=True`, `readonly=False`) and only recomputes when `product_id`, `company_id`, `currency_id`, or `product_uom` changes — **not** when `product.standard_price` updates. Combined with the Stage 2 inverted USD rate (`0.21 MUR` / `44.97 MUR`), `S00001` showed `99.96%` margin instead of `7.21%`. Additionally, `purchase_price` was editable on lines by reps.
3. **Zero-Price & Float Precision Gaps:** Checking `amount_untaxed > 0` skipped `0.00`-priced loss lines (`margin < 0`), and direct `< 0.16` float comparison risked boundary precision drift.
4. **Chatter HTML Escaping & Direct `write()` Bypasses:** Passing plain strings to `message_post()` instead of `markupsafe.Markup` caused literal `<b>` tags in Chatter, and direct `write({'state': 'peer_review'})` / `_action_confirm()` were unguarded.

---

## 2. Code & Security Changes

### 2.1 Code Changes (`addons/aw_mauritius_uc2/`)
- [addons/aw_mauritius_uc2/__manifest__.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc2/__manifest__.py): Added `stock` and `sale_stock` dependencies plus `security/uc2_security.xml` and `views/stock_picking_views.xml`.
- [addons/aw_mauritius_uc2/models/sale_order.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc2/models/sale_order.py):
  - Added `_recompute_uc2_margins()` and `_is_low_margin()` (`float_compare(margin_percent, 0.16, precision_digits=4) < 0` or negative margin when untaxed <= 0).
  - Added automatic `_evaluate_margin_hold()` triggered on `SaleOrder.create()`, `SaleOrder.write()`, and `SaleOrderLine.create()/write()/unlink()`, automatically holding `<16%` quotations (`state='margin_hold'`) and resetting prior approvals (`margin_approved`, `peer_reviewed_by`) whenever pricing/lines change.
  - Blocked manual `purchase_price` overrides by non-BDM users and locked `order_line` in `peer_review` in [sale_order_views.xml](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc2/views/sale_order_views.xml).
  - Guarded `write({'state': ...})`, `action_confirm()`, `_action_confirm()`, `action_quotation_send()` (blocked in `margin_hold`), and `action_draft()` (resets all approval flags/timestamps).
  - Added timestamps (`margin_approved_at`, `credit_override_approved_at`, `peer_reviewed_at`), `credit_override_approved_by`, and `aw_credit_exposure` / `aw_credit_exceeded` (including `partner.credit + partner.credit_to_invoice + order_total_company` using `.sudo()` for non-accounting sales users).
  - Updated all Chatter governance logs to use `markupsafe.Markup` + `subtype_xmlid='mail.mt_note'`.
- [addons/aw_mauritius_uc2/models/stock_picking.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc2/models/stock_picking.py) & [stock_picking_views.xml](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc2/views/stock_picking_views.xml):
  - Implemented **Account Delivery Hold** (`aw_credit_hold`, `aw_credit_hold_reason`) blocking `button_validate()` on outgoing deliveries if customer exposure exceeds `credit_limit` without `credit_override_approved`.
- [addons/aw_mauritius_uc2/tests/test_uc2_workflow.py](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc2/tests/test_uc2_workflow.py): Automated test suite covering Tests 1–7, line-edit bypass protection, peer self-confirm SoD, and Account Delivery Hold.

### 2.2 Security & User-Role Configuration (`aw_mauritius_work`)
Created dedicated groups in [uc2_security.xml](file:///workspaces/aw-mauritius-odoo-assessment/addons/aw_mauritius_uc2/security/uc2_security.xml) and removed over-privileged `Purchase / Inventory / Invoicing Administrator` roles from demo users and `Default User Template`:

| User | Login | Assigned Roles | Can Confirm Own Quote? | Can Approve BDM Hold / Credit? |
| --- | --- | --- | --- | --- |
| **Jean-Luc (Sales Rep)** | `rep@awmauritius.com` | `Sales / User: Own Documents Only`, `Inventory / User` | **No** | **No** |
| **Priya (Sales Peer)** | `peer@awmauritius.com` | `AW Mauritius Governance / UC2 Independent Peer Reviewer`, `Inventory / User` | **No (SoD)** | **No** |
| **Marc (BDM)** | `bdm@awmauritius.com` | `AW Mauritius Governance / UC2 BDM / MD Margin & Credit Approver`, `Invoicing / Read-Only`, `Inventory / User` | **No (SoD)** | **Yes** |

---

## 3. Margin & Pricing Configuration (`aw_mauritius_work`)

- **Refreshed `S00001`:** Recomputed `purchase_price` from `CFLP350MM(B)`'s corrected AVCO (`556.7508 MUR`), restoring true margin (`432.49 MUR` / **`7.21%`**) consistent with its historical BDM margin exception.
- **Demo Pricelist (`[DEMO ASSUMPTION] AW Standard MUR Pricelist (Test Pricing)`):**
  - Created explicitly labelled test pricelist (`MUR`) with automatic lookup on `RT Knits Ltd` and `[DEMO TEST] Credit Test Customer`.
  - Uses `750.00 MUR` for `CFLP350MM(B)` (`25.77%` margin) and ~25% illustrative target-margin prices for the remaining 10 SKUs (labelled `[DEMO ASSUMPTION]`, not real AW contract prices).

---

## 4. End-to-End Acceptance Test Results (`aw_mauritius_work`)

### 4.1 Live User-Session Acceptance Tests (Jean-Luc, Marc, Priya)

| Test | Scenario & User | Result | Odoo Record / Evidence |
| --- | --- | --- | --- |
| **TEST 1** | Jean-Luc creates quotation >= 16% via pricelist (`750.00 MUR`, cost `556.75`, **`25.77%`**) & submits | **PASSED** (`peer_review`) | `S00015` |
| **TEST 2** | Jean-Luc creates quotation < 16% (`600.00 MUR`, cost `556.75`, **`7.21%`**) | **PASSED** (Auto `margin_hold` on create; Jean-Luc & Priya blocked from BDM approval) | `S00016` |
| **TEST 3** | Marc approves low-margin exception | **PASSED** (`peer_review`, `margin_approved=True`, `margin_approved_by=Marc (BDM)`, Chatter logged) | `S00016` |
| **TEST 4** | Jean-Luc attempts to confirm his own quotation (`S00015`) | **PASSED** (Server-side `UserError` rejection) | `S00015` |
| **TEST 5** | Priya validates & confirms (`S00015`, `S00016`) + Delivery validated | **PASSED** (`state='sale'`, `peer_reviewed_by=Priya`, Chatter logged, `WH/OUT/00021` -> `done`, `CFLP350MM(B)` stock `1,260 -> 1,255`) | `S00015` / `WH/OUT/00021`, `S00016` / `WH/OUT/00022` |
| **TEST 6** | `[DEMO TEST] Credit Test Customer` (`limit=5,000`) orders `7,500.00 MUR` (`aw_credit_exceeded=True`), Priya tries confirming | **PASSED** (Blocked with `UserError`: projected exposure `7500.00` exceeds `5000.00`) | `S00017` |
| **TEST 7** | Marc approves credit override (`credit_override_approved=True`), Priya confirms | **PASSED** (`state='sale'`, `credit_override_approved_by=Marc`, `peer_reviewed_by=Priya`, `WH/OUT/00023` created) | `S00017` / `WH/OUT/00023` |

### 4.2 Automated Test Suite (`odoo --test-tags /aw_mauritius_uc2,/aw_mauritius_uc4`)
- `TestUC2Workflow.test_01_high_margin_peer_review_and_sod` — **PASSED**
- `TestUC2Workflow.test_02_low_margin_auto_hold_bdm_approve_and_bypass_blocked` — **PASSED**
- `TestUC2Workflow.test_03_credit_limit_block_and_override` — **PASSED**
- `TestUC2Workflow.test_04_peer_cannot_self_confirm_and_delivery_hold_blocks` — **PASSED**
- `TestUC4Procurement` (3 tests) — **PASSED**
- **Combined Result:** **`0 failed, 0 error(s) of 7 tests`** on `aw_mauritius_work`.

---

## 5. Credit-Control & Remaining Limitations

1. **Returned Cheques:** Client source data contains no returned-cheque register or bank-return feed; Account Delivery Hold enforces credit-limit breaches (`credit + credit_to_invoice > credit_limit`), while returned-cheque holds remain unimplemented / source-data-dependent.
2. **Customer Credit & Master Data:** Only `RT Knits Ltd` (`100,000 MUR` credit limit) is real sample data; `[DEMO TEST] Credit Test Customer` (`5,000 MUR`) is explicitly labelled as a test record. Additional 3–5 AW customer profiles (BRN, VAT, district, credit limits) are still required from the client.
3. **Sales Pricing:** Only `CFLP350MM(B)` (`750.00 MUR`) had a pre-existing list price; the other 10 SKUs on `[DEMO ASSUMPTION] AW Standard MUR Pricelist (Test Pricing)` use illustrative 25% target-margin prices pending client price lists.

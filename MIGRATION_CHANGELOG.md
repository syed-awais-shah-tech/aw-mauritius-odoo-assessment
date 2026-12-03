# AW Mauritius — Odoo 18.0 to Odoo 20.0 Migration Changelog

**Migration Branch:** `migration/odoo-20`  
**Baseline Commit (`main`):** `bda8cfe9da6ca99dad4dec92c9471596be6fe3fc`  
**Target Version:** Odoo 20.0 Community Edition (`20.0-20261123`)

---

## 1. Security & Access Control Changes

### CHG-01: Migrate `ir.model.access.csv` to Odoo 20 `ir.access.csv` + Multi-Company Domain
- **Original Odoo 18 Implementation:**  
  `addons/aw_mauritius_uc4/security/ir.model.access.csv` used columns `id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink` targeting `ir.model.access`.
- **Odoo 20 Modification:**  
  Renamed file to `addons/aw_mauritius_uc4/security/ir.access.csv` with schema `id,name,model_id,group_id/id,operation,domain`, mapping `purchase.group_purchase_user` and `purchase.group_purchase_manager` to `crud`, and adding `aw_import_forecast_comp_rule` with multi-company domain `['|', ('company_id', '=', False), ('company_id', 'in', company_ids)]`. Updated `data` entry in `aw_mauritius_uc4/__manifest__.py`.
- **Reason for Modification:**  
  Odoo 20 removed `ir.model.access` and `ir.rule`, replacing both with `ir.access` (`odoo/addons/base/models/ir_access.py`).
- **Relevant Files:**
  - `addons/aw_mauritius_uc4/security/ir.access.csv` (renamed from `ir.model.access.csv`)
  - `addons/aw_mauritius_uc4/__manifest__.py`

### CHG-02: Migrate `res.groups` Security Definitions to `res.groups.privilege`
- **Original Odoo 18 Implementation:**  
  `addons/aw_mauritius_uc2/security/uc2_security.xml` set `<field name="category_id" ref="module_category_aw_uc2"/>` directly on `res.groups` records.
- **Odoo 20 Modification:**  
  Added `<record id="res_groups_privilege_aw_uc2" model="res.groups.privilege">` linked to `module_category_aw_uc2` via `category_id`, and updated `group_aw_uc2_peer_reviewer` and `group_aw_uc2_bdm_approver` to use `<field name="privilege_id" ref="res_groups_privilege_aw_uc2"/>` with `sequence`.
- **Reason for Modification:**  
  In Odoo 20 (`odoo/addons/base/models/res_groups.py`, `res_groups_privilege.py`), `res.groups` no longer has `category_id`; groups link to `res.groups.privilege` via `privilege_id`.
- **Relevant Files:**
  - `addons/aw_mauritius_uc2/security/uc2_security.xml`

---

## 2. Python / ORM Model Changes

### CHG-03: Update `sale.order.line` Trigger Fields for Odoo 20 Field Renames
- **Original Odoo 18 Implementation:**  
  `SaleOrderLine.write()` in `addons/aw_mauritius_uc2/models/sale_order.py` watched `trigger_fields = {'product_id', 'product_uom_qty', 'price_unit', 'discount', 'product_uom', 'tax_id'}`.
- **Odoo 20 Modification:**  
  Updated `trigger_fields` to `{'product_id', 'product_uom_qty', 'price_unit', 'discount', 'product_uom_id', 'tax_ids', 'margin', 'margin_percent', 'purchase_price'}`.
- **Reason for Modification:**  
  Odoo 20 renamed `sale.order.line.product_uom` → `product_uom_id` and `tax_id` → `tax_ids` (`addons/sale/models/sale_order_line.py`), and `sale_margin` allows inline editing of `margin` and `margin_percent`.
- **Relevant Files:**
  - `addons/aw_mauritius_uc2/models/sale_order.py`

### CHG-04: Harden `SaleOrder.create()` & `write()` Against Direct RPC Bypasses
- **Original Odoo 18 Implementation:**  
  `SaleOrder.write()` blocked direct state writes to `'sale'` and `'peer_review'`, while `create()` did not block passing `state='sale'`/`'peer_review'` or setting `margin_approved`/`credit_override_approved`/`peer_reviewed_*` directly.
- **Odoo 20 Modification:**  
  Defined `_UC2_PROTECTED_FIELDS` (`margin_approved`, `margin_approved_by`, `margin_approved_at`, `credit_override_approved`, `credit_override_approved_by`, `credit_override_approved_at`, `peer_reviewed_by`, `peer_reviewed_at`); blocked setting them in `create()`/`write()` without `uc2_skip_eval=True`; blocked direct `create()` in `'sale'`/`'peer_review'` states; blocked marking `margin_hold` or unapproved low-margin orders as `'sent'`.
- **Reason for Modification:**  
  Prevents bypassing BDM margin approval, credit override, and peer review controls via direct ORM/RPC calls.
- **Relevant Files:**
  - `addons/aw_mauritius_uc2/models/sale_order.py`

### CHG-05: Shared Credit Exposure Helper & Odoo 20 `account_use_credit_limit` Fallback
- **Original Odoo 18 Implementation:**  
  `sale_order.py` and `stock_picking.py` separately read `partner.credit + partner.credit_to_invoice`.
- **Odoo 20 Modification:**  
  Added `_aw_get_partner_credit_exposure()` on `sale.order` and reused it from both `SaleOrder._compute_aw_credit_status()` and `StockPicking._compute_aw_credit_hold()`. When `company.account_use_credit_limit` is `False` (default on fresh Odoo 20 companies, where `addons/sale/models/res_partner.py` skips `credit_to_invoice` calculation), the helper computes confirmed uninvoiced `sale.order` balances (`amount_to_invoice`) in company currency.
- **Reason for Modification:**  
  In Odoo 20, `partner.credit_to_invoice` remains `0.0` unless `company.account_use_credit_limit` is enabled; the shared helper eliminates duplicated logic and guarantees UC2 credit/delivery holds remain active whenever `partner.credit_limit > 0`.
- **Relevant Files:**
  - `addons/aw_mauritius_uc2/models/sale_order.py`
  - `addons/aw_mauritius_uc2/models/stock_picking.py`

### CHG-06: Batch Margin Recomputation & Modernize `self.env._()` Translations
- **Original Odoo 18 Implementation:**  
  Used `from odoo import _` and looped per order in `_recompute_uc2_margins()`.
- **Odoo 20 Modification:**  
  Batched `_recompute_uc2_margins()` across filtered draft/hold/review orders (`draft_orders.order_line...`) and migrated `_(...)` calls in all UC2/UC4 models to `self.env._(...)`.
- **Reason for Modification:**  
  Follows Odoo 20 translation conventions (`self.env._`) and avoids N+1 recompute calls on batch recordsets.
- **Relevant Files:**
  - `addons/aw_mauritius_uc2/models/sale_order.py`
  - `addons/aw_mauritius_uc2/models/stock_picking.py`
  - `addons/aw_mauritius_uc4/models/purchase_order.py`
  - `addons/aw_mauritius_uc4/models/import_forecast.py`

### CHG-07: Deduplicate Permit Expiry Chatter Alerts & Add Multi-Company Support to UC4
- **Original Odoo 18 Implementation:**  
  `PurchaseOrder.action_check_env_permit_expiry()` deduplicated `activity_ids` but posted a Chatter message on every cron execution; `PurchaseOrderLine._compute_supplier_cross_ref()` did not filter `seller.company_id`; `aw.import.forecast` lacked `company_id`.
- **Odoo 20 Modification:**  
  - Matched `activity_ids` by exact `summary` (`'Env. Permit %s (%s)' % (status_label, expiry)`) and placed `message_post()` inside `if not existing:`, preventing duplicate daily Chatter alerts while alerting on `EXPIRING SOON` → `EXPIRED` transitions.
  - Filtered `seller_ids` by `not s.company_id or s.company_id == line.company_id` (and `rec.company_id`).
  - Added `company_id` to `aw.import.forecast` and read stock (`qty_available`, `incoming_qty`) with `rec.product_id.with_company(rec.company_id)`.
- **Reason for Modification:**  
  Ensures scheduled actions never create duplicate notifications/records and enforces multi-company isolation.
- **Relevant Files:**
  - `addons/aw_mauritius_uc4/models/purchase_order.py`
  - `addons/aw_mauritius_uc4/models/import_forecast.py`

---

## 3. XML Views & QWeb Report Changes

### CHG-08: Update `purchase.purchase_order_form` Order Line XPath
- **Original Odoo 18 Implementation:**  
  `addons/aw_mauritius_uc4/views/purchase_order_views.xml` targeted `//field[@name='order_line']/list/field[@name='product_id']`.
- **Odoo 20 Modification:**  
  Changed XPath to `//field[@name='order_line']/list//column[@name='product_and_description']` (`position="after"`).
- **Reason for Modification:**  
  Odoo 20 (`addons/purchase/views/purchase_views.xml`) moved `product_id` inside `<column name="product_and_description">`.
- **Relevant Files:**
  - `addons/aw_mauritius_uc4/views/purchase_order_views.xml`

### CHG-09: Update Purchase Order QWeb Template for `line.label` & Section `colspan`
- **Original Odoo 18 Implementation:**  
  `addons/aw_mauritius_uc4/views/purchase_report_templates.xml` replaced `<td id="product">` with `line.aw_supplier_product_name or line.name`.
- **Odoo 20 Modification:**  
  Updated fallback to `line.aw_supplier_product_name or line.label or line.name` and updated `<td id="section">` `colspan` to `"6"`.
- **Reason for Modification:**  
  Odoo 20 (`addons/purchase/report/purchase_order_templates.xml`) renders `line.label` instead of `line.name` and uses `colspan="5"` on `td[@id='section']` (6 columns total before adding `Supplier Ref`).
- **Relevant Files:**
  - `addons/aw_mauritius_uc4/views/purchase_report_templates.xml`

### CHG-10: Minor View Hardening (`sale_order_views.xml`, `import_forecast_views.xml`)
- **Odoo 20 Modification:**  
  - Updated `//field[@name='order_line']/list/field[@name='purchase_price']` to `//field[@name='order_line']/list//field[@name='purchase_price']` in `aw_mauritius_uc2/views/sale_order_views.xml`.
  - Added `company_id` (`groups="base.group_multi_company"`) to list and form views in `aw_mauritius_uc4/views/import_forecast_views.xml`.
- **Relevant Files:**
  - `addons/aw_mauritius_uc2/views/sale_order_views.xml`
  - `addons/aw_mauritius_uc4/views/import_forecast_views.xml`

---

## 4. Manifest, Tests & Repo Packaging Changes

### CHG-11: Update Module Manifests for Odoo 20
- **Original Odoo 18 Implementation:** `'version': '18.0.2.0.0'`, no `'author'` key, UC4 referenced `security/ir.model.access.csv`.
- **Odoo 20 Modification:** Updated both manifests to `'version': '20.0.2.0.0'`, added `'author': 'AW Mauritius'`, and updated UC4 data path to `security/ir.access.csv`.
- **Relevant Files:**
  - `addons/aw_mauritius_uc2/__manifest__.py`
  - `addons/aw_mauritius_uc4/__manifest__.py`

### CHG-12: Update & Expand Automated Business Workflow Tests
- **Original Odoo 18 Implementation:** Used `groups_id` on `res.users` (removed in Odoo 20); covered 4 UC2 tests and 3 UC4 tests.
- **Odoo 20 Modification:**
  - Migrated `groups_id` → `group_ids` in `test_uc2_workflow.py`.
  - Expanded UC2 tests (`test_01`–`test_05`) to cover delivery completion (`picking.button_validate()`), BDM approval override release, RPC bypass blocking, and Odoo 20 `tax_ids`/`product_uom_id`/`margin` recomputation.
  - Expanded UC4 tests (`test_01`–`test_05`) to cover LINPAC & Ginnva PO QWeb rendering, `ir.cron` XML execution + Chatter deduplication + `expired` alert transition, forecast stock/incoming subtraction, `ir.access` multi-company isolation, customs milestones, 7-point Receiving QC, stock receipt validation, and shared-container `stock.landed.cost` apportionment.
- **Relevant Files:**
  - `addons/aw_mauritius_uc2/tests/test_uc2_workflow.py`
  - `addons/aw_mauritius_uc4/tests/test_uc4_procurement.py`

### CHG-13: Clean Python Caches & Prepare Odoo.sh Deployment Package
- **Odoo 20 Modification:** Added `*.pyo` to `.gitignore`, removed `__pycache__`/`*.pyc`/`*.pyo` under `addons/`, added `ODOOSH_DEPLOYMENT_GUIDE.md` and `odoosh_package/` (excluding local Docker/config/backup/client_data files).
- **Relevant Files:**
  - `.gitignore`
  - `ODOOSH_DEPLOYMENT_GUIDE.md`
  - `odoosh_package/`

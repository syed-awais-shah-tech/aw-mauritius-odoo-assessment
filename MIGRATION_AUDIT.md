# AW Mauritius — Odoo 18.0 to Odoo 20.0 Migration Audit

**Audit Date:** 2026-12-03  
**Source Branch / Baseline:** `main` (`bda8cfe9da6ca99dad4dec92c9471596be6fe3fc`, Odoo 18.0 Community Edition)  
**Migration Branch:** `migration/odoo-20`  
**Backup Verified:** `../aw-mauritius-backup.bundle` (`git bundle verify` passed)  
**Target Environment:** Odoo 20.0 Community Edition (`github.com/odoo/odoo` branch `20.0`, Odoo.sh `aw-wintegra`)  
**Python Compatibility Target:** Odoo 20 `MIN_PY_VERSION = (3, 12)`, `MAX_PY_VERSION = (3, 14)`

---

## 1. Existing Odoo 18 Implementation Inventory

### 1.1 Environment & Infrastructure
- **Docker Compose (`docker-compose.yml`):** `odoo:18.0` (`aw_odoo`, port `8069`) + `postgres:16` (`aw_postgres`), custom addons mounted from `./addons/` to `/mnt/extra-addons`.
- **Scripts:** `scripts/backup.sh`, `scripts/backup_full.sh` (PostgreSQL + filestore + SHA-256 manifest).
- **External Python Dependencies:** None beyond standard Odoo dependencies (`datetime`, `markupsafe`).

### 1.2 Module 1 — `addons/aw_mauritius_uc2` (`18.0.2.0.0`)
- **Depends:** `sale_management`, `sale_margin`, `account`, `stock`, `sale_stock`
- **Security (`security/uc2_security.xml`):**
  - `ir.module.category` (`module_category_aw_uc2`)
  - `res.groups` (`group_aw_uc2_peer_reviewer`, `group_aw_uc2_bdm_approver`)
- **Models:**
  - `models/sale_order.py`: Extends `sale.order` (adds `margin_hold` and `peer_review` states, 16% gross margin guardrail on create/write/submit, BDM margin & credit override approvals, mandatory independent peer review with `create_uid != env.user` SoD enforcement, projected credit exposure check) and `sale.order.line` (blocks non-BDM `purchase_price` overrides on `write()`, re-evaluates order margin on line `create()`/`write()`/`unlink()`).
  - `models/stock_picking.py`: Extends `stock.picking` (`aw_credit_hold`, `aw_credit_hold_reason`, `button_validate()` block when outgoing order exceeds credit limit without BDM/MD override).
- **Views:**
  - `views/sale_order_views.xml`: Inherits `sale.view_order_form`.
  - `views/stock_picking_views.xml`: Inherits `stock.view_picking_form`.
- **Tests:** `tests/test_uc2_workflow.py` (4 `TransactionCase` tests covering margin guardrail, BDM approval, SoD, credit hold, and delivery hold).

### 1.3 Module 2 — `addons/aw_mauritius_uc4` (`18.0.2.0.0`)
- **Depends:** `purchase_stock`, `stock_landed_costs`, `mail`
- **Security (`security/ir.model.access.csv`):** Access rights for `aw.import.forecast` granted to `purchase.group_purchase_user` and `purchase.group_purchase_manager`.
- **Data (`data/ir_cron_data.xml`):** Daily `ir.cron` calling `model._cron_check_env_permit_expiry()` on `purchase.order`.
- **Models:**
  - `models/purchase_order.py`: Extends `purchase.order` (customs/shipment tracking fields, permit expiry status & pending docs note, forecasting params, `action_check_env_permit_expiry()`, `_cron_check_env_permit_expiry()`) and `purchase.order.line` (`aw_internal_sku`, `aw_supplier_code`, `aw_supplier_product_name`).
  - `models/import_forecast.py`: Defines `aw.import.forecast` (`MAX(0, (AvgDailyDemand * (LeadTime + BufferDays) * SeasonalMultiplier) - Available - Incoming)`).
  - `models/stock_picking.py`: Extends `stock.picking` with 7 receiving & quality checklist fields.
- **Views & Reports:**
  - `views/purchase_order_views.xml`: Inherits `purchase.purchase_order_form`, `purchase.purchase_order_kpis_tree`, `purchase.view_purchase_order_filter`.
  - `views/purchase_report_templates.xml`: Inherits `purchase.report_purchaseorder_document` QWeb report.
  - `views/import_forecast_views.xml`: List, form, action, and menu item under `purchase.menu_procurement_management`.
  - `views/stock_picking_views.xml`: Inherits `stock.view_picking_form`.
- **Tests:** `tests/test_uc4_procurement.py` (3 `TransactionCase` tests covering supplier cross-reference without fabrication, permit expiry cron/activity deduplication, and import forecast formula).

---

## 2. Identified Odoo 20.0 Incompatibilities & Required Changes

All findings below were verified directly against `github.com/odoo/odoo` branch `20.0` source files.

### 2.1 Critical Breaking Changes (Will Fail Install / Tests / Runtime)

| ID | Module / File | Odoo 18 Implementation | Odoo 20 Source Authority | Required Change |
| --- | --- | --- | --- | --- |
| **BC-01** | `aw_mauritius_uc4/security/ir.model.access.csv` & `__manifest__.py` | `ir.model.access.csv` with `model_id:id`, `perm_read/write/create/unlink` | `ir.model.access` was removed in Odoo 20 and replaced by `ir.access` (`odoo/addons/base/models/ir_access.py`, `odoo/tools/convert.py`, `addons/purchase/security/ir.access.csv`). | Rename to `security/ir.access.csv`, update `__manifest__.py`, migrate columns to `id,name,model_id,group_id/id,operation,domain` with `aw.import.forecast`, `crud`, plus multi-company restriction rule. |
| **BC-02** | `aw_mauritius_uc2/security/uc2_security.xml` | `<field name="category_id" ref="module_category_aw_uc2"/>` directly on `res.groups` | `res.groups` removed `category_id` and now uses `privilege_id` -> `res.groups.privilege` (`odoo/addons/base/models/res_groups.py`, `res_groups_privilege.py`, `addons/sales_team/security/sales_team_security.xml`). | Add `<record id="res_groups_privilege_aw_uc2" model="res.groups.privilege">` with `category_id` referencing `module_category_aw_uc2`, and set `privilege_id` on both UC2 `res.groups` records. |
| **BC-03** | `aw_mauritius_uc2/tests/test_uc2_workflow.py` | `'groups_id': [(6, 0, [...])]` on `res.users` creation | `res.users.groups_id` was renamed to `group_ids` (`odoo/addons/base/models/res_users.py`). | Replace `'groups_id'` with `'group_ids'` (`Command.set([...])` or `(6, 0, [...])`). |
| **BC-04** | `aw_mauritius_uc4/views/purchase_order_views.xml` | `<xpath expr="//field[@name='order_line']/list/field[@name='product_id']" position="after">` | In `addons/purchase/views/purchase_views.xml`, `product_id` inside `order_line/list` is now nested inside `<column name="product_and_description" string="Description">`. | Target `//field[@name='order_line']/list//column[@name='product_and_description']` with `position="after"` so `aw_internal_sku` and `aw_supplier_code` render as separate list columns. |
| **BC-05** | `aw_mauritius_uc2/models/sale_order.py` | `trigger_fields = {'product_id', 'product_uom_qty', 'price_unit', 'discount', 'product_uom', 'tax_id'}` | In `addons/sale/models/sale_order_line.py` and `sale_margin/models/sale_order_line.py`, `product_uom` -> `product_uom_id` and `tax_id` -> `tax_ids`. | Update `trigger_fields` to `{'product_id', 'product_uom_qty', 'price_unit', 'discount', 'product_uom_id', 'tax_ids', 'margin', 'margin_percent', 'purchase_price'}`. |

### 2.2 Functional / Report / Hardening Changes

| ID | Module / File | Finding | Required Change |
| --- | --- | --- | --- |
| **FC-01** | `aw_mauritius_uc4/views/purchase_report_templates.xml` | `addons/purchase/report/purchase_order_templates.xml` now renders `line.label` instead of `line.name` inside `<td id="product">`, and uses `colspan="5"` on `td[@id='section']`. | Fallback to `line.aw_supplier_product_name or line.label or line.name` and adjust `td[@id='section']` `colspan` from `5` to `6` to align with the added `Supplier Ref` column. |
| **FC-02** | `aw_mauritius_uc2/models/sale_order.py` | Direct RPC `create()` / `write()` could attempt to pass `state='sale'`, `state='peer_review'`, `state='sent'` (from `margin_hold`), or directly set `margin_approved`, `credit_override_approved`, `peer_reviewed_*` without using approval actions. | Harden `SaleOrder.create()` and `SaleOrder.write()` to block unauthorized RPC writes to approval/audit fields and unauthorized state bypasses unless invoked with internal UC2 workflow context flags. |
| **FC-03** | `aw_mauritius_uc4/models/purchase_order.py` | `action_check_env_permit_expiry()` avoids duplicate activities, but posts a duplicate Chatter message on every daily cron run; `_compute_supplier_cross_ref()` did not filter `seller.company_id`. | Deduplicate Chatter alert posting alongside activity checks (only post when no matching active permit alert exists for the same status/expiry date), and scope `seller_ids` filtering to `(not s.company_id or s.company_id == line.company_id)`. |
| **FC-04** | `aw_mauritius_uc4/models/import_forecast.py` & `ir.access.csv` | `aw.import.forecast` lacked `company_id` and a multi-company `ir.access` rule; stock computation used `rec.product_id` without company context. | Add `company_id` (`default=lambda self: self.env.company`), compute `qty_available`/`incoming_qty` with `.with_company(rec.company_id)`, and add multi-company `ir.access` domain `['|', ('company_id', '=', False), ('company_id', 'in', company_ids)]`. |
| **FC-05** | Both `__manifest__.py` files | Versions are `18.0.2.0.0`. | Update versions to `20.0.2.0.0`. |

---

## 3. Verified Compatible Dependencies & Components

- **Manifest Dependencies:**
  - `aw_mauritius_uc2`: `sale_management`, `sale_margin`, `account`, `stock`, `sale_stock` — all present with identical technical names in Odoo 20.0.
  - `aw_mauritius_uc4`: `purchase_stock`, `stock_landed_costs`, `mail` — all present with identical technical names in Odoo 20.0.
- **Core APIs Verified Unchanged / Compatible in Odoo 20.0:**
  - `sale.order`: `state`, `locked`, `action_confirm`, `_action_confirm`, `action_draft`, `action_quotation_send`, `margin`, `margin_percent`, `_compute_margin`.
  - `sale.order.line`: `purchase_price`, `_compute_purchase_price`, `_compute_margin`, `display_type`.
  - `res.partner`: `credit`, `credit_to_invoice`, `credit_limit`, `use_partner_credit_limit`.
  - `res.currency`: `_convert(from_amount, to_currency, company=..., date=...)`.
  - `stock.picking`: `picking_type_code`, `sale_id`, `button_validate()`.
  - `product.product` / `product.template`: `type='consu'`, `is_storable=True`, `default_code`, `qty_available`, `incoming_qty`, `seller_ids`.
  - `mail`: `message_post(body=Markup(...), subtype_xmlid='mail.mt_note')`, `activity_schedule(...)`, `mail.mail_activity_data_todo`.
  - `ir.cron`: `model_id`, `state`, `code`, `interval_number`, `interval_type`, `active`.
  - `from odoo import _` (exposed in `odoo/init.py`).
  - Views verified in Odoo 20.0: `sale.view_order_form` (`action_confirm[1]`/`[2]`, `action_cancel`, `order_line`, `purchase_price`, `payment_term_id`), `stock.view_picking_form` (`//sheet`, `//field[@name='origin']`, `//notebook`), `purchase.purchase_order_form` (`//header`, `//sheet`, `//notebook`), `purchase.purchase_order_kpis_tree` (`partner_ref`), `purchase.view_purchase_order_filter` (`origin`), `purchase.menu_procurement_management`.

---

## 4. Migration Risks & Mitigations

1. **In-Place Database Upgrade (`ir.model.access` -> `ir.access`, `res.groups` privilege):**
   - For fresh installation on Odoo 20.0 (such as Odoo.sh `aw-wintegra` branches), `security/ir.access.csv` and `privilege_id` install cleanly.
   - If migrating an existing Odoo 18 database later via OpenUpgrade/Odoo Upgrade, custom module upgrade must run `-u aw_mauritius_uc2,aw_mauritius_uc4` after core security table migrations.
2. **Sale Order Line Margin Editing in Odoo 20:**
   - Odoo 20 `sale_margin` enables inline editing of `margin` and `margin_percent` on `sale.order.line`. Including `margin`, `margin_percent`, and `purchase_price` in `SaleOrderLine.write()` `trigger_fields` ensures edits or RPC tampering always re-trigger the 16% hold evaluation.
3. **Odoo 20 `sale.order` `locked` & `purchase.order` `locked`:**
   - Verified `locked` exists on both `sale.order` and `purchase.order` in Odoo 20; UC2 `action_cancel` and `order_line` `readonly` expressions preserve `locked`.
4. **Local Odoo 18 Container Preservation:**
   - Existing `aw_odoo` (`odoo:18.0`) and databases `aw_mauritius_demo` / `aw_mauritius_work` must remain untouched; Odoo 20 validation must run against an isolated temporary `odoo:20.0` test database/container.

---

## 5. Testing Strategy

1. **Isolated Odoo 20 Container Verification:**
   - Spin up a temporary `odoo:20.0` container (using a separate temporary PostgreSQL DB, leaving `aw_mauritius_demo` and `aw_mauritius_work` untouched).
   - Install `aw_mauritius_uc2` and `aw_mauritius_uc4` from scratch with `--stop-after-init`.
2. **Automated Test Execution (`--test-tags /aw_mauritius_uc2,/aw_mauritius_uc4`):**
   - Run all existing UC2 (`test_01`–`test_04`) and UC4 (`test_01`–`test_03`) tests plus new/expanded tests covering:
     - Direct RPC bypass attempts on `SaleOrder` (`create` with `state='sale'`/`margin_approved=True`, `write` on `margin_approved`/`credit_override_approved`/`peer_reviewed_by`, `SaleOrderLine` `product_uom_id`/`tax_ids`/`margin` tampering).
     - `ir.cron` permit expiry deduplication for both `activity_ids` and Chatter `message_ids`.
     - `aw.import.forecast` multi-company isolation (`ir.access` domain) and `company_id` stock calculation.
     - QWeb PO PDF rendering (`purchase.action_report_purchase_order` / `report_purchaseorder_document`) verifying Supplier Ref and `line.label` fallback without QWeb errors.
3. **Zero Errors / Zero Warnings Check:**
   - Inspect Odoo 20 install & test logs for XML RNG schema errors, view inheritance warnings, deprecation warnings, or failed tests.

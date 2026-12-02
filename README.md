# AW Mauritius – Odoo 18 Complete System & Repository Reference

Comprehensive technical and functional reference for the **AW Mauritius** Odoo 18.0 Community Edition implementation (Use Cases **UC2** and **UC4**). Designed as a single-source-of-truth context document for engineers and LLMs.

---

## 1. Repository Structure & Files

```text
aw-mauritius-odoo-assessment/
├── .env.example                 # Environment variable template (POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD)
├── .gitignore                   # Ignores .env, config/odoo.conf, client_data/, backups/, __pycache__/, *.pyc, .playwright-mcp/
├── GEMINI.md                    # Workspace rules, environment constants, UC2/UC4 scope, and safety constraints
├── README.md                    # This complete system & repository reference
├── docker-compose.yml           # Docker Compose stack (postgres:16 + odoo:18.0)
├── addons/                      # Custom Odoo modules (mounted to /mnt/extra-addons in aw_odoo)
│   ├── aw_mauritius_uc2/        # UC2: Commercial Order-to-Cash (margin guardrail, BDM hold, peer review, credit block)
│   │   ├── __init__.py
│   │   ├── __manifest__.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── sale_order.py
│   │   └── views/
│   │       └── sale_order_views.xml
│   └── aw_mauritius_uc4/        # UC4: Foreign Procurement & Customs Tracking
│       ├── __init__.py
│       ├── __manifest__.py
│       ├── models/
│       │   ├── __init__.py
│       │   └── purchase_order.py
│       └── views/
│           └── purchase_order_views.xml
├── backups/                     # PostgreSQL SQL dumps (gitignored)
│   ├── aw_mauritius_demo_20261202_101433.sql
│   ├── aw_mauritius_demo_20261202_131746.sql
│   └── aw_mauritius_demo_20261202_135750.sql
├── client_data/                 # Confidential source CSV/XLSX/PDF/PNG files (gitignored)
│   ├── 01_Demo_Samples.xlsx
│   ├── 02_Products.csv
│   ├── 03_Suppliers.csv
│   ├── 04_CoLoaded_Import_Documents.pdf
│   ├── 05_Cost_Apportionment.xlsx
│   ├── 06_Receiving_and_Quality_Example.pdf
│   ├── 07_Package_Notes.pdf
│   └── 08_Quality_Photo_PO94651.png
├── config/                      # Odoo configuration (odoo.conf is gitignored)
├── documentation/               # Project documentation directory
└── scripts/
    └── backup.sh                # Timestamped pg_dump backup script for aw_mauritius_demo
```

---

## 2. Infrastructure & Operations

| Component | Details |
| --- | --- |
| **Odoo Container** | `aw_odoo` (`image: odoo:18.0`), port `8069:8069` (`http://localhost:8069`) |
| **PostgreSQL Container** | `aw_postgres` (`image: postgres:16`), healthcheck `pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}` |
| **Database** | `aw_mauritius_demo` |
| **Volumes** | `odoo-db-data`, `odoo-web-data`, `./config:/etc/odoo`, `./addons:/mnt/extra-addons` |
| **Company (`res.company`)** | `My Company` (`id: 1`, currency `MUR`) |
| **Backup Command** | `./scripts/backup.sh` -> runs `docker exec aw_postgres pg_dump -U odoo aw_mauritius_demo > backups/aw_mauritius_demo_<TIMESTAMP>.sql` |

---

## 3. Custom Modules Implementation

Both modules are **installed** in `aw_mauritius_demo`:

### 3.1 `aw_mauritius_uc2` (`18.0.1.0.0`) – Commercial Order-to-Cash
- **Manifest:** `addons/aw_mauritius_uc2/__manifest__.py`
- **Depends:** `sale_management`, `sale_margin`, `account`
- **Model (`addons/aw_mauritius_uc2/models/sale_order.py`):** Inherits `sale.order`
  - **Extended `state` selection:**
    - `margin_hold`: *Low-Margin Hold*
    - `peer_review`: *Pending Peer Review*
  - **Custom fields:**
    - `margin_approved` (`Boolean`, `tracking=True`, `copy=False`) – *BDM Margin Approved*
    - `margin_approved_by` (`Many2one('res.users')`, `readonly=True`, `copy=False`) – *Margin Approved By*
    - `credit_override_approved` (`Boolean`, `tracking=True`, `copy=False`) – *BDM/MD Credit Override*
    - `peer_reviewed_by` (`Many2one('res.users')`, `readonly=True`, `copy=False`) – *Peer Validated By*
  - **Methods:**
    - `action_submit_peer_review()`: Requires at least one `order_line`. If `amount_untaxed > 0` and `margin_percent < 0.16` and `not margin_approved`, sets `state = 'margin_hold'` and posts a Chatter escalation to BDM. Otherwise sets `state = 'peer_review'` and posts a Chatter notification.
    - `action_approve_margin_bdm()`: Requires `sales_team.group_sale_manager`. Sets `margin_approved = True`, `margin_approved_by = env.user.id`, `state = 'peer_review'`, and posts Chatter approval.
    - `action_approve_credit_override()`: Requires `sales_team.group_sale_manager`. Sets `credit_override_approved = True` and posts Chatter approval.
    - `action_confirm()`: Enforces:
      1. `state == 'peer_review'`
      2. `margin_percent >= 0.16` (or `margin_approved == True`)
      3. Customer credit limit check (`partner.credit + order.amount_total <= partner.credit_limit`, if `partner.credit_limit > 0` and `not credit_override_approved`)
      4. Segregation of Duties (`order.create_uid != env.user`)
      5. Records `peer_reviewed_by` and proceeds with standard confirmation.
- **View (`addons/aw_mauritius_uc2/views/sale_order_views.xml`):** Inherits `sale.view_order_form`
  - Adds header buttons: `Submit for Peer Review`, `Approve Margin Exception (BDM)` (`group_sale_manager`), `Override Credit Hold (BDM/MD)` (`group_sale_manager`).
  - Renames `action_confirm[1]` to **Peer Validate & Confirm** (visible only when `state == 'peer_review'`); hides `action_confirm[2]`.
  - Sets statusbar visible states: `draft,margin_hold,peer_review,sale`.
  - Adds alert banners for `margin_hold` (danger) and `peer_review` (info).
  - Displays `margin_approved`, `margin_approved_by`, `credit_override_approved`, `peer_reviewed_by` after `payment_term_id`.

### 3.2 `aw_mauritius_uc4` (`18.0.1.0.0`) – Foreign Procurement & Customs Tracking
- **Manifest:** `addons/aw_mauritius_uc4/__manifest__.py`
- **Depends:** `purchase_stock`, `stock_landed_costs`
- **Model (`addons/aw_mauritius_uc4/models/purchase_order.py`):** Inherits `purchase.order`
  - **Customs & Shipment Milestone Tracking (`tracking=True`):**
    - `aw_import_ref` (`Char`) – *Import Ref (e.g. LP02JU26)*
    - `aw_vessel_name` (`Char`) – *Vessel / Voyage*
    - `aw_bl_number` (`Char`) – *Bill of Lading (B/L)*
    - `aw_container_no` (`Char`) – *Container & Seal No.*
    - `aw_port_eta` (`Date`) – *Port ETA*
    - `aw_store_ets` (`Date`) – *Store Arrival (ETS)*
    - `aw_tradenet_boe` (`Char`) – *TradeNet BOE Ref*
    - `aw_maccs_release` (`Char`) – *MACCS Release Notice*
    - `aw_env_permit_expiry` (`Date`) – *Env. Permit Expiry*
  - **Import Forecasting Parameters:**
    - `aw_product_class` (`Selection`: `conventional` = 2-Week / 14 days buffer; `compostable` = 1-Month / 30 days buffer)
    - `aw_peak_season` (`Boolean`, *Nov-Dec Peak Multiplier (1.3x)*)
    - `aw_forecast_note` (`Char`, computed via `_compute_forecast_note`)
- **View (`addons/aw_mauritius_uc4/views/purchase_order_views.xml`):** Inherits `purchase.purchase_order_form`
  - Adds notebook page **Import & Customs Tracking** (`name="aw_customs_tracking"`) with two groups: *Vessel & Container* and *Customs & Permits*.

---

## 4. End-to-End Business Workflows

### UC2: Commercial Order-to-Cash
1. Sales Rep (`Jean-Luc`) creates a Quotation (`draft`).
2. Sales Rep clicks **Submit for Peer Review** (`action_submit_peer_review`).
   - If gross margin `< 16%`, order enters **Low-Margin Hold** (`margin_hold`). BDM (`Marc`) must click **Approve Margin Exception (BDM)** to advance it to **Pending Peer Review** (`peer_review`).
   - If gross margin `>= 16%`, order goes directly to **Pending Peer Review** (`peer_review`).
3. An independent Sales Peer (`Priya`, `create_uid != env.user`) clicks **Peer Validate & Confirm** (`action_confirm`).
   - If customer credit limit is exceeded, BDM/MD must click **Override Credit Hold (BDM/MD)** first.
4. Order confirms (`sale`) and generates delivery (`WH/OUT/...`).

### UC4: Foreign Procurement & Shared-Container Landed Costs
1. Create separate USD Purchase Orders for co-loaded suppliers (LINPAC & Ginnva) sharing the same container (`MNBU4027030`) and B/L (`JC202607036`), populating **Import & Customs Tracking** and attaching import documents in Chatter.
2. Confirm both POs and validate incoming warehouse receipts (`WH/IN/00001`, `WH/IN/00002`).
3. Create a **Landed Cost** (`stock.landed.cost`) selecting **both** incoming transfers (`WH/IN/00001` and `WH/IN/00002`).
4. Add the 4 MUR shared import expense lines with split method **By Current Cost** (`by_current_cost_price`), click **Compute**, verify against `05_Cost_Apportionment.xlsx`, and **Validate** to update product AVCO costs.

---

## 5. Users (`res.users`)

| ID | Name | Login / Email | Active | Role in Workflows |
| --- | --- | --- | --- | --- |
| `2` | Administrator | `shahsyedawais78@gmail.com` | Yes | System Admin |
| `6` | Jean-Luc (Sales Rep) | `rep@awmauritius.com` | Yes | UC2 Quotation Preparer |
| `7` | Priya (Sales Peer) | `peer@awmauritius.com` | Yes | UC2 Independent Peer Reviewer |
| `8` | Marc (BDM) | `bdm@awmauritius.com` | Yes | UC2 Margin & Credit Approver |

---

## 6. Partners (`res.partner`)

### Customers
| ID | Name | Country | Credit Limit (MUR) | Current Receivable |
| --- | --- | --- | --- | --- |
| `10` | RT Knits Ltd | Mauritius | `100,000.00` | `0.00` |

### Suppliers / Vendors
| ID | Name | Country | Purchase Currency | Additional Info |
| --- | --- | --- | --- | --- |
| `11` | LINPAC Packaging (Changzhou) Co., Ltd | China | `USD` | No. 16, Fengxi Road, Wujin, Changzhou, 213164; Tel: `+86 519 69650388` |
| `12` | Hongkong Ginnva Holdings Limited | Hong Kong | `USD` | Flat A, 17/F, Wardley Centre, 9-11 Prat Avenue, Tsim Sha Tsui, Kowloon; Email: `export7@smithtape.cn`; Tel: `+86 754 88132705` |
| `13` | Aqualine Logistics Ltd | Mauritius | `MUR` | VAT: `VAT20186575` |
| `14` | DDL Ltd | Mauritius | `MUR` | — |

---

## 7. Product Categories & Catalog

### 7.1 Product Categories (`product.category`)
| ID | Name | Costing Method | Inventory Valuation |
| --- | --- | --- | --- |
| `4` | Food Packaging | `average` (AVCO) | `manual_periodic` |
| `5` | Industrial Packaging | `average` (AVCO) | `manual_periodic` |

### 7.2 Storable Products (`product.template`, `type='consu'`, `is_storable=True`, UoM `Units`)

#### LINPAC – Food Packaging (5 Cling Film Products)
| ID | Internal AW SKU (`default_code`) | Product Name | Vendor Price (USD) | On Hand Qty | Current AVCO `standard_price` (MUR) |
| --- | --- | --- | --- | --- | --- |
| `1` | `CFLP350MM(B)` | LINCLAIR PVC Cling Film 350mm x 1500m x 10.5mic | `$10.40` | `1,260` | `44.97` |
| `10` | `CFLP350MM(S)` | LINCLAIR PVC Cling Film 350mm x 500m x 10.5mic | `$3.65` | `432` | `15.78` |
| `11` | `CFLP380MM(B)` | LINCLAIR PVC Cling Film 380mm x 1500m x 10.5mic | `$11.32` | `360` | `48.95` |
| `12` | `CFLP380MM(B)12MIC` | LINCLAIR PVC Cling Film 380mm x 1500m x 12mic | `$13.00` | `180` | `56.21` |
| `13` | `CFLP450MM(B)` | LINCLAIR PVC Cling Film 450mm x 1500m x 10.5mic | `$13.40` | `480` | `57.94` |

#### Ginnva – Industrial Packaging (6 Tape Products)
| ID | Internal AW SKU (`default_code`) | Vendor Code | Product Name | Vendor Price (USD) | On Hand Qty | Current AVCO `standard_price` (MUR) |
| --- | --- | --- | --- | --- | --- | --- |
| `14` | `TAMK24X40 339C` | `339C` | GINNVA Masking Tape 24mm x 40m (Beige) | `$0.3620` | `5,200` | `1.57` |
| `15` | `TAMK24X40 529C` | `529C` | GINNVA Masking Tape 24mm x 40m (Yellow) | `$0.6820` | `1,200` | `2.95` |
| `16` | `TAMK24X50 822A` | `822A` | GINNVA Washi Tape 24mm x 50m (Apple green) | `$0.6802` | `1,200` | `2.94` |
| `17` | `TAMK36X40 339C` | `339C` | GINNVA Masking Tape 36mm x 40m (Beige) | `$0.5430` | `600` | `2.35` |
| `18` | `TAMK48X40 339C` | `339C` | GINNVA Masking Tape 48mm x 40m (Beige) | `$0.7240` | `5,200` | `3.13` |
| `19` | `TAMK48X40 529C` | `529C` | GINNVA Masking Tape 48mm x 40m (Yellow) | `$1.3640` | `600` | `5.90` |

### 7.3 Landed Cost Service Products (`landed_cost_ok=True`, `split_method_landed_cost='by_current_cost_price'`)
| ID | Name | Reference Cost (MUR) |
| --- | --- | --- |
| `2` | Import Sea Freight | `116,921.25` |
| `3` | Port & Handling Charges (Non-VAT) | `24,810.40` |
| `4` | Customs Clearance & Agency Fees | `5,075.00` |
| `5` | Inland Container Transport | `7,930.00` |

*(Note: Duplicate landed-cost template records `id` `6`–`9` exist with `standard_price=0.0`; IDs `2`–`5` are the active ones used on `LC/2026/0001`.)*

---

## 8. Executed Odoo Transactions

### 8.1 UC2 – Sales Order (`S00001`)
- **Order:** `S00001` (`id: 1`), Customer `RT Knits Ltd`, state `sale`, total **MUR 6,900.00** (10 units of `CFLP350MM(B)` @ MUR 600.00 untaxed = MUR 6,000.00 + 15% VAT).
- **Delivery:** `WH/OUT/00001` (`stock.picking` `id: 1`, `outgoing`, state `confirmed`).

### 8.2 UC4 – Shared-Container Purchase Orders & Receipts
| PO | Vendor | Vendor Ref | Currency | Total (USD) | Import Ref | Vessel / Voyage | B/L | Container | Port ETA | Store ETS | Receipt | State |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `P00002` | LINPAC Packaging (Changzhou) Co., Ltd | `14485` | `USD` | `27,528.00` | `LP02JU26` | `CCNI ANDES Voy 629S` | `JC202607036` | `MNBU4027030` | `2026-08-09` | `2026-08-25` | `WH/IN/00001` | `done` |
| `P00003` | Hongkong Ginnva Holdings Limited | `14486` | `USD` | `8,426.04` | `GV01JU26` | `CCNI ANDES Voy 629S` | `JC202607036` | `MNBU4027030` | — | `2026-08-26` | `WH/IN/00002` | `done` |

- `P00002` has `04_CoLoaded_Import_Documents.pdf` attached in Chatter.
- Both POs use tax-free import lines (`taxes_id` cleared) so totals match the commercial invoices.

### 8.3 UC4 – Shared-Container Landed Cost (`LC/2026/0001`)
- **State:** `done`
- **Transfers:** `WH/IN/00001` (LINPAC) and `WH/IN/00002` (Ginnva)
- **Split Method:** `by_current_cost_price`
- **Cost Lines (Total: MUR 154,736.65):**
  - Import Sea Freight: `116,921.25` MUR
  - Port & Handling Charges (Non-VAT): `24,810.40` MUR
  - Customs Clearance & Agency Fees: `5,075.00` MUR
  - Inland Container Transport: `7,930.00` MUR
- **Apportionment Result:**
  - **LINPAC (`WH/IN/00001`):** **MUR 118,474.24** (**76.57%**) — vs. `05_Cost_Apportionment.xlsx`: `118,473.21` (76.56%)
  - **Ginnva (`WH/IN/00002`):** **MUR 36,262.41** (**23.43%**) — vs. `05_Cost_Apportionment.xlsx`: `36,263.44` (23.44%)

---

## 9. Known Configuration Notes

- **USD Currency Rate (`res.currency.rate` `id: 1`, date `2026-08-05`):** Currently set to `rate = 49.23` (`inverse_company_rate = 0.0203128...`), meaning Odoo interprets `1 MUR = 49.23 USD` instead of `1 USD = 49.23 MUR`. The landed cost percentage split (`76.57% / 23.43%`) is unaffected, but the AVCO `standard_price` values in `MUR` (Section 7.2) reflect this inverted rate.
- **Odoo MCP Server:** Configured in read-only mode (`ODOO_MCP_ENABLE_WRITES` not enabled); writes were executed via `odoo shell` (`docker exec -i aw_odoo odoo shell -d aw_mauritius_demo`).

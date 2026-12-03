# Stage 2 – Database Safety, Currency, Company and Master Data Corrections

**Project:** AW Mauritius Odoo 18.0 Implementation Assessment (UC2 & UC4)  
**Original Database (Preserved Untouched):** `aw_mauritius_demo`  
**Working Database (Corrected):** `aw_mauritius_work`  
**Date:** 2026-12-02

---

## 1. Backup Protection & Working Database Setup

### 1.1 Backup Locations & Scripts
- **Original Script (Unchanged):** `scripts/backup.sh` — runs `pg_dump` only (SQL without filestore). Executed on `aw_mauritius_demo`, producing:
  - `backups/aw_mauritius_demo_20261202_151423.sql` (`16 MB`, verified valid via `PostgreSQL database dump complete` footer).
- **Filestore Gap Identified:** `/var/lib/odoo/.local/share/Odoo/filestore/aw_mauritius_demo` (`16 MB`, `435` files) was **not** covered by `scripts/backup.sh`.
- **New Full-Backup Procedure:** Created `scripts/backup_full.sh` (without modifying `scripts/backup.sh`), which creates both a `pg_dump` SQL dump and a compressed tarball of the Odoo filestore, verifies both, and records SHA-256 checksums in `MANIFEST.txt`.
- **Verified Full Backup Location:** `backups/full_aw_mauritius_demo_20261202_151542/`
  - `aw_mauritius_demo.sql` (`16 MB`)
  - `aw_mauritius_demo_filestore.tar.gz` (`4.5 MB`, `855` tar entries)
  - `MANIFEST.txt` (SHA-256 verified)

### 1.2 Safe Working Database (`aw_mauritius_work`)
- **Action:** Restored `backups/full_aw_mauritius_demo_20261202_151542/aw_mauritius_demo.sql` into PostgreSQL database `aw_mauritius_work`, and extracted the filestore tarball into `/var/lib/odoo/.local/share/Odoo/filestore/aw_mauritius_work`.
- **Verification:**
  - `odoo shell -d aw_mauritius_work` loaded cleanly (`1` SO, `2` POs, `1` Landed Cost).
  - Attachment `id=526` (`04_CoLoaded_Import_Documents.pdf`) read from `aw_mauritius_work` filestore (`2,054,623` bytes).
  - HTTP `POST /web/database/list` confirmed `["aw_mauritius_demo", "aw_mauritius_work"]` served by `aw_odoo`.
  - `aw_mauritius_demo` remains completely untouched.

---

## 2. Currency Verification & Correction (`MUR` / `USD`)

### 2.1 Odoo 18 Implementation Verified in Source Code
Inspected `odoo.addons.base.models.res_currency`:
- `Currency._convert()` multiplies `from_amount * inverse_rate`.
- `Currency._compute_current_rate()` computes `currency.rate = currency_rates[currency] / currency_rates[MUR]` and `currency.inverse_rate = 1 / currency.rate`.
- In `CurrencyRate` (`res.currency.rate`):
  - `rate` / `company_rate` is labeled **`USD per MUR`** (units of foreign currency per 1 company currency unit).
  - `inverse_company_rate` is labeled **`MUR per USD`** (`1 / company_rate`).
- **Root Bug Found:** On `2026-08-05` (`res.currency.rate` `id=1`), `rate` had been stored as `49.23` (`1 MUR = 49.23 USD`, `1 USD = 0.0203128 MUR`).

### 2.2 Correction Applied (in `aw_mauritius_work` only)
- Updated `res.currency.rate` `id=1` (`2026-08-05`, matching Aqualine VAT Invoice `SFI 099750`: `USD 2,375.00 @ 49.23000 = MUR 116,921.25`):
  - `rate`: `0.020312817387771687` (`1.0 / 49.23`)
  - `company_rate` (`USD per MUR`): `0.020312817387771687`
  - `inverse_company_rate` (`MUR per USD`): `49.23`
- **Conversion Test Results (`2026-08-05`):**
  - `USD 1` -> **`49.23 MUR`** (passed)
  - `USD 100` -> **`4,923.00 MUR`** (passed)
  - `USD 2,375` -> **`116,921.25 MUR`** (passed)
- **Historical PO Date Behavior (`2026-06-09`):**
  - No exchange rate is documented for `2026-06-09` in the client source files (only `2026-08-05` `49.23` on Aqualine's VAT invoice and a provisional estimate `49.330` on `2026-07-23`).
  - Per instructions, **no fabricated rate was created for `2026-06-09`**. Note that Odoo's `Currency._get_rates()` includes a `rate_fallback` (`COALESCE(rate_query, rate_fallback, 1.0)`) that automatically uses the earliest defined rate (`2026-08-05`) when querying dates earlier than `2026-08-05`.

---

## 3. Company Configuration (`res.company` `id=1` in `aw_mauritius_work`)

Updated from verified headers in `04_CoLoaded_Import_Documents.pdf` (pp. 5, 7, 8):

| Field | Before | After (`aw_mauritius_work`) | Source |
| --- | --- | --- | --- |
| **Name** | `My Company` | `AW Wong Ltd` | `04_CoLoaded_Import_Documents.pdf`, pp. 5, 7, 8 |
| **Street** | *(blank)* | `AW Building, La Tour Koenig Industrial Estate` | pp. 5, 7, 8 |
| **City / ZIP** | *(blank)* | `Pointe Aux Sables` / `11109` | pp. 7, 8 |
| **Country / Currency** | `Mauritius` / `MUR` | `Mauritius` / `MUR` | Verified |
| **VAT Reg No.** | *(blank)* | `VAT20169109` | p. 5 |
| **Business Reg No. (BRN)** | *(blank)* | `C07019085` | pp. 5, 7, 8 |
| **Phone** | `03143198880` *(placeholder)* | `+230 271 1640` | pp. 1, 7, 8 |
| **Email** | `shahsyedawais78@gmail.com` *(personal)* | *(cleared / False — no general company email supplied)* | Verified |
| **Website** | *(blank)* | `https://www.awmauritius.com` | pp. 7, 8 |

---

## 4. Supplier & Product Verification and Corrections (`aw_mauritius_work`)

### 4.1 Suppliers (`res.partner`)
Verified against `03_Suppliers.csv` and `04_CoLoaded_Import_Documents.pdf` (no duplicate partners created):

| ID | Name | Country | Purchase Currency | Corrections Applied | Remaining Missing Source Info |
| --- | --- | --- | --- | --- | --- |
| `11` | `LINPAC Packaging (Changzhou) Co., Ltd` | China | `USD` | Added `street2='Jiangsu Province'` (already had street, Changzhou, `213164`, tel `+86 519 69650388`) | Email, BRN, VAT, Sage supplier code; payment term discrepancy (`50/50` PO vs `30/70` invoice) |
| `12` | `Hongkong Ginnva Holdings Limited` | Hong Kong | `USD` | Verified complete (`Flat A, 17/F, Wardley Centre, 9-11 Prat Avenue, Tsim Sha Tsui, Kowloon`, `export7@smithtape.cn`, `+86 754 88132705`) | BRN, VAT, payment terms, Sage supplier code |
| `13` | `Aqualine Logistics Ltd` | Mauritius | `MUR` | Added verified address (`3rd Floor Fon Sing Building, Edith Cavell Street, Port Louis 11302`), tel `+230 210 1046`, email `ecsaqua@intnet.mu`, website `https://www.aqualinelogistics.com`, BRN `C06022047`, VAT `VAT20186575` | — |
| `14` | `DDL Ltd` | Mauritius | `MUR` | Verified existing record | Address, BRN, VAT, contact info, supporting invoice for `MUR 7,930` |

### 4.2 Products (`product.template`) & UoM Migration Plan
- **Catalog Cleanup:** Archived 4 unused duplicate landed-cost product templates (`id=6, 7, 8, 9`, zero linked moves/orders/landed costs) without deleting records. Active catalog is now 15 products (11 storable SKUs + 4 landed-cost service products `id=2..5`).
- **All 11 Products Verified Against `02_Products.csv`:**
  - All 11 SKUs match `default_code`, product description/specs, `type='consu'` (`is_storable=True`), category (`Food Packaging` / `Industrial Packaging`), supplier (`LINPAC` / `GINNVA`), `USD` vendor price (`product.supplierinfo`), and Ginnva model codes (`339C`, `529C`, `822A`). No manufacturer codes invented for LINPAC (`product_code` left blank).
  - Updated LINPAC net roll weights from `04_CoLoaded_Import_Documents.pdf` p. 3 Packing List (`CFLP350MM(B)=6.78`, `CFLP350MM(S)=2.26`, `CFLP380MM(B)=7.36`, `CFLP380MM(B)12MIC=8.41`, `CFLP450MM(B)=8.72` kg).
- **UoM (`ROLL` vs `Units`) Investigation & Controlled Plan:**
  - Checked `stock.move` (`12` moves exist across the 11 SKUs) and `odoo.addons.stock.models.product.ProductTemplate.write()`.
  - Confirmed Odoo 18 raises `UserError` if `uom_id` is changed on any product with existing `stock.move` records.
  - **Controlled Approach Applied:** Created `ROLL` (`id=29`) in the `Unit` category (`uom_type='bigger'`, `factor_inv=1.0`, `1 ROLL = 1 Units`) and set `uom_po_id = ROLL` on all 11 SKUs so new Purchase Orders use `ROLL`, while preserving `uom_id = Units` on moved stock.
  - **Optional Full UoM Migration Plan (if `uom_id = ROLL` is later required on inventory):** Archive old `Units` products after zeroing stock -> recreate SKUs with `uom_id = ROLL` -> replay opening/receipts cleanly. Not executed blindly here to preserve existing history.

---

## 5. Inventory Valuation, Stock Quantities & AVCO Verification

### 5.1 Category Settings
- `Food Packaging` (`id=4`) & `Industrial Packaging` (`id=5`): `property_cost_method = 'average'` (AVCO), `property_valuation = 'manual_periodic'`.
- *Limitation:* Because `property_valuation = 'manual_periodic'`, stock receipts and landed costs do not auto-post `account.move` entries (`stock_in` / `stock_out` accounts are unset).

### 5.2 Stock Quantities & AVCO Consistency Check (Before Transaction Replay)
Existing `standard_price` values were **not** manually overwritten. As shown below, current AVCO costs in `aw_mauritius_work` are still inconsistent with true MUR values because historical receipts (`WH/IN/00001`, `WH/IN/00002`) and `LC/2026/0001` executed **before** the Stage 2 USD currency fix (`rate = 49.23` inverted):

| SKU | Qty On Hand | Supplier USD Price | Current SVL Total (MUR) | Current AVCO (MUR) | Expected AVCO @ `49.23` + LC (MUR) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `CFLP350MM(B)` | `1,260` | `$10.4000` | `56,663.11` | `44.97` | **`556.75`** |
| `CFLP350MM(S)` | `432` | `$3.6500` | `6,818.39` | `15.78` | **`195.40`** |
| `CFLP380MM(B)` | `360` | `$11.3200` | `17,621.81` | `48.95` | **`606.00`** |
| `CFLP380MM(B)12MIC` | `180` | `$13.0000` | `10,117.96` | `56.21` | **`695.94`** |
| `CFLP450MM(B)` | `480` | `$13.4000` | `27,812.14` | `57.94` | **`717.35`** |
| `TAMK24X40 339C` | `5,200` | `$0.3620` | `8,140.35` | `1.57` | **`19.38`** |
| `TAMK24X40 529C` | `1,200` | `$0.6820` | `3,537.97` | `2.95` | **`36.51`** |
| `TAMK24X50 822A` | `1,200` | `$0.6802` | `3,529.47` | `2.94` | **`36.41`** |
| `TAMK36X40 339C` | `600` | `$0.5430` | `1,409.22` | `2.35` | **`29.07`** |
| `TAMK48X40 339C` | `5,200` | `$0.7240` | `16,278.56` | `3.13` | **`38.76`** |
| `TAMK48X40 529C` | `600` | `$1.3640` | `3,537.99` | `5.90` | **`73.02`** |

*(Expected total inventory value = `USD 35,954.04 x 49.23` = `MUR 1,770,017.39` + `MUR 154,736.65` landed costs = **`MUR 1,924,754.04`**, vs current `MUR 155,466.97`.)*

---

## 6. Remaining Source-Data Limitations

1. **Selling Prices:** Blank for 10 of 11 products (`list_price = 1.0` default); only `CFLP350MM(B)` has `750.00` (sold at `600.00` on `S00001`).
2. **Ginnva USD 0.24 Variance:** PO `14486` (`$8,426.04`) vs Commercial Invoice `AW2601` (`$8,425.80`).
3. **LINPAC Payment Terms:** PO `14485` (`50% / 50%`) vs Commercial Invoice `LP02JU26` (`30% / 70%`).
4. **DDL Ltd Transport Invoice:** Missing supporting invoice for `MUR 7,930.00` and missing supplier BRN/VAT/address.
5. **Historical Exchange Rate on PO Date (`2026-06-09`):** Not documented in source files.
6. **Customer Profiles, Sage Codes, & Customs Refs:** Only 1 customer (`RT Knits Ltd`); TradeNet BOE, MACCS Release, and Env. Permit Expiry dates not supplied.
7. **Historical Receipts Replay Pending:** `P00002`, `P00003`, `LC/2026/0001`, and `S00001` still hold pre-fix valuation layers in `aw_mauritius_work` until controlled replay in the next stage.

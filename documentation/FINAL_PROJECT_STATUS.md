# Final Project Status – AW Mauritius Odoo 18.0 Assessment

**Assessment Date:** 2026-12-02  
**Working Database:** `aw_mauritius_work`  
**Scope:** UC2 (Commercial Order-to-Cash) & UC4 (Foreign Procurement and Customs Tracking)

---

## 1. Complete and Verified

- **Infrastructure & Full Backups:** `aw_odoo` (`18.0`) and `aw_postgres` (`16.16`) healthy; [backup_full.sh](file:///workspaces/aw-mauritius-odoo-assessment/scripts/backup_full.sh) archives both SQL and filestore with SHA-256 verification; `aw_mauritius_work` restored cleanly from verified backup while preserving `aw_mauritius_demo`.
- **Company & Currency Foundation (`aw_mauritius_work`):** Company updated to `AW Wong Ltd` (`VAT20169109`, `C07019085`); `USD` rate corrected to `1 USD = 49.23 MUR` (`rate = 0.020312817387771687`) and verified on `USD 1 / 100 / 2,375`.
- **UC4 Purchase Orders, Vendor Codes & PO PDFs:** `P00002` (LINPAC, `$27,528.00`) and `P00003` (Ginnva, `$8,426.04`) verified with shared container `MNBU4027030`, seal `ML-CN7951038`, B/L `JC202607036`, and Chatter PDFs; custom PO PDF report verified for both suppliers (`339C/529C/822A` for Ginnva, `-` for LINPAC).
- **UC4 Real-Time Valuation, Landed Cost & Aqualine Bill:** `WH/IN/00011`, `WH/IN/00012`, and `LC/2026/0005` (`154,736.65 MUR`) reconciled to exact Excel apportionment (`118,473.21` / `36,263.44`); Aqualine bill `BILL/2026/08/0001` (`SFI 099750`, `147,567.90 MUR`) posted without double-counting; all 11 AVCO unit costs verified (`CFLP350MM(B) = 556.7508 MUR`).
- **UC4 Permit Expiry Cron & Import Forecast Advisor:** Daily scheduled activity/Chatter alert cron + `aw.import.forecast` formula (`14d`/`30d` buffer, `1.3x` peak, live stock/incoming lookup) implemented and tested.
- **UC4 Receiving & Quality Checklist:** 7 inspection criteria implemented on `stock.picking` (`WH/IN/00011`, `WH/IN/00012`).
- **UC2 Margin Guardrail, BDM Approval, SoD & Credit/Delivery Hold:** Automatic `< 16%` hold on create/write, approval reset on line edits, `Markup` Chatter logging, dedicated non-admin security groups (`Jean-Luc`, `Priya`, `Marc`), server-side SoD enforcement, credit-limit block/override, Account Delivery Hold on `stock.picking`, and `WH/OUT/00021` delivery validated (`0 failed, 0 error(s) of 7 tests` + Playwright UI checks).

---

## 2. Implemented but Not Fully Tested

- **Multi-Browser Interactive Form-Click Walkthrough Across All 3 Sales Users in Playwright:** Server-side multi-user tests (`Jean-Luc`, `Marc`, `Priya`) passed in Odoo shell and automated `TransactionCase`, and key UC2/UC4 screens were verified in Playwright MCP, whereas interactive browser clicks under separate Jean-Luc/Marc/Priya browser cookies were exercised via Odoo shell user-impersonation rather than 3 concurrent browser logins.
- **Full Inventory UoM Migration (`Units` -> `ROLL` on `uom_id`):** Purchasing UoM (`uom_po_id`) is configured as `ROLL` (`1:1`), while `uom_id` remains `Units` due to Odoo's protection against changing `uom_id` on products with existing `stock.move` history (controlled migration plan documented in Stage 2).

---

## 3. Partially Implemented

- **Account Delivery Hold (Returned Cheques):** Credit-limit breach blocking (`credit + credit_to_invoice > credit_limit`) is implemented and tested on both `sale.order` and `stock.picking`, whereas returned-cheque tracking is not implemented because no returned-cheque register was supplied.
- **Vendor Billing for Full Import Shipment:** Aqualine Logistics Ltd (`SFI 099750`) is posted; LINPAC (`P00002`), Ginnva (`P00003`), and DDL (`MUR 7,930`) vendor bills remain open/unposted pending client confirmation on discrepancies/missing invoice.
- **Customer Master & Sales Pricing:** `RT Knits Ltd` is real client data; remaining pricing uses `[DEMO ASSUMPTION] AW Standard MUR Pricelist (Test Pricing)` and credit testing uses `[DEMO TEST] Credit Test Customer`.

---

## 4. Not Implemented

- **Customer Invoice Posting for `S00001` / `S00015–17`:** Sales Orders and warehouse deliveries (`WH/OUT/00021`) are confirmed/validated; customer invoicing (`account.move` out_invoice) was kept ready (`Create Invoice`) for live demo rather than pre-posted, except `S00015` remains ready to invoice.
- **Automated Returned-Cheque Blocking Workflow:** Cannot be built meaningfully without client banking/cheque-return rules and sample data.

---

## 5. Waiting for Client Information

1. **TradeNet BOE Reference, MACCS Release Notice & Environmental Permit Expiry Date** (`P00002` / `P00003`).
2. **DDL Ltd Supporting Transport Invoice (`MUR 7,930.00`)** and DDL BRN/VAT/contact master data.
3. **Resolution of Original Source Discrepancies:** Ginnva `$0.24` PO vs. Commercial Invoice variance (`$8,426.04` vs `$8,425.80`) and LINPAC payment terms (`50/50` PO vs `30/70` Commercial Invoice).
4. **Approved Selling Price List, Price Tiers & 3–5 Complete Customer Profiles** (BRN, VAT, rep, credit limit, district).
5. **Historical Daily Sales Volumes, Verified Supplier Lead Times & QC Measurement Tolerances** (plus Sage supplier account codes and `aw_mauritius_demo` promotion sign-off if `aw_mauritius_work` should replace `aw_mauritius_demo` after client review).

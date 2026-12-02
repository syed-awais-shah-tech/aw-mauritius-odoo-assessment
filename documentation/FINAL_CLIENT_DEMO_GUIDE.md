# Final Client Demonstration Guide – AW Mauritius (Odoo 18.0)

**Presenter Guide for:** Michel Ah-See (AW Wong Ltd / AW Mauritius)  
**Odoo URL:** `http://localhost:8069/web/database/selector`  
**Demo Database:** **`aw_mauritius_work`** *(Select `aw_mauritius_work` on the database selector; `aw_mauritius_demo` is kept untouched as the original pre-fix snapshot.)*  
**Security Note:** Never share or display actual passwords on screen. Log into each role using your separate browser profiles or private windows before the meeting starts.

---

## Demo Accounts (No Passwords Included)

| Role | Name | Login Email | Used In |
| --- | --- | --- | --- |
| **System / Back-Office** | Administrator | `shahsyedawais78@gmail.com` | Part A (UC4) |
| **Sales Rep** | Jean-Luc (Sales Rep) | `rep@awmauritius.com` | Part B (UC2) |
| **BDM / Approver** | Marc (BDM) | `bdm@awmauritius.com` | Part B (UC2) |
| **Independent Peer** | Priya (Sales Peer) | `peer@awmauritius.com` | Part B (UC2) |

---

## PART A – UC4: Foreign Procurement, Customs & Landed Costs

**Account to use:** Administrator (`shahsyedawais78@gmail.com`) on database `aw_mauritius_work`.

### Step A1: Show the 11 Sample Products & Stock Valuation
- **Where to click:** App Switcher (top-left grid icon) -> **Inventory** -> **Products** -> **Products** (or **Purchase** -> **Products** -> **Products**).
- **Value / Filter:** Switch to List view if in Kanban. Show the 11 SKUs (`CFLP350MM(B)` through `TAMK48X40 529C`).
- **Expected screen result:** All 11 AW products appear with exact internal references (`CFLP350MM(B)`, `TAMK24X40 339C`, etc.), on-hand quantities (`1,255`–`5,200` units), and true landed AVCO unit costs in **MUR** (e.g., `CFLP350MM(B)` = `556.75 Rs`).
- **What to explain to Michel:** *"Here are your 11 actual sample SKUs from Food Packaging and Industrial Packaging, costed using Average Cost (AVCO) in Mauritian Rupees after full landed-cost allocation."*
- **If it does not appear:** Check that the database in the top-right/URL is `aw_mauritius_work` and clear any search filters in the search bar.

### Step A2: Show Both Overseas Suppliers (and Local Logistics Vendors)
- **Where to click:** **Purchase** -> **Orders** -> **Vendors**.
- **Value to inspect:** Open **LINPAC Packaging (Changzhou) Co., Ltd** and **Hongkong Ginnva Holdings Limited** (also mention **Aqualine Logistics Ltd** and **DDL Ltd**).
- **Expected screen result:** LINPAC (`USD`, China address, tel `+86 519 69650388`) and Ginnva (`USD`, Hong Kong address, email `export7@smithtape.cn`) plus Aqualine (`MUR`, `VAT20186575`, `BRN C06022047`) appear with verified source details.
- **What to explain to Michel:** *"Foreign suppliers are configured in USD while local logistics/transport partners are in MUR. Fields not present in your source package—such as Sage account codes and DDL's missing invoice—were intentionally not invented."*
- **If it does not appear:** Clear the default search filter if `Vendors` only shows a subset.

### Step A3: Open LINPAC `P00002` (Vendor Codes, PDF & Shared Container)
- **Where to click:** **Purchase** -> **Orders** -> **Purchase Orders** -> click **`P00002`** (`14485`).
- **Expected screen result:** Header shows `LINPAC Packaging (Changzhou) Co., Ltd`, Vendor Reference `14485`, Currency `USD`, Total `$27,528.00`. The **Products** tab shows `AW SKU` (e.g., `CFLP350MM(B)`) and `Supplier Ref` (blank, since LINPAC prints no separate code).
- **Print PDF:** Click the gear icon (or **Print -> Purchase Order**) to download/open the `P00002` PDF.
  - **Expected PDF result:** Prints the **Import Ref `LP02JU26`**, **Container `MNBU4027030` / Seal `ML-CN7951038`**, **B/L `JC202607036`**, **Supplier Ref `-`** (no fabricated code), **Supplier Description**, quantities (`1,260`, `432`, etc.), and USD prices.
- **What to explain to Michel:** *"For LINPAC, Odoo keeps your internal AW SKU in the back office while printing the supplier-facing description on the PDF without inventing manufacturer codes."*
- **If it does not appear:** Verify `aw_mauritius_uc4` is upgraded and pop-ups/downloads are allowed in the browser.

### Step A4: Open GINNVA `P00003` (Vendor Codes `339C/529C/822A` & PDF)
- **Where to click:** **Purchase** -> **Orders** -> **Purchase Orders** -> click **`P00003`** (`14486`).
- **Expected screen result:** Vendor `Hongkong Ginnva Holdings Limited`, Ref `14486`, Currency `USD`, Total `$8,426.04`. Lines display `AW SKU` (`TAMK24X40 339C`, etc.) alongside **`Supplier Ref`** (`339C`, `529C`, `822A`).
- **Print PDF:** Click **Print -> Purchase Order**.
  - **Expected PDF result:** Prints **Supplier Ref** (`339C`, `529C`, `822A`), supplier tape descriptions, quantities, prices, and the shared container/seal/B/L header.
- **What to explain to Michel:** *"Unlike LINPAC, Ginnva uses model codes `339C`, `529C`, and `822A`. Odoo maps your internal AW SKUs directly to Ginnva's codes and prints them cleanly on the vendor PO."*
- **If it does not appear:** Refresh the page or verify you are on `P00003`.

### Step A5: Show Shared Container, Customs Tracking & Chatter Documents
- **Where to click:** Inside `P00002` or `P00003`, click the **`Import & Customs Tracking`** tab, then look at the **Chatter** panel on the right/bottom.
- **Expected screen result:**
  - **Vessel & Container:** Import Ref (`LP02JU26` / `GV01JU26`), Vessel (`CCNI ANDES Voy 629S`), B/L (`JC202607036`), Container (`MNBU4027030`), Seal (`ML-CN7951038`), Port ETA (`08/09/2026`), Store ETS (`08/25/2026` / `08/26/2026`).
  - **Customs, Permits & Forecasting:** `Env. Permit Status` badge (`Pending Permit Info`), `Pending Customs Docs` listing `TradeNet BOE Ref, MACCS Release Notice, Env. Permit Expiry`, and `Forecast Recommendation`.
  - **Chatter:** `04_CoLoaded_Import_Documents.pdf` attached and viewable.
- **What to explain to Michel:** *"Both co-loaded POs share the exact same container, seal, vessel, and B/L. Pending BOE, MACCS, and Environmental Permit numbers are explicitly flagged rather than fabricated, and a daily scheduled job automatically creates reminders 30 days before any permit expires."*
- **If it does not appear:** Scroll right/down if Chatter is collapsed on smaller screens.

### Step A6: Show Import Forecast Recommendations
- **Where to click:** **Purchase** -> **Orders** -> **Import Forecast Advisor**.
- **Expected screen result:** List of all 11 SKUs showing `Buffer Class` (`14` days Conventional), `Seasonal Multiplier` (`1.30x` Nov-Dec Peak vs `1.00x`), `Available Stock`, `Gross Requirement`, and `Recommended Reorder Qty`. Click **`CFLP350MM(B)`** to open the form and show the step-by-step **Formula & Calculation Breakdown**.
- **What to explain to Michel:** *"The advisor calculates reorder quantities using your 14-day/30-day safety buffer and 1.3x Nov-Dec peak rule against live warehouse stock. Two SKUs show clearly labelled Demo Assumptions; the other 9 honestly flag Missing Historical Sales Data until Sage history is imported. It never auto-creates POs without approval."*
- **If it does not appear:** Ensure you are under **Purchase -> Orders -> Import Forecast Advisor**.

### Step A7: Show Both Completed Receipts & Receiving Checklist
- **Where to click:** From `P00002`, click the **`Receipt`** smart button -> open **`WH/IN/00011`** (and from `P00003` open **`WH/IN/00012`**). Click the **`Receiving & Quality Checklist`** tab.
- **Expected screen result:** Status `Done`, received quantities match PO (`2,712` LINPAC rolls; `14,000` Ginnva rolls), and all 7 Receiving & Quality Checklist items are visible (with tolerances noted as pending client confirmation).
- **What to explain to Michel:** *"We preserved the original `WH/IN/00001` and `WH/IN/00002` audit trail and re-received `WH/IN/00011` and `WH/IN/00012` at the verified 49.23 USD/MUR rate alongside your 7 receiving criteria."*
- **If it does not appear:** Click the `Receipt` smart button on `P00002` / `P00003` and select the latest `Done` incoming transfer.

### Step A8: Show Landed Costs (`LC/2026/0001` vs. `LC/2026/0005`), Aqualine Bill & Valuation
- **Where to click:** **Inventory** -> **Operations** -> **Landed Costs**.
  - First mention **`LC/2026/0001`** (the pre-fix record preserved for audit history).
  - Then open **`LC/2026/0005`** (`Posted`). Click **`Valuation Adjustments`** tab, then click the **`Valuation`** smart button at the top.
- **Expected screen result:**
  - `LC/2026/0005` links both `WH/IN/00011` and `WH/IN/00012`, totaling **`154,736.65 Rs`** across the 4 lines (`116,921.25 + 24,810.40 + 5,075.00 + 7,930.00`) split **By Current Cost**.
  - `WH/IN/00011` (LINPAC) = **`118,473.21 Rs`**, `WH/IN/00012` (Ginnva) = **`36,263.44 Rs`** — matching `05_Cost_Apportionment.xlsx` to the penny!
  - Also open **Accounting -> Vendors -> Bills -> `BILL/2026/08/0001`** (`Aqualine Logistics Ltd`, `SFI 099750`, `147,567.90 Rs` incl. `761.25 Rs` VAT) to show zero double-counting through `110200 Stock Interim (Received)`.
- **What to explain to Michel:** *"By fixing the USD exchange rate to 49.23 and replaying cleanly, Odoo's shared-container landed cost matches your Excel workbook to the exact cent (118,473.21 vs 36,263.44 MUR), and Aqualine's invoice clears through the interim account without double-counting VAT or freight."*
- **If it does not appear:** Check **Inventory -> Operations -> Landed Costs** and clear any draft-only filter.

---

## PART B – UC2: Commercial Order-to-Cash & Margin Guardrails

**Goal:** Walk live through a quotation triggering `Low-Margin Hold`, Marc's BDM approval, Jean-Luc's blocked self-approval, and Priya's independent peer validation & delivery.

### Step B1: Log in as Jean-Luc & Create a Low-Margin Quotation
- **Account to use:** **`rep@awmauritius.com`** (Jean-Luc, Sales Rep) in Browser Window 1.
- **Where to click:** **Sales** -> **Orders** -> **Quotations** -> click **`New`**.
- **Values to enter:**
  - **Customer:** `RT Knits Ltd` (note Pricelist auto-populates `[DEMO ASSUMPTION] AW Standard MUR Pricelist (Test Pricing)`).
  - **Order Lines -> Add a product:** Select `[CFLP350MM(B)] LINCLAIR PVC Cling Film 350mm x 1500m x 10.5mic`.
    - *(Optional point to highlight)*: Pricelist auto-fills `750.00` MUR -> Margin shows **`25.77%`** (`>= 16%`).
  - Now set **Quantity** = `4` and change **Unit Price** to **`600.00`** (giving `7.21%` margin, below `16%`).
  - Click **Save** (cloud icon or click outside).
- **Expected screen result:** Because the margin (`7.21%`) is below `16%`, the quotation **automatically** moves to **`Low-Margin Hold`** with a red danger banner (`LOW-MARGIN HOLD: Gross margin is below 16%...`) and a Chatter audit log. Notice Jean-Luc **does not** have `Approve Margin Exception (BDM)` or `Peer Validate & Confirm` buttons.
- **What to explain to Michel:** *"As soon as Jean-Luc saves a quotation below your 16% gross margin threshold, Odoo automatically places it on Low-Margin Hold and blocks sending or confirming it."*
- **If it does not appear:** Ensure Unit Price `600.00` was saved (press Enter/Tab after typing `600.00` and click Save).

### Step B2: Log in as Marc (BDM) & Approve the Margin Exception
- **Account to use:** **`bdm@awmauritius.com`** (Marc, BDM) in Browser Window 2.
- **Where to click:** **Sales** -> **Orders** -> **Quotations** -> open the **`Low-Margin Hold`** quotation Jean-Luc just created.
- **Action:** Review the margin (`7.21%`) and click **`Approve Margin Exception (BDM)`** (orange warning button at top-left).
- **Expected screen result:**
  - Status moves to **`Pending Peer Review`** (blue info banner).
  - `BDM Margin Approved` is checked, `Margin Approved By` shows `Marc (BDM)` with timestamp.
  - Chatter logs `BDM MARGIN EXCEPTION APPROVED by Marc (BDM)`.
- **What to explain to Michel:** *"Only the BDM/MD role can see and execute the margin exception button. Every approval is permanently stamped with user, time, and Chatter audit trail."*
- **If it does not appear:** Refresh the quotation list in Marc's browser.

### Step B3: Demonstrate Self-Approval Rejection (Segregation of Duties)
- **Account to use:** **`rep@awmauritius.com`** (Jean-Luc) in Browser Window 1.
- **Where to click:** Refresh the same quotation in Jean-Luc's browser.
- **Expected screen result:** Even though the order is now `Pending Peer Review`, Jean-Luc **cannot** confirm his own quotation (the `Peer Validate & Confirm` button is restricted to Peer Reviewers, and even at the server/API level Odoo rejects `create_uid == env.user` with `Segregation of Duties Violation`).
- **What to explain to Michel:** *"Segregation of duties is enforced on the server—not just by hiding buttons. The person who prepared the quotation can never self-approve or confirm it."*

### Step B4: Log in as Priya & Peer Validate & Confirm
- **Account to use:** **`peer@awmauritius.com`** (Priya, Sales Peer) in Browser Window 3.
- **Where to click:** **Sales** -> **Orders** -> **Quotations** -> open the same **`Pending Peer Review`** quotation.
- **Action:** Click **`Peer Validate & Confirm`**.
- **Expected screen result:**
  - Quotation converts to **`Sales Order`** (`state = sale`).
  - `Peer Validated By` shows `Priya (Sales Peer)` with timestamp.
  - Chatter logs `PEER REVIEW VALIDATED & CONFIRMED by Priya (Sales Peer)`.
  - **`Delivery (1)`** smart button appears automatically at the top of the order.
- **Action (Show Delivery):** Click the **`Delivery`** smart button to open the generated `WH/OUT/...` warehouse picking (`Ready` / `assigned`, reserved for `4` rolls of `CFLP350MM(B)`).
- **What to explain to Michel:** *"Priya independently reviews and confirms the order, automatically generating the warehouse delivery order while preserving the complete approval audit trail."*
- **If it does not appear:** Refresh Priya's Quotations list (clear `My Quotations` filter if active so she sees all quotations).

### Step B5 (Optional Bonus): Show Credit-Limit Control
- **Where to show:** Open **`S00017`** (`[DEMO TEST] Credit Test Customer`) to show how a customer exceeding their credit limit (`7,500` > `5,000` test limit) was blocked until Marc clicked **`Override Credit Hold (BDM/MD)`**, and note that outgoing deliveries also enforce **Account Delivery Hold** if credit is breached before dispatch.

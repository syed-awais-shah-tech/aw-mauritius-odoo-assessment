# AW Mauritius — Odoo 20.0 Custom Addons (`aw-wintegra`)

Custom Odoo **20.0 Community Edition** modules implementing **UC2 (Commercial Order-to-Cash)** and **UC4 (Foreign Procurement & Customs Tracking)** for **AW Mauritius (AW Wong Ltd)**.

---

## Custom Modules (`addons/`)

### 1. `addons/aw_mauritius_uc2` (`20.0.2.0.0`) — UC2 Commercial Order-to-Cash
- **Dependencies:** `sale_management`, `sale_margin`, `account`, `stock`, `sale_stock`
- **Key Features:**
  - **16% Gross Margin Guardrail:** Automatically evaluates gross margin on quotation creation/editing and submission; holds quotations below `16.00%` in `Low-Margin Hold` (`margin_hold`), resets approvals on pricing/UoM/tax/line edits, and blocks manual cost overrides or RPC approval tampering.
  - **BDM Margin & Credit Overrides:** Dedicated privilege/group (`UC2 BDM / MD Margin & Credit Approver`) restricts exception approvals to authorized BDM/MD users with Chatter audit trail.
  - **Mandatory Independent Peer Review (SoD):** Dedicated group (`UC2 Independent Peer Reviewer`) + server-side `create_uid != env.user` Segregation of Duties enforcement on `Peer Validate & Confirm`.
  - **Credit-Limit & Account Delivery Hold:** Enforces projected credit-limit checks on confirmation and blocks outgoing `stock.picking` validation unless overridden by BDM/MD.

### 2. `addons/aw_mauritius_uc4` (`20.0.2.0.0`) — UC4 Foreign Procurement & Customs Tracking
- **Dependencies:** `purchase_stock`, `stock_landed_costs`, `mail`
- **Key Features:**
  - **Supplier Cross-Referencing & PO PDFs:** Displays internal AW SKUs and supplier cross-reference codes in PO lines and Purchase Order PDFs without fabricating missing vendor codes.
  - **Customs & Shared-Container Tracking:** Tracks Import Ref, Vessel/Voyage, B/L, Container No., Seal No., Port ETA, Store ETS, TradeNet BOE, MACCS Release Notice, and Environmental Permit Expiry with deduplicated daily `ir.cron` activity/Chatter alerts.
  - **Import Forecast Advisor (`aw.import.forecast`):** Multi-company (`ir.access`) reorder advisor implementing `MAX(0, (AvgDailyDemand * (LeadTime + BufferDays) * SeasonalMultiplier) - Available - Incoming)` with 14-day (conventional) / 30-day (compostable) buffers and `1.3x` Nov–Dec seasonal multiplier.
  - **Receiving & Quality Checklist (`stock.picking`):** Captures the 7 receiving inspection criteria on incoming warehouse receipts.

---

## Deployment & Documentation

- Deployment instructions for Odoo.sh (`loa-dev` → `staging` → `main`): [ODOOSH_DEPLOYMENT_GUIDE.md](ODOOSH_DEPLOYMENT_GUIDE.md)
- Detailed technical documentation and Odoo 18 → 20 migration audit: `docs/`

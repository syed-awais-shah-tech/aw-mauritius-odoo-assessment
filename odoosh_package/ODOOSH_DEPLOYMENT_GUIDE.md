# Odoo.sh Deployment Guide — AW Mauritius (`aw-wintegra`)

**Target Odoo.sh Project:** `aw-wintegra`  
**Target GitHub Repository:** `https://github.com/mahsee-wintegra/AW`  
**Target Odoo Version:** `20.0` Community Edition  
**Branches on Odoo.sh:**
- `loa-dev` — **Development** (fresh database per build + automated test suite)
- `staging` — **Staging** (neutralized copy of production database)
- `main` — **Production** (live client database)

> **Repository Separation Notice:**  
> Keep `syed-awais-shah-tech/aw-mauritius-odoo-assessment` separate from `mahsee-wintegra/AW`. Never push Docker Compose files, `.env`, `config/odoo.conf`, `backups/`, or `client_data/` to the client's Odoo.sh repository. Odoo.sh provisions and manages its own Odoo 20 server, `odoo.conf`, and PostgreSQL infrastructure.

---

## 1. Required Repository Structure

Copy the contents of `odoosh_package/` into the root of a local clone of `https://github.com/mahsee-wintegra/AW`:

```text
AW/
├── .gitignore
├── README.md
├── ODOOSH_DEPLOYMENT_GUIDE.md
├── requirements.txt
├── addons/
│   ├── aw_mauritius_uc2/
│   │   ├── __init__.py
│   │   ├── __manifest__.py
│   │   ├── models/
│   │   ├── security/
│   │   │   └── uc2_security.xml
│   │   ├── tests/
│   │   └── views/
│   └── aw_mauritius_uc4/
│       ├── __init__.py
│       ├── __manifest__.py
│       ├── data/
│       │   └── ir_cron_data.xml
│       ├── models/
│       ├── security/
│       │   └── ir.access.csv
│       ├── tests/
│       └── views/
└── docs/
    ├── MIGRATION_AUDIT.md
    ├── FINAL_PROJECT_STATUS.md
    ├── FINAL_ACCEPTANCE_TESTS.md
    ├── FINAL_CLIENT_DEMO_GUIDE.md
    ├── STAGE_1_SYSTEM_AUDIT.md
    ├── STAGE_2_DATA_AND_CURRENCY.md
    ├── STAGE_3_UC4_IMPLEMENTATION.md
    └── STAGE_4_UC2_IMPLEMENTATION.md
```

### Infrastructure Review (Why Certain Local Files Are Excluded)
| Item | Included for Odoo.sh? | Rationale |
| --- | --- | --- |
| `addons/` (`aw_mauritius_uc2`, `aw_mauritius_uc4`) | **Yes** | Contains the migrated Odoo 20 custom modules (`20.0.2.0.0`). |
| `requirements.txt` (root) | **Yes** | Audited: UC2 and UC4 use only Python stdlib (`datetime`) and Odoo-bundled `markupsafe`. Included at repo root for Odoo.sh build consistency with zero extra PyPI packages required. |
| `docker-compose.yml` | **No** | Odoo.sh runs its own managed container/server stack; Docker Compose is for local dev only. |
| `config/odoo.conf` / `.env` | **No** | Odoo.sh manages server config and DB credentials automatically. |
| `backups/` / `client_data/` / `scripts/` | **No** | Local backup scripts and confidential client files must never be pushed to GitHub/Odoo.sh. |

---

## 2. Where Custom Addons Must Be Placed & How Odoo.sh Detects Them

- Place `aw_mauritius_uc2` and `aw_mauritius_uc4` inside `addons/` at the repository root (`addons/aw_mauritius_uc2`, `addons/aw_mauritius_uc4`).
- **How Odoo.sh detects custom modules:** On every push, Odoo.sh recursively scans the Git repository for directories containing valid `__manifest__.py` and `__init__.py` files, automatically registers their parent directory (`addons/`) in `--addons-path`, and indexes the modules for testing and UI installation.
- Ensure no `__pycache__/`, `*.pyc`, or `*.pyo` files are committed (enforced by `.gitignore`).

---

## 3. Required Dependencies

### Odoo 20 Core Module Dependencies (Automatic)
- **`aw_mauritius_uc2`** (`20.0.2.0.0`): `sale_management`, `sale_margin`, `account`, `stock`, `sale_stock`
- **`aw_mauritius_uc4`** (`20.0.2.0.0`): `purchase_stock`, `stock_landed_costs`, `mail`

All dependencies are standard **Odoo 20 Community Edition** modules and require no Enterprise or third-party repositories.

### External Python Dependencies (`requirements.txt`)
- None required beyond standard Odoo 20 dependencies (`markupsafe` is already included by Odoo 20).

---

## 4. How to Install the Modules

### Option A — Via Odoo Web UI (Recommended after first build)
1. Open the Odoo.sh environment (`loa-dev` first, then `staging`, then `main`).
2. Enable **Developer Mode** (*Settings → General Settings → Activate the developer mode*).
3. Go to **Apps → Update Apps List** and click **Update**.
4. Clear the `Apps` search filter, search for `AW Mauritius`, and install:
   - **AW Mauritius - UC2 Commercial Order-to-Cash** (`aw_mauritius_uc2`)
   - **AW Mauritius - UC4 Foreign Procurement & Customs Tracking** (`aw_mauritius_uc4`)

### Option B — Via Odoo.sh Shell
Open the **Shell** tab for the target branch in Odoo.sh and run:
```bash
odoo-bin -d "$PGDATABASE" -i aw_mauritius_uc2,aw_mauritius_uc4 --stop-after-init
```

---

## 5. How to Update Modules

- **Automatic Odoo.sh Update (Version Bump Rule):**  
  When deploying updates to an existing environment (`staging` or `main`), **increment the `version` in `__manifest__.py`** (for example, `20.0.2.0.0` → `20.0.2.0.1`). Odoo.sh compares manifest versions on push/merge and automatically upgrades changed modules when the version number increases.
- **Manual Update via Odoo.sh Shell (if needed without waiting for version-triggered upgrade):**
  ```bash
  odoo-bin -d "$PGDATABASE" -u aw_mauritius_uc2,aw_mauritius_uc4 --stop-after-init
  ```

---

## 6. How to Inspect Build Logs

1. Open the **`aw-wintegra`** project in the Odoo.sh dashboard.
2. Select the target branch (`loa-dev`, `staging`, or `main`) and click **Builds**.
3. Click the build card for the commit to inspect:
   - **Build / Test Status:** Green indicates all installs and automated tests passed (`0 failed, 0 error(s)`).
   - **Logs (`install.log` / `test.log`):** Shows `pip install -r requirements.txt`, module installation, XML/RNG validation, and `--test-tags` results for `/aw_mauritius_uc2` and `/aw_mauritius_uc4`.
4. For runtime diagnostics on a live environment, open the **Logs** tab (`odoo.log`) in Odoo.sh for that branch.

---

## 7. Development → Staging → Production Promotion Workflow

### Step 1: Test on Development (`loa-dev`)
1. Clone `https://github.com/mahsee-wintegra/AW` into a **separate directory** (outside this assessment repo) and checkout `loa-dev`.
2. Copy the contents of `odoosh_package/` into that `AW` working tree, verify `git status` and `git diff`, commit, and push to `origin loa-dev` (only when authorized to deploy to client GitHub).
3. In Odoo.sh, wait for the `loa-dev` build to turn green and verify in build logs that all tests in `aw_mauritius_uc2` (`test_01`–`test_05`) and `aw_mauritius_uc4` (`test_01`–`test_05`) pass.
4. Connect to `loa-dev` UI, install both modules (or verify auto-install), and run smoke tests:
   - **UC2:** Create `< 16%` quotation (confirm `margin_hold`), BDM approval (`Marc`/BDM group), independent peer validation (`Peer Validate & Confirm`), SoD self-confirm block, and credit-limit/delivery hold checks.
   - **UC4:** Create foreign PO with vendor codes, check `Import & Customs Tracking` tab, print PO PDF (`Supplier Ref` column), verify `Import Forecast Advisor`, confirm receipt & 7-point QC checklist, and test `stock.landed.cost`.

### Step 2: Promote Changes to Staging (`staging`)
1. Merge `loa-dev` into `staging` (via GitHub Pull Request or `git merge loa-dev` on `staging` — or drag `loa-dev` onto `staging` in Odoo.sh if fast-forward merge is desired).
2. Odoo.sh automatically builds `staging` using an **anonymized/neutralized copy of Production** (outgoing mail & crons neutralized).
3. Verify in `staging` build logs that module upgrade/install succeeds cleanly against real production configuration (companies, currency `MUR`/`USD`, products, partners, security groups).
4. Assign UC2 security groups (`UC2 Independent Peer Reviewer`, `UC2 BDM / MD Margin & Credit Approver`) to the client's designated users and perform full UAT with Michel Ah-See.

### Step 3: Release Approved Changes to Production (`main`)
1. Confirm written client sign-off on `staging` UAT and verify there are no unmerged fixes left on `loa-dev` or `staging`.
2. Ensure manifest versions in `__manifest__.py` are incremented if updating already-installed modules on `main`.
3. Create an Odoo.sh manual backup of `main` before merging (Odoo.sh **Backups** tab).
4. Merge `staging` into `main` (via approved GitHub PR).
5. Monitor the `main` build logs until green, verify `aw_mauritius_uc2` and `aw_mauritius_uc4` status in **Apps** (`Installed`, `20.0.2.0.0`), verify the daily `AW UC4: Check Environmental Permit Expiry` scheduled action is active, and verify UC2 security group assignments on live users.

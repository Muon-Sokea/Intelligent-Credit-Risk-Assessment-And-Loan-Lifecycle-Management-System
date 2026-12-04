<div align="center">

# 🛡️ FinGuard AI

### Intelligent Credit Risk Assessment & Loan Lifecycle Management System

*An academic decision-support prototype for Cambodian banking workflows*

![Python](https://img.shields.io/badge/Python-3.10+-1E3A8A?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Frontend-0F2342?style=for-the-badge&logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Staff%20Auth-1B3A6B?style=for-the-badge&logo=sqlite&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-ML%20Scoring-2563EB?style=for-the-badge&logo=scikitlearn&logoColor=white)
![Theme](https://img.shields.io/badge/Theme-Khmer%20Navy%20%26%20Gold-D9A94E?style=for-the-badge)

[✨ Features](#-core-modules--workflows) •
[🔐 Roles & RBAC](#-user-roles--permissions) •
[🗂️ Structure](#️-project-structure) •
[🚀 Getting Started](#-getting-started) •
[⚠️ Prototype Limits](#️-important-notes--prototype-limits)

</div>

---

> [!IMPORTANT]
> **Decision-Support Prototype:** Machine-learning risk indicators and financial metrics support human review — they are **not** automated lending decisions. Do not store real customer PII or production credentials in a public repository.

---

## ✨ Core Modules & Workflows

FinGuard AI combines **authenticated staff management**, a **Khmer navy-and-gold dual-mode Streamlit UI** (Light & Dark themes), **7 banking lifecycle modules**, and a **scikit-learn credit-risk pipeline**.

### Banking & Lifecycle Modules (`frontend/app_pages/`)

| Section | Module | Key Capabilities |
| :--- | :--- | :--- |
| 📊 **Workspace** | **Dashboard** | Role-tailored KPIs, intake & assessment queues, overdue alerts, and portfolio snapshots |
| 📂 **Origination** | **Loan Applications & Document Vault** | Two-stage intake: **Customer Service** collects KYC/income packets (`DOC-XXXX`) in the Sensitive Document Vault → **Loan Officer** inspects pictures via a **read-only viewer** (`assets/jpg/`), requests missing docs back to CS, or converts verified packets into official applications (`FG-XXXX`) with PII masking for downstream roles |
| 🎯 **Assessment** | **Credit Assessment** | Borrower risk indicators, ML default-risk scoring (`ml_bridge.py`), financial inclusion signals, and analyst recommendations |
| 🧮 **Affordability** | **Debt Analysis** | Existing obligations, DTI / DSCR repayment capacity, and borrower stress-test simulations |
| 🏦 **Servicing** | **Loan Management** | Final lending decisions, loan disbursement (`LN-XXXX`), amortization schedules, repayment logging, and customer inquiries |
| 🚨 **Risk** | **Risk Monitoring** | Days past due (DPD), aging buckets, early-warning observations, and collection follow-ups |
| 📈 **Analytics** | **Banking Analytics** | Portfolio composition, credit-risk breakdowns, report exports, and macro stress testing |

### Cross-Cutting Platform Features

- **Authenticated Staff Access & Administration (`frontend/core/auth.py`):** SQLite-backed staff sign-in, initial single-use Administrator setup, registration approval queue, salted `scrypt` password hashing, and 1-hour single-use assisted password reset codes.
- **Khmer Navy-and-Gold UI (`frontend/components/branding.py`, `.streamlit/config.toml`):** Dual Light/Dark theme, collapsible dropdown sidebar sections, golden lotus heritage footer, and matching executive headers across banking and Admin workspaces.
- **AssistiveTouch Role Hub (`frontend/components/assistive_network.py`):** Floating bottom-right hub available across all pages for the **5 banking roles** (hidden on Login and Admin), featuring the live cross-role workflow network, Role Permissions matrix, searchable banking/ML Glossary, and Communication Feed.
- **Role Handoff Inbox (`frontend/components/handoff.py`):** Structured inter-role notifications (e.g., CS → Loan Officer document delivery, Loan Officer → CS missing-doc requests, Loan Officer → Credit Analyst assessment handoff).

---

## 🔐 User Roles & Permissions

FinGuard AI enforces centralized role-based access control ([`frontend/core/permissions.py`](frontend/core/permissions.py)) across **6 roles** with strict segregation of duties:

| Role | Scope & Core Responsibilities |
| :--- | :--- |
| 🛠️ **System Administrator** | **Staff Governance & System Config only** (zero access to banking/lending data): Staff Accounts, Pending Registrations, Role Management, Administrative Activity, Support Reports, System Configuration, and **About FinGuard AI** *(Admin-only)* |
| 👤 **Loan Officer** | Reviews CS Document Vault packets (**read-only picture viewer**), requests missing documents from CS, creates/edits/submits official loan applications, and enters initial debt/financial inputs |
| 🔍 **Credit Analyst** | Reviews applications *(direct PII masked)*, verifies checklists, evaluates DTI/DSCR & ML PD% risk scores, submits recommendations, and views Banking Analytics |
| 🧑‍💼 **Loan Manager** | Approves/rejects sensitive financial changes, makes final lending decisions, manages disbursement & repayments, and responds to risk escalations |
| 🛡️ **Risk Management Officer** | Monitors active portfolio exposure, DPD/PAR30 aging, records risk observations & collection follow-ups, and runs Banking Analytics *(direct PII masked)* |
| 🎧 **Customer Service Officer** | **Owns Document Collection** (creates/updates `DOC-XXXX` packets and re-uploads missing documents), records customer communications, and views permitted loan/repayment status |

---

## 🗂️ Project Structure

```text
Intelligent-Credit-Risk-Assessment-And-Loan-Lifecycle-Management-System/
├── .streamlit/config.toml        Dual-mode Khmer navy-and-gold theme config
├── frontend/
│   ├── app.py                    Authenticated entry point (Login, Admin, Banking Nav)
│   ├── config.py                 Centralized app & release metadata
│   ├── requirements.txt          Frontend runtime dependencies
│   ├── app_pages/                7 banking pages + Profile, Settings, Help & Support
│   ├── components/               Branding, Sidebar, AssistiveTouch Role Hub, Handoff,
│   │                             Profile, Settings, and Admin System Pages
│   ├── core/                     SQLite Auth, RBAC Permissions, State/Document Vault,
│   │                             Application Workflow, Calculations, Settings Store
│   ├── dialogs/                  Document Collection, Missing-Doc Request, Read-Only
│   │                             Picture Viewer, and New Loan Application dialogs
│   └── services/                 API client, data loader, and ML scoring bridge
├── assets/
│   ├── jpg/                      Mockup KYC & income pictures for read-only viewer
│   ├── png/                      Khmer gold visual accents (cloud, lotus, skyline, border)
│   └── svg/                      FinGuard AI vector logo
├── ml/                           Data cleaning, features, training, and evaluation pipeline
├── models/                       Trained model artifacts (model.joblib, metrics.json)
├── data/                         Raw/processed dataset locations & local SQLite DB (git-ignored)
├── docs/                         Architecture docs & PlantUML diagrams (ER, Use Case, Status Workflow)
├── reports/                      Evaluation reports and figures
└── tests/                        Automated pytest suite (auth, RBAC, Admin, UI, ML pipeline)
```

---

## 🚀 Getting Started

### 1. Setup Environment

```bash
python -m venv .venv
```

Activate the virtual environment:

- **Windows PowerShell:** `.\.venv\Scripts\Activate.ps1`
- **macOS / Linux:** `source .venv/bin/activate`

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

### 2. Run the Application Locally

From the project root:

```bash
python -m streamlit run frontend/app.py
```

Open **http://localhost:8501** in your browser. On first launch, complete the one-time **Initial Administrator Setup** to create your first `System Administrator` account, then add or approve banking staff accounts.

### 3. Deploy on Streamlit Community Cloud

| Setting | Value |
| :--- | :--- |
| **Branch** | `feature/new-ui` |
| **Main file path** | `frontend/app.py` |
| **Dependencies** | `requirements.txt` (or `frontend/requirements.txt`) |

### 4. ML Pipeline & Automated Tests

```bash
python -m ml.data.make_dataset    # Prepare processed dataset (requires raw CSV in data/raw/)
python -m ml.train                # Train, compare, evaluate, and save model artifacts
pytest                            # Run automated test suite
```

---

## ⚠️ Important Notes & Prototype Limits

- **Academic Prototype:** Not connected to production core banking, payment rails, or Credit Bureau Cambodia APIs.
- **Storage Split:** Staff accounts, roles, preferences, and admin audit logs persist in local SQLite (`data/staff_accounts.sqlite3`, git-ignored). Banking applications, Document Vault packets, handoffs, and repayment records run in **Streamlit session state** (in-memory demo data).
- **ML Artifacts:** Raw datasets (`data/raw/*.csv`) and trained model files (`models/*.joblib`) are git-ignored; rule-based risk indicators are used automatically when a trained model artifact is not present.
- **Additional Docs:** See [`docs/`](docs/) for detailed specifications (`ROLE_PERMISSIONS.md`, `STAFF_AUTHENTICATION.md`, `ADMINISTRATION_AND_SETTINGS.md`, `status_workflow.puml`, `er_diagram.puml`, `use_case_diagram.puml`).

---

<div align="center">

**🛡️ FinGuard AI** · Built to support, not replace, human lending judgment

</div>

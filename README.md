<div align="center">
 
# 🛡️ FinGuard AI
 
### Intelligent Credit Risk Assessment & Loan Lifecycle Management System
 
*A decision-support prototype for modern banking teams*
 
![Python](https://img.shields.io/badge/Python-3.10+-1E3A8A?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Frontend-0B1F4B?style=for-the-badge&logo=streamlit&logoColor=white)
![ML](https://img.shields.io/badge/ML-Default%20Risk%20Scoring-2563EB?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-Prototype-F59E0B?style=for-the-badge)
![Theme](https://img.shields.io/badge/Theme-Light%20%26%20Dark-0EA5E9?style=for-the-badge)
 
[✨ Features](#-seven-core-modules) •
[🔐 Roles](#-role-permission-summary) •
[🗂️ Structure](#️-project-structure) •
[🚀 Getting Started](#-getting-started) •
[⚠️ Limits](#️-current-prototype-limits)
 
</div>
 
---
 
> [!IMPORTANT]
> Model outputs and risk indicators **support human review**, they are **not automated lending decisions**. The staff-role selector and permission matrix provide a prototype workflow preview rather than production authentication.
 
---
 
## 🖥️ Frontend Overview (`frontend/`)
 
The FinGuard AI web application is built with **Streamlit** (`st.navigation` / `st.Page`) using a custom dual-mode (🌞 light & 🌙 dark) **navy-blue banking theme** defined in [`frontend/.streamlit/config.toml`](frontend/.streamlit/config.toml).
 
### 🧩 Seven Core Modules
 
| Section | Module | File | Key Capabilities |
| :--- | :--- | :--- | :--- |
| 📊 **Overview** | **Dashboard** | `frontend/app_pages/dashboard.py` | Role-focused portfolio snapshot, lending KPIs, risk distribution, and priority alerts |
| 📝 **Origination & Assessment** | **Loan Applications** | `frontend/app_pages/loan_applications.py` | Application intake, creation, filtering, correction requests, sensitive approvals, and borrower document collection |
| 🎯 **Origination & Assessment** | **Credit Assessment** | `frontend/app_pages/credit_assessment.py` | Borrower risk indicators, live ML default-risk scoring (`ml_bridge.py`), financial inclusion signals, analyst recommendations, and final decisions |
| 🧮 **Origination & Assessment** | **Debt Analysis** | `frontend/app_pages/debt_analysis.py` | Existing obligations tracking, DTI / DSCR repayment capacity calculations, and borrower stress-test scenarios |
| 🏦 **Lifecycle & Risk** | **Loan Management** | `frontend/app_pages/loan_management.py` | Disbursed loan accounts, amortization schedules, repayment logging, borrower follow-ups, and inquiry recording |
| 🚨 **Lifecycle & Risk** | **Risk Monitoring** | `frontend/app_pages/risk_monitoring.py` | Days past due (DPD), aging buckets, early-warning signals, and collection follow-ups |
| 📈 **Lifecycle & Risk** | **Banking Analytics** | `frontend/app_pages/banking_analytics.py` | Portfolio composition, risk & financial inclusion breakdowns, report exports, and macro-economic stress simulations |
 
### ⭐ Cross-Module Frontend Features
 
| | Feature | Description |
| :-: | :--- | :--- |
| 🔐 | **Role-Based Views & Permissions**<br>`frontend/utils/state.py` | Supports 5 banking staff roles plus **All roles (full preview)**, controlling both sidebar page access and in-page actions via `has_permission(...)`. |
| 📂 | **Document Collection Dialog**<br>`frontend/utils/document_collection.py` | Modal workflow for Customer Service Officers and Loan Officers to validate borrower contact details and upload required/optional KYC & income files (`JPG`, `PNG`, `PDF`, `SVG`), including ID/passport, Family Record Book / *Carnet de Résidence*, bank statement, income proof, borrower photo, and CBC form. |
| 📬 | **Role Handoff Inbox**<br>`frontend/utils/handoff.py` | Sidebar modal inbox for reading and sending inter-role case handoffs with one-click navigation directly to the target application. |
| 🕸️ | **Floating AssistiveTouch Role Network**<br>`frontend/utils/assistive_network.py` | Bottom-right interactive hub available on every page showing the live cross-role workflow network, ML scoring flow, and role permission matrix. |
| 🤖 | **ML Model Bridge**<br>`frontend/utils/ml_bridge.py` | Connects the Streamlit frontend to trained `models/model.joblib` and `models/metrics.json` artifacts when available, with graceful fallback to rule-based indicators. |
 
---
 
## 🔐 Role Permission Summary
 
| Role | Dashboard | Loan Applications | Credit Assessment | Debt Analysis | Loan Management | Risk Monitoring | Banking Analytics |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 👤 **Loan officer** | Own workload | Create, edit, submit, collect docs | Submit & view status | Enter initial financials | Follow up loans | View permitted alerts | — |
| 🔍 **Credit analyst** | Assessment workload | Review & request corrections | Manage assessment & recommend | Enter financials & evaluate | View | View | View credit analytics |
| 🧑‍💼 **Loan manager** | Overall performance | Approve/reject sensitive changes | Review & final lending decision | View | Manage disbursement & repayments | Manage monitoring | Export reports & macro stress |
| 🛡️ **Risk management officer** | Risk overview | View risk info | View risk results | View | View | Manage monitoring & alerts | Export reports & macro stress |
| 🎧 **Customer service officer** | Support workload | Limited view & collect docs | — | — | View terms & record inquiries | — | — |
 
---
 
## 🗂️ Project Structure
 
```text
📦 finguard-ai
├── 🖥️ frontend/
│   ├── .streamlit/config.toml     Dual-mode banking theme & server config
│   ├── app.py                     Main Streamlit entry point (st.navigation)
│   ├── requirements.txt           Frontend runtime dependencies
│   ├── app_pages/                 7 modular Streamlit pages
│   └── utils/                     State, RBAC permissions, document collection,
│                                  handoff inbox, AssistiveTouch network, ML bridge
├── 🧠 ml/                         Data cleaning, features, training, evaluation
├── 🤖 models/                     Trained model artifacts (model.joblib, metrics.json)
├── 💾 data/                       Raw, processed, and demo datasets
├── 📐 docs/                       PlantUML diagrams (ER & use case)
├── 📑 reports/                    Project report templates and figures
└── ✅ tests/                      Automated tests (pytest / unittest)
```
 
---
 
## 🚀 Getting Started
 
### 1️⃣ Setup
 
```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate
 
pip install -r frontend/requirements.txt
```
 
> [!TIP]
> Install the root `requirements.txt` as well if you plan to run the full ML pipeline or the test suite.
 
### 2️⃣ Run the Frontend Locally
 
```bash
cd frontend
python -m streamlit run app.py
```
 
Then open **http://localhost:8501** in your browser 🎉
 
### 3️⃣ Deploy on Streamlit Community Cloud ☁️
 
| Setting | Value |
| :--- | :--- |
| **Main file path** | `frontend/app.py` |
| **Dependencies** | `frontend/requirements.txt` |
 
### 4️⃣ ML Pipeline & Tests 🧪
 
```bash
python -m ml.data.make_dataset    # Prepare processed dataset
python -m ml.train                # Train, evaluate, and save model artifacts
pytest                            # Run automated tests
```
 
---
 
## ⚠️ Current Prototype Limits
 
> [!WARNING]
> This is a demo prototype, not a production banking system.
 
- 💽 Application, assessment, document-collection, handoff, and repayment records are stored in **Streamlit session state** (in-memory demo data; does not persist across restarts or users).
- 🎭 Role switching is a **UI preview mechanism**, not production authentication or backend RBAC enforcement.
- 🚫 Fraud detection, automated OCR/e-KYC verification, and production banking integrations are out of scope for this prototype.
 
---
 
<div align="center">
 
**🛡️ FinGuard AI** · Built to support, not replace, human lending judgment
 
</div>
 

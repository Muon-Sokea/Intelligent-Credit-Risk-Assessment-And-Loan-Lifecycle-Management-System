# FinGuard AI

**Intelligent Credit Risk Assessment and Loan Lifecycle Management System**

FinGuard AI is a Streamlit-based academic project designed to help banking staff manage loan applications, review credit risk, analyze borrower affordability, and monitor loan repayments.

The system brings together loan management, financial calculations, risk monitoring, banking analytics, and machine learning.

## Main Features

- **Dashboard** – View important loan and banking information.
- **Loan Applications** – Manage borrower details, Customer Service Document Collection Vault (`DOC-XXXX`), read-only document picture viewer (`assets/jpg/`), Loan Officer missing-document requests, PII masking, and official loan applications.
- **Credit Assessment** – Review borrower information and available credit-risk results.
- **Debt Analysis** – Calculate debt and repayment affordability.
- **Loan Management** – View loan records, repayment schedules, and outstanding balances.
- **Risk Monitoring** – Monitor overdue loans and risk indicators.
- **Banking Analytics** – Explore loan and portfolio information.
- **Staff Administration** – Manage staff accounts, roles, and account status.
- **Settings** – Manage personal preferences and view system information.

## User Roles

FinGuard AI supports six roles:

1. **System Administrator** – Manages staff accounts, permissions, and system settings.
2. **Loan Officer** – Registers and manages loan applications.
3. **Credit Analyst** – Reviews borrower information and performs credit assessments.
4. **Loan Manager** – Reviews applications and manages authorized loan decisions.
5. **Risk Management Officer** – Monitors credit and portfolio risks.
6. **Customer Service Officer** – Supports customer inquiries and permitted customer information tasks.

Each role has access to features according to its permissions.

## Technologies Used

The project uses:

- **Python** – Main programming language.
- **Streamlit** – User interface and web application.
- **pandas and NumPy** – Data processing and numerical operations.
- **scikit-learn** – Machine learning.
- **SQLite** – Staff and administration data storage.
- **Plotly, Matplotlib, and Seaborn** – Data visualization.
- **pytest** – Automated testing.

## Machine Learning

The repository includes a machine-learning pipeline for loan-status classification.

It includes data preprocessing, feature engineering, model training, and model evaluation. The recorded model comparison includes Gradient Boosting, Random Forest, Logistic Regression, and Decision Tree.

The dataset and trained model file are not included in the supplied project archive. They must be provided before retraining or running model inference locally.

## Project Structure

```text
FinGuard_AI/
├── frontend/       # Streamlit application and pages
├── ml/             # Machine-learning code
├── data/           # Dataset and SQLite database locations
├── models/         # Model information and saved model location
├── reports/        # Evaluation reports and figures
├── docs/           # Project documentation and diagrams
├── tests/          # Automated tests
├── assets/         # Images and logos
├── requirements.txt
└── README.md
```

## Installation

1. Clone or download the project.
2. Open a terminal in the project folder.
3. Create a virtual environment:

   ```bash
   python -m venv .venv
   ```

4. Activate the environment.

   **Windows PowerShell:**

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

5. Install the required packages:

   ```bash
   python -m pip install -r requirements.txt
   ```

## Run the Application

From the project root, run:

```bash
python -m streamlit run frontend/app.py
```

Then open the local URL shown in your terminal, usually:

```text
http://localhost:8501
```

## Important Notes

- FinGuard AI is an academic prototype, not a production banking system.
- Loan and repayment operations are demonstrations and are not connected to real banking or payment services.
- Machine-learning predictions are intended to support staff review, not replace authorized lending decisions.
- The supplied project uses session state for some banking workflow records. These records are not a shared, permanent banking database.
- Do not use real customer information or passwords in a public repository.

## Project Documentation

More detailed information is available in the `docs/` folder.


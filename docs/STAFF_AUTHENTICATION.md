# FinGuard AI staff access prototype

## Accounts and storage

The active application remains `frontend/app.py`. On first launch, `frontend/core/auth.py` creates `data/staff_accounts.sqlite3` and its tables:

- `staff`: unique Staff ID and email, scrypt password hash, account type/role, status, timestamps, and forced-password-change flag.
- `admin_activity`: immutable application-level record of account approvals, role changes, status changes, initial administrator creation, and password reset initiation.
- `password_reset_requests`: reset request state and timestamps.
- `staff_activity`: timestamped sign-in, profile, and password events attached to an individual Staff ID.

The database is created automatically when the app starts. Back it up with the same care as employee identity data. Passwords are never stored in plain text. Passwords require at least 10 characters, uppercase and lowercase letters, and a number.

## First administrator setup and recovery

On a fresh database, the application opens initial setup automatically instead of showing login or registration. The account is immediately active, has the separate `System Administrator` account type, and is protected by a database transaction that prevents repeat setup. A durable initialization event is recorded in `admin_activity` in the same transaction as the new account. Existing deployments that already contain a System Administrator are migrated by recording this marker when the schema is initialized. There is no public administrator registration or administrator promotion action.

For an actual deployment, organization IT/ownership should verify identity outside the app, approve a documented recovery ticket with two-person authorization, take a protected database backup, then use a controlled maintenance procedure to restore or replace the administrator account. Record the operator, authorization, time, and database change outside the app as well. The academic prototype does not provide a production-grade owner authority, MFA, email delivery, or tamper-resistant remote audit storage.

## Employee workflow

Staff register through one shared form. Registration creates a `Pending` account with no role. The administrator approves and assigns one of the five fixed banking roles, rejects the application, changes a staff role, or suspends/reactivates an account. Suspended, pending, rejected, and roleless accounts cannot sign in. Login accepts Staff ID or work email.

Forgot Password submits a generic-response request, avoiding account enumeration. An administrator reviews the request and initiates a reset. The app generates a temporary random credential for delivery through a separately verified private channel, records the reset event, and forces the employee to choose a new password before opening any workspace. The app itself does not send email or SMS.

## Roles and current navigation

| Role | Workspace pages | Main responsibility |
| --- | --- | --- |
| Loan Officer | Dashboard, Loan Applications, Debt Analysis | Application intake, permitted applicant edits, document verification, affordability review |
| Credit Analyst | Dashboard, Loan Applications, Credit Assessment, Debt Analysis | Document verification, risk analysis, and recommendations for manager review |
| Loan Manager | Dashboard, Loan Applications, Loan Management, Risk Monitoring, Banking Analytics | Final loan decisions, sensitive change review, disbursement and servicing |
| Risk Management Officer | Dashboard, Credit Assessment (read-only recommendation form), Risk Monitoring, Banking Analytics | Portfolio risk monitoring and collection follow-up |
| Customer Service Officer | Dashboard, Loan Management (read-only) | Borrower repayment and account information |
| System Administrator | Separate administration workspace | Staff identities and access only; no lending operation pages |

The existing application permission behavior remains in place for the banking workflows: Loan Officer and Customer Service edits are field limited; Credit Analyst recommendations cannot finalize a lending decision; only Loan Manager can approve/reject, disburse, record repayments, or review sensitive changes; Risk Officer recommendation forms are read-only. Sensitive financial edits become pending manager review, and the same Staff ID cannot approve its own pending change. Document checklist changes are available to Loan Officers and Credit Analysts; managers see them read-only.

## My Profile and sidebar

Every banking staff role gets the same My Profile page in a Personal sidebar group; the System Administrator opens the same profile component from the administration menu. The profile loads from the authenticated Staff ID, shows initials when no photo exists, and displays only fields present in the staff directory. Users can edit their own full name and change their own password after verifying the current password. Staff ID, work email, role, status, permissions, and administrator privileges remain protected. Successful sign-ins, profile edits, and password changes are stored in `staff_activity`; System Administrator profile history also includes only administration events performed by that administrator. Banking workflow events currently do not retain an individual Staff ID, so the profile does not claim to list them. Preferences has an explanatory empty state because no personal preference settings are currently supported.

All authenticated roles use the shared FinGuard AI branding, user identity, logout control, and decorative footer. Branding appears before navigation. Banking page links are rendered from the existing permission-filtered `st.navigation` registry, with its generated menu hidden so the shared sidebar can place branding first. The System Administrator keeps its existing section buttons and grouped destinations.

Logout is shared across account types. It clears authentication identity, role and navigation state, and transient credential/profile form values without touching persistent application data. Banking users return to the registered Dashboard route, where the authentication gate displays Login; the System Administrator returns directly to Login. Successful authentication and registration transitions also clear their transient credential inputs.

Login submits the Staff ID/email, password, and Remember Me value together through a Streamlit form. The identifier and password fields advertise the standard `username` and `current-password` autocomplete values so browser password managers can identify them. Missing-field feedback is shown only after a submitted form contains an empty value; credential verification, account status checks, and role retrieval continue through the existing authentication service.

Banking records and workflow activity are still stored in Streamlit session state in this prototype, as they were before the authentication work. Staff identities and administration audit events persist in SQLite. Production deployment should move banking records to an authorized shared transactional database and use centralized identity, MFA, encrypted backups, and durable audit controls.

## Administrator workspace

Overview shows account counts, recent registrations, and recent administrative activity. Pending Registrations supports review, role assignment, approval, and rejection. Staff Accounts supports search, status filtering, suspension/reactivation, and reset requests. Role Management changes among the five fixed roles. Administrative Activity is read-only and filterable. My Profile displays the signed-in administrator identity and recovery guidance. Administrators cannot assign the administrator account type.

## Startup

From the project root:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run frontend/app.py
```

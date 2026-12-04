# FinGuard AI Role and Action Permissions

This document describes the centralized policy in `frontend/core/permissions.py` and the workflow protections in `frontend/core/application_workflow.py`. The UI uses the same policy for navigation and controls; service functions enforce the protected action again before modifying a record. Roles are resolved from the authenticated staff account, not from a user-selected role field.

## Feature access matrix

| Feature | System Admin | Loan Officer | Credit Analyst | Loan Manager | Risk Officer | Customer Service |
|---|---:|---:|---:|---:|---:|---:|
| Dashboard | — | ✓ | ✓ | ✓ | ✓ | ✓ |
| Loan Applications | — | ✓ | ✓ | ✓ | — | ✓ |
| Credit Assessment | — | — | ✓ | ✓ | ✓ | — |
| Debt & Affordability | — | ✓ | ✓ | ✓ | ✓ | — |
| Loan Management | — | — | — | ✓ | ✓ | ✓ |
| Risk Monitoring | — | — | — | ✓ | ✓ | — |
| Banking Analytics | — | — | ✓ | ✓ | ✓ | — |
| Staff Administration | ✓ | — | — | — | — | — |
| My Profile | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Settings | Yes | Yes | Yes | Yes | Yes | Yes |
| About FinGuard AI | View | View | View | View | View | View |
| System Configuration | Yes | No | No | No | No | No |
| Help & Support | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |

The System Administrator uses the administration workspace and does not receive banking routes. Settings, About, Help & Support, and Role Inbox are shared utilities and do not grant access to banking decision features. Only the administrator can open System Configuration.

## Role-to-action matrix

| Action | System Admin | Loan Officer | Credit Analyst | Loan Manager | Risk Officer | Customer Service |
|---|---:|---:|---:|---:|---:|---:|
| Create loan application | — | ✓ | — | — | — | — |
| Edit intake/application fields | — | ✓ | — | — | — | — |
| Edit contact details | — | ✓ | — | — | — | ✓ |
| Upload customer documents | — | ✓ | — | — | — | ✓ |
| Verify document checklist | — | ✓ | ✓ | — | — | — |
| Submit complete application for assessment | — | ✓ | — | — | — | — |
| Request/track missing information | — | ✓ | ✓ | ✓ | — | ✓** |
| Review sensitive financial change | — | — | — | ✓ | — | — |
| Edit assessment evidence and submit recommendation | — | — | ✓ | — | — | — |
| Make final approve/reject decision | — | — | — | ✓ | — | — |
| Record disbursement | — | — | — | ✓ | — | — |
| Record official repayment transaction | — | — | — | ✓ | — | — |
| Record customer communication | — | — | — | — | — | ✓ |
| Record risk observation | — | — | — | — | ✓ | — |
| Respond to a risk observation / assign follow-up | — | — | — | ✓ | — | — |
| Close assigned risk follow-up | — | — | — | ✓ | ✓*** | — |
| Record collection follow-up | — | — | — | ✓ | ✓ | — |
| Manage staff accounts and registrations | ✓ | — | — | — | — | — |
| Edit staff directory information, roles, and account status | Yes | No | No | No | No | No |
| Edit global system configuration | Yes | No | No | No | No | No |
| Update personal Settings | Yes | Yes | Yes | Yes | Yes | Yes |
| Send and receive internal role handoffs | Yes | Yes | Yes | Yes | Yes | Yes |
| Edit own profile/change own password | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |

`**` Customer Service may record receipt of requested information. Loan Officers, Credit Analysts, and Loan Managers may update verification or close the internal request. No request sends an external message. `***` Risk Management may close only follow-ups assigned to that role; Loan Managers may close manager-owned follow-ups and review completion.

## Feature responsibilities by role

### System Administrator

- **Staff Administration:** review registrations, assign one of the five banking roles, change eligible staff roles, suspend/reactivate staff, initiate supported password resets, and inspect the read-only administrative activity log. The administration service verifies that the acting Staff ID belongs to an active administrator. Administrator accounts cannot be demoted or suspended through the staff controls.
- **Role Inbox:** receive internal staff handoffs, mark them read, and send coordination notes to banking staff roles. Inbox messages do not grant banking page access or decision permissions.
- **My Profile and Settings:** update permitted personal details and per-account preferences, change the administrator's own password, review personal activity, and log out. Global configuration is separate and administrator-only.
- **Banking features:** no dashboard, application, assessment, debt, loan management, risk, or analytics access.

### Loan Officer

- **Dashboard:** intake queue, applications awaiting assessment, document completeness, and an application list. It does not show decision or disbursement controls.
- **Loan Applications:** create applications, edit permitted intake fields, upload documents, maintain the checklist, request missing information, and submit only complete applications for Credit Analyst assessment. Financially sensitive edits are stored as pending changes for Loan Manager review.
- **Debt & Affordability:** review calculations and submit financial corrections through the same sensitive-change review workflow. It cannot certify creditworthiness or decide the loan.
- **My Profile:** self-service profile and password controls.

### Credit Analyst

- **Dashboard:** assessment queue, high-risk cases in the queue, completed/decided cases, and applications awaiting management decision.
- **Loan Applications:** read applicant details, verify documents, track requests/history, and request additional information. Applicant fields remain read-only.
- **Credit Assessment:** inspect risk indicators and available model outputs, update assessment evidence flags, and submit a reasoned recommendation. The service rejects recommendations without findings and never makes a final lending decision.
- **Debt & Affordability:** read-only calculation and stress-analysis view; source financial values cannot be overwritten here.
- **Banking Analytics:** view current portfolio and model analytics. Model results remain decision support, not automated decisions.
- **My Profile:** self-service controls.

### Loan Manager

- **Dashboard:** management decision queue, pending sensitive changes, approved loans awaiting disbursement, and overdue active loans.
- **Loan Applications:** review files, analyst recommendations, request status, audit history, and sensitive changes. It does not directly overwrite applicant details or an analyst's original report.
- **Credit Assessment / Debt & Affordability:** review-only; the Credit Analyst retains assessment authorship.
- **Loan Management:** make reasoned final decisions, review pending changes, record approved-loan disbursement and schedules, record repayments, and manage servicing operations supported by the prototype.
- **Risk Monitoring / Banking Analytics:** review portfolio exposure, risk trends, overdue status, and escalations; record operational collection follow-up; respond to Risk Officer observations, assign follow-up, and record management decisions. Manager responses are stored separately and do not overwrite the original observation.
- **My Profile:** self-service controls.

### Risk Management Officer

- **Dashboard:** active loan exposure, overdue counts, high-risk active loans, and portfolio exposure.
- **Credit Assessment / Debt & Affordability:** review-only risk indicators and affordability measures. It cannot modify assessment evidence or applicant financial details.
- **Loan Management:** read loan terms, schedules, balances, and repayment status. Disbursement, loan decisions, and repayment posting are disabled and denied by the service layer.
- **Risk Monitoring / Banking Analytics:** investigate watch-list cases, record severity-rated observations and recommended actions, review risk trends, and escalate observations to a Loan Manager through the existing internal handoff inbox. Complete only follow-ups assigned to Risk Management. Collection follow-up notes are operational observations, not payment transactions.
- **My Profile:** self-service controls.

### Customer Service Officer

- **Dashboard:** application follow-up, pending customer responses, missing-document cases, and recent recorded communications derived from available records.
- **Loan Applications:** view permitted application/status details, update only phone/email/province, upload customer-provided documents, record communications, request customer information, and acknowledge receipt. Employment, income, debt, requested terms, verification results, recommendations, and decisions are not editable.
- **Loan Management:** read-only loan terms and repayment schedule/history. No disbursement, payment, or term changes.
- **My Profile:** self-service controls.

## Personal Settings and System Configuration

- Every role has Personal, Settings, About FinGuard AI, and Help & Support navigation entries. Banking feature role assignments remain unchanged.
- Per-staff preferences (light/dark appearance and notification category choices) are stored by authenticated Staff ID. Only English is currently supported. The notification choices are stored preferences; no dispatcher or email/SMS delivery integration is present.
- Personal Settings permit name/phone edits and password changes. Staff ID, role, status, department, job title, and work email remain controlled fields. Email changes are available to administrators only because verification is not configured.
- System Configuration is administrator-only and stores organization display/contact information, system descriptions, registration availability, minimum password length (baseline cannot be weakened below 10), and a system-wide in-app announcement. Updates require a reason and create an administrator audit event.
- System version, release date, last updated date, development team, and support email display as ?Not configured? until supplied in `frontend/config.py`. Database health is checked safely; maintenance mode and ML health are not claimed because those controls are not implemented.
- Help & Support can save issue reports for administrator review. Email delivery is not configured.

## Workflow handoffs

1. Loan Officer completes intake, verifies the required checklist, and submits the case to the Credit Analyst queue.
2. Credit Analyst reviews evidence and affordability, records findings, and sends a recommendation to Loan Manager. An additional-information request routes back to the Loan Officer.
3. Loan Manager resolves sensitive-change requests and records a reasoned final decision. Approved loans may then be recorded as disbursed in this prototype.
4. Risk Management reviews active portfolio risk and escalates observations to Loan Manager.
5. Customer Service records communication and document collection; the internal request/handoff supports coordination with the Loan Officer.

Sensitive-change records preserve the proposed values, requester, reason, decision, and history; the original value remains until a Loan Manager approves. A self-requester cannot approve their own change. Approval marks the credit assessment as requiring reassessment before a final lending decision.

## Current implementation boundaries

- An additive SQLite migration extends the existing staff table and creates per-staff preference, global configuration, reset-token, and support-report tables. Existing accounts are preserved. Staff identities, administrator audit events, personal Settings, organization configuration, and reset token hashes persist across reruns and restarts. Banking application records, documents, handoffs, risk notes, and payments remain in Streamlit session state as in the existing prototype; they are not durable between sessions or users.
- Disbursement records a local prototype operation and generates a schedule; it does not transfer money. Repayment entries are in-session prototype records, not core banking transactions.
- Application ownership/assignment, customer email/SMS delivery, external document storage, MFA, centralized session revocation, and maintenance-mode gating are not implemented. Notification preferences are saved, but there is no in-app notification dispatcher. Reset codes are one-time, stored hashed, expire after one hour, and require manual delivery through a verified private channel.

## Run

```powershell
python -m streamlit run frontend/app.py
```

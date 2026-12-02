# Administration and Personal Settings

FinGuard AI keeps **My Profile**, personal **Settings**, **About FinGuard AI**, **Help & Support**, and administrator-only **System Configuration** as separate screens. Existing banking role permissions are unchanged; all roles receive the shared utility pages, and the System Administrator still has no banking decision features.

## Staff Administration

- The overview counts staff by the real account status and assigned role, shows role distribution, recent administrator activity, and quick navigation actions.
- The directory searches Staff ID, name, and work email; filters by role, status, and department; displays phone and last-login data when available; and paginates at 25 accounts. Streamlit's data table supports column sorting and the refresh action reloads persisted records.
- Staff details show identity, contact/employment data, registration/approval, role assignment, last login, and staff/admin activity history.
- Administrators can create banking-role accounts with a cryptographically generated one-time temporary password that must be changed at first sign-in. The plaintext is shown once and is never stored. Staff ID and work email are validated for case-insensitive uniqueness.
- Administrators can edit full name, work email, phone, department, job title, and branch. Staff ID, role, and status are controlled separately. Email must be valid and unique. Every profile edit requires confirmation and a reason and stores old/new values in the administrator audit log.
- Role changes require a reason and confirmation, are saved to the existing staff record, and take effect at the next rerun. The app re-reads the persisted account before page access; inactive users are signed out.
- Administrative mutations require the signed-in session to match the active persisted System Administrator account; supplying an administrator Staff ID alone is not sufficient.
- Active accounts can be suspended, suspended accounts archived, and suspended/archived accounts restored to Active. Each operation requires confirmation and a reason. Admin-role accounts cannot be role-changed, suspended, or archived through this interface, preventing loss of the last administrator.
- Permanent deletion is limited to unused Pending or Rejected accounts. Deletion requires typing the exact Staff ID and a reason, is denied when activity, audit, reset, support, or preference records reference the account, and retains a deletion audit entry. Archiving remains the preferred action.
- Pending registration approval preserves the submitted password hash, assigns one of the five banking roles, records approver/date, and writes an audit entry. Rejection and approval require a reason.
- New administrative audit entries retain the administrator Staff ID and name snapshot. Existing entries are backfilled with the current name when the original account is still available.

## Assisted password reset

The application has no email integration. It records a reset request for administrator review and does not claim to send email. After identity verification, an administrator can generate a cryptographically random one-time code. Only its SHA-256 hash is stored. The code expires after one hour, is shown once, and leaves the existing password unchanged until redeemed. The staff member redeems it with their Staff ID/email and a new password meeting the configured baseline. Reuse, expiry, wrong-account redemption, and inactive accounts are rejected and audited.

## Personal Settings

Every authenticated role has Account Settings, Notifications, Appearance, Security, About FinGuard AI, and Help & Support sections. The About and Help sections reuse the existing shared pages. Personal preferences are stored as JSON by Staff ID in the existing SQLite database. Name and phone may be edited by the staff member. Work email is administrator-controlled because verification is not configured; Staff ID, role, status, department, and job title remain managed fields.

Light/dark appearance and English language preferences are persisted. English is currently the only translated interface. Notification category choices are persisted for each account's assigned role, but this build has no in-app notification dispatcher or email/SMS delivery. The administrator can publish a system-wide in-app announcement through configuration.

Password changes verify the current password and store only a salted scrypt hash. Security settings show the last successful login and recent recorded sign-ins. Password length may be raised by an administrator but cannot be reduced below 10 characters; uppercase, lowercase, and numeric characters remain required. This application does not track/revoke other sessions or implement MFA/account lockout.

## System Configuration

Only an active System Administrator can save global configuration. Editable forms provide Save and Cancel actions; important changes require confirmation and a reason, and successful updates are written to `admin_activity` with old/new data. Supported saved values are:

- Organization name, address, phone, email, and website.
- A separate organization logo, stored as a validated PNG, JPEG, or WebP image up to 1 MB. This does not replace the FinGuard AI product logo.
- System display name and descriptions.
- Release notes for the About page (limited to 2,000 characters).
- New staff registration availability.
- Minimum password length.
- A system-wide in-app announcement.

Branch directory, arbitrary technical settings, email/SMS notification integrations, and role policy editing are not supported. Maintenance mode is explicitly unavailable because the current app has no maintenance gate. Health information reports application status as Unknown because there is no independent application health probe; it performs a real SQLite connection check and persists the last successful database check. It also reports whether case-insensitive Staff ID uniqueness is enforced or requires legacy-data review. ML status is based on whether a local model artifact exists (inference is not executed), and data status is based on whether the configured source dataset exists.

System full title, purpose, category, technology stack, version, release date, last-updated date, development team, and fallback support email are read from centralized project configuration. Release notes are editable by the administrator and stored in the database; unset release metadata remains “Not configured.” No release values or organization information are fabricated.

## Persistence and migration

`auth.init_db()` applies additive SQLite changes to the existing staff database. It adds staff contact/employment/approval/assignment/archive metadata and creates tables for per-staff preferences, global settings, single-use reset token hashes, support reports, organization logo assets, and health-check timestamps. It adds administrator-name snapshots to audit history and a case-insensitive Staff ID uniqueness index when existing records permit it. Existing staff rows, credentials, and administrator history are preserved. No existing banking records or database are reset.

Banking application workflow records, internal handoffs, risk notes, and prototype loan transactions remain in Streamlit session state, consistent with the pre-existing prototype. They are not durable across sessions or users.

## Run

From the project root:

```powershell
python -m streamlit run frontend/app.py
```

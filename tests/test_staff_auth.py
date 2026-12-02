"""Authentication lifecycle tests using an isolated SQLite database."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3
from types import SimpleNamespace

from frontend.core import auth, permissions, settings_store
from frontend.core.application_workflow import decide_change_review, save_application_changes


def _install_admin_identity(monkeypatch, staff_id):
    state = {
        "authenticated": True,
        "staff_role": auth.ADMIN,
        "staff_user": {"role": auth.ADMIN, "staff_id": staff_id},
    }
    fake_streamlit = SimpleNamespace(session_state=state)
    monkeypatch.setattr(auth, "st", fake_streamlit)
    monkeypatch.setattr(permissions, "st", fake_streamlit)


def test_first_admin_is_single_use_and_active(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    assert not auth.has_admin()
    ok, _ = auth.create_first_admin("Admin One", "IT-001", "it@example.test", "SecurePass123")
    assert ok
    assert auth.has_admin()
    ok, _ = auth.create_first_admin("Admin Two", "IT-002", "it2@example.test", "SecurePass123")
    assert not ok
    user, error = auth.authenticate("IT-001", "SecurePass123")
    assert error is None
    assert user["role"] == auth.ADMIN
    with sqlite3.connect(auth.DB_PATH) as db:
        stored_hash = db.execute("SELECT password_hash FROM staff WHERE staff_id='IT-001'").fetchone()[0]
        assert stored_hash != "SecurePass123" and len(stored_hash.split(":", 1)[1]) > 40
        assert db.execute("SELECT count(*) FROM admin_activity WHERE action=?", (auth.ADMIN_INITIALIZED_ACTION,)).fetchone()[0] == 1


def test_concurrent_setup_creates_only_one_administrator(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    auth.init_db()

    def create(index):
        return auth.create_first_admin(f"Admin {index}", f"IT-{index}", f"it{index}@example.test", "SecurePass123")[0]

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(create, (1, 2)))
    assert outcomes.count(True) == 1
    assert len([x for x in auth.accounts() if x["role"] == auth.ADMIN]) == 1
    assert auth.has_admin()


def test_setup_marker_stays_complete_after_admin_row_removed(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    assert auth.create_first_admin("Admin", "IT-1", "admin@example.test", "SecurePass123")[0]
    with sqlite3.connect(auth.DB_PATH) as db:
        db.execute("DELETE FROM staff WHERE role=?", (auth.ADMIN,))
    assert auth.has_admin()
    assert not auth.create_first_admin("Replacement", "IT-2", "other@example.test", "SecurePass123")[0]


def test_existing_admin_database_is_migrated_to_initialization_marker(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    with sqlite3.connect(auth.DB_PATH) as db:
        db.executescript("""
        CREATE TABLE staff (
            id INTEGER PRIMARY KEY, full_name TEXT NOT NULL, staff_id TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, role TEXT,
            status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE admin_activity (
            id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, actor TEXT NOT NULL,
            action TEXT NOT NULL, staff_id TEXT, detail TEXT NOT NULL
        );
        INSERT INTO staff(full_name,staff_id,email,password_hash,role,status,created_at,updated_at)
        VALUES('Existing Admin','IT-OLD','old@example.test','hash','System Administrator','Active','2026-01-01','2026-01-01');
        INSERT INTO admin_activity(timestamp,actor,action,staff_id,detail)
        VALUES('2026-01-01','IT-OLD','Existing action','IT-OLD','Existing history');
        """)
    assert auth.has_admin()
    with sqlite3.connect(auth.DB_PATH) as db:
        marker = db.execute("SELECT staff_id FROM admin_activity WHERE action=?", (auth.ADMIN_INITIALIZED_ACTION,)).fetchone()
        actor_name = db.execute("SELECT actor_name FROM admin_activity WHERE action='Existing action'").fetchone()
    assert marker == ("IT-OLD",)
    assert actor_name == ("Existing Admin",)


def test_legacy_case_insensitive_staff_id_collisions_are_preserved_and_reported(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    with sqlite3.connect(auth.DB_PATH) as db:
        db.executescript("""
        CREATE TABLE staff (
            id INTEGER PRIMARY KEY, full_name TEXT NOT NULL, staff_id TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, role TEXT,
            status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        INSERT INTO staff(full_name,staff_id,email,password_hash,role,status,created_at,updated_at)
        VALUES
            ('Staff One','EMP-CASE','one@example.test','hash','Loan Officer','Active','2026-01-01','2026-01-01'),
            ('Staff Two','emp-case','two@example.test','hash','Credit Analyst','Active','2026-01-01','2026-01-01');
        """)
    auth.init_db()
    assert len([item for item in auth.accounts() if item["staff_id"].lower() == "emp-case"]) == 2
    assert not auth.register("Staff Three", "Emp-Case", "three@example.test", "SecurePass123")[0]
    assert settings_store.system_health()["Staff ID integrity"].startswith("Review required")


def test_registration_requires_admin_approval_and_role(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    auth.create_first_admin("Admin", "IT-ADMIN", "admin@example.test", "SecurePass123")
    _install_admin_identity(monkeypatch, "IT-ADMIN")
    ok, _ = auth.register("A Staffer", "ST-01", "staff@example.test", "SecurePass123")
    assert ok
    assert not auth.register("Duplicate", "ST-01", "other@example.test", "SecurePass123")[0]
    assert not auth.register("Duplicate Email", "ST-02", "STAFF@example.test", "SecurePass123")[0]
    user, error = auth.authenticate("staff@example.test", "SecurePass123")
    assert user is None and "awaiting" in error
    person = next(account for account in auth.accounts() if account["staff_id"] == "ST-01")
    assert person["status"] == "Pending" and person["role"] is None
    assert auth.approve(person["id"], "Credit Analyst", "IT-ADMIN", "Approved after review")
    user, error = auth.authenticate("ST-01", "SecurePass123")
    assert error is None and user["role"] == "Credit Analyst"
    user, error = auth.authenticate("  STAFF@EXAMPLE.TEST  ", "SecurePass123")
    assert error is None and user["staff_id"] == "ST-01" and user["role"] == "Credit Analyst"
    assert not auth.authenticate("ST-01", "wrong")[0]


def test_suspend_reactivate_reject_and_admin_audit(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    auth.create_first_admin("Admin", "IT-1", "admin@example.test", "SecurePass123")
    _install_admin_identity(monkeypatch, "IT-1")
    auth.register("Staff", "ST-2", "s@example.test", "SecurePass123")
    staff = next(x for x in auth.accounts() if x["staff_id"] == "ST-2")
    auth.approve(staff["id"], "Loan Manager", "IT-1", "Approved after review")
    assert auth.set_status(staff["id"], "Suspended", "IT-1", "Leave pending review")
    assert "suspended" in auth.authenticate("ST-2", "SecurePass123")[1].lower()
    assert auth.set_status(staff["id"], "Active", "IT-1", "Returned to work")
    assert auth.authenticate("ST-2", "SecurePass123")[0]
    assert any(x["action"] == "Account suspended" for x in auth.activity())
    auth.register("Pending", "ST-3", "p@example.test", "SecurePass123")
    pending = next(x for x in auth.accounts() if x["staff_id"] == "ST-3")
    assert auth.reject(pending["id"], "IT-1", "Application did not meet requirements")
    assert "not approved" in auth.authenticate("ST-3", "SecurePass123")[1]


def test_password_reset_is_generic_admin_initiated_and_forces_new_password(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    auth.create_first_admin("Admin", "IT-1", "admin@example.test", "SecurePass123")
    _install_admin_identity(monkeypatch, "IT-1")
    auth.register("Staff", "ST-2", "s@example.test", "SecurePass123")
    staff = next(x for x in auth.accounts() if x["staff_id"] == "ST-2")
    auth.approve(staff["id"], "Loan Officer", "IT-1", "Approved after review")
    assert "If the account exists" in auth.request_password_reset("s@example.test")
    assert "If the account exists" in auth.request_password_reset("unknown@example.test")
    request = auth.reset_requests()[0]
    token = auth.initiate_password_reset(request["id"], "IT-1")
    assert token and auth.authenticate("ST-2", token)[0] is None
    user, error = auth.authenticate("ST-2", "SecurePass123")
    assert error is None and not user["must_change_password"]
    ok, _ = auth.redeem_password_reset("ST-2", token, "NewSecurePass123")
    assert ok
    assert not auth.redeem_password_reset("ST-2", token, "AnotherSecure123")[0]
    user, error = auth.authenticate("ST-2", "NewSecurePass123")
    assert error is None and not user["must_change_password"]


def test_sensitive_change_cannot_be_reviewed_by_same_staff_identity():
    record = {"status": "Under Review", "application_id": "APP-1", "loan_amount": 1000}
    ok, _ = save_application_changes(record, {"loan_amount": 1500}, "Loan officer", "Verified income", "EMP-7")
    assert ok
    review_id = record["pending_change_reviews"][0]["id"]
    ok, message = decide_change_review(record, review_id, "Loan manager", True, "Reviewed", "EMP-7")
    assert not ok and "own" in message
    ok, _ = decide_change_review(record, review_id, "Loan manager", True, "Reviewed", "EMP-8")
    assert ok and record["loan_amount"] == 1500

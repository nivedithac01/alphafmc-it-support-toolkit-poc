"""Tests for Azure AD / Active Directory User Lifecycle Manager."""
import pytest
from ad_user_lifecycle import (
    ADUserLifecycleManager, UserRole, AccountStatus
)


@pytest.fixture
def mgr():
    return ADUserLifecycleManager()


@pytest.fixture
def sarah(mgr):
    return mgr.create_account("Sarah", "Chen", "Technology Consulting")


@pytest.fixture
def james(mgr):
    return mgr.create_account("James", "Okafor", "Asset Management Advisory")


class TestAccountCreation:
    def test_username_format(self, sarah):
        assert sarah.username == "s.chen"

    def test_upn_format(self, sarah):
        assert sarah.upn == "s.chen@alphafmc.com"

    def test_display_name(self, sarah):
        assert sarah.display_name == "Sarah Chen"

    def test_initial_status_active(self, sarah):
        assert sarah.status == AccountStatus.ACTIVE
        assert sarah.is_active() is True

    def test_default_groups_for_tech(self, sarah):
        expected = {"Tech-All", "VPN-Users", "O365-E3", "Slack-Pro", "Jira-Users"}
        assert set(sarah.groups) == expected

    def test_default_groups_for_am(self, james):
        assert "Bloomberg-Access" in james.groups
        assert "AM-All" in james.groups

    def test_duplicate_account_raises(self, mgr, sarah):
        with pytest.raises(ValueError, match="already exists"):
            mgr.create_account("Sarah", "Chen", "Technology Consulting")

    def test_unknown_dept_gets_base_groups(self, mgr):
        acc = mgr.create_account("John", "Doe", "Unknown Department")
        assert "VPN-Users" in acc.groups
        assert "O365-E3" in acc.groups

    def test_custom_domain(self, mgr):
        acc = mgr.create_account("Ada", "Lovelace", "IT", domain="test.com")
        assert acc.upn == "a.lovelace@test.com"


class TestPasswordAndLockout:
    def test_reset_password_returns_temp(self, mgr, sarah):
        pw = mgr.reset_password(sarah.upn)
        assert "AlphaFMC" in pw

    def test_reset_clears_failed_attempts(self, mgr, sarah):
        sarah.failed_login_attempts = 3
        mgr.reset_password(sarah.upn)
        assert sarah.failed_login_attempts == 0

    def test_reset_updates_timestamp(self, mgr, sarah):
        original = sarah.password_last_set
        mgr.reset_password(sarah.upn)
        assert sarah.password_last_set >= original

    def test_reset_deleted_account_raises(self, mgr, sarah):
        sarah.status = AccountStatus.DELETED
        with pytest.raises(ValueError, match="deleted"):
            mgr.reset_password(sarah.upn)

    def test_failed_login_increments(self, mgr, sarah):
        mgr.record_failed_login(sarah.upn)
        assert sarah.failed_login_attempts == 1

    def test_lockout_at_threshold(self, mgr, sarah):
        for _ in range(5):
            mgr.record_failed_login(sarah.upn)
        assert sarah.status == AccountStatus.LOCKED

    def test_custom_lockout_threshold(self, mgr, sarah):
        for _ in range(3):
            mgr.record_failed_login(sarah.upn, lockout_threshold=3)
        assert sarah.status == AccountStatus.LOCKED

    def test_failed_login_ignored_when_inactive(self, mgr, sarah):
        sarah.status = AccountStatus.DISABLED
        mgr.record_failed_login(sarah.upn)
        assert sarah.failed_login_attempts == 0

    def test_unlock_account(self, mgr, sarah):
        for _ in range(5):
            mgr.record_failed_login(sarah.upn)
        assert sarah.status == AccountStatus.LOCKED
        mgr.unlock_account(sarah.upn)
        assert sarah.status == AccountStatus.ACTIVE
        assert sarah.failed_login_attempts == 0

    def test_unlock_non_locked_raises(self, mgr, sarah):
        with pytest.raises(ValueError, match="not locked"):
            mgr.unlock_account(sarah.upn)

    def test_reset_unlocks_locked(self, mgr, sarah):
        for _ in range(5):
            mgr.record_failed_login(sarah.upn)
        assert sarah.status == AccountStatus.LOCKED
        mgr.reset_password(sarah.upn)
        assert sarah.status == AccountStatus.ACTIVE


class TestGroupManagement:
    def test_add_to_group(self, mgr, sarah):
        mgr.add_to_group(sarah.upn, "Special-Project")
        assert "Special-Project" in sarah.groups

    def test_add_duplicate_group_idempotent(self, mgr, sarah):
        original_count = len(sarah.groups)
        mgr.add_to_group(sarah.upn, "Tech-All")  # Already in groups
        assert len(sarah.groups) == original_count

    def test_remove_from_group(self, mgr, sarah):
        mgr.remove_from_group(sarah.upn, "Tech-All")
        assert "Tech-All" not in sarah.groups

    def test_remove_nonexistent_group_no_error(self, mgr, sarah):
        mgr.remove_from_group(sarah.upn, "Nonexistent-Group")  # Should not raise


class TestDepartmentTransfer:
    def test_change_department_updates_groups(self, mgr, sarah):
        mgr.change_department(sarah.upn, "Finance")
        assert "Finance-All" in sarah.groups
        assert "Tech-All" not in sarah.groups

    def test_shared_groups_preserved(self, mgr, sarah):
        # VPN-Users and O365-E3 are in both Tech and Finance
        mgr.change_department(sarah.upn, "Finance")
        assert "VPN-Users" in sarah.groups
        assert "O365-E3" in sarah.groups

    def test_dept_specific_groups_removed(self, mgr, sarah):
        mgr.change_department(sarah.upn, "Finance")
        assert "Jira-Users" not in sarah.groups
        assert "Tech-All" not in sarah.groups

    def test_department_field_updated(self, mgr, sarah):
        mgr.change_department(sarah.upn, "HR")
        assert sarah.department == "HR"


class TestOffboarding:
    def test_disable_account(self, mgr, sarah):
        mgr.disable_account(sarah.upn, "Resigned")
        assert sarah.status == AccountStatus.DISABLED
        assert sarah.groups == []
        assert sarah.disabled_reason == "Resigned"

    def test_disable_already_deleted_raises(self, mgr, sarah):
        sarah.status = AccountStatus.DELETED
        with pytest.raises(ValueError, match="already deleted"):
            mgr.disable_account(sarah.upn, "Test")


class TestReporting:
    def test_stale_account_no_login(self, mgr, sarah):
        stale = mgr.stale_account_report()
        assert sarah in stale  # No login recorded

    def test_stale_excludes_disabled(self, mgr, sarah):
        mgr.disable_account(sarah.upn, "Offboarded")
        stale = mgr.stale_account_report()
        assert sarah not in stale

    def test_locked_accounts(self, mgr, sarah, james):
        for _ in range(5):
            mgr.record_failed_login(sarah.upn)
        locked = mgr.locked_accounts()
        assert sarah in locked
        assert james not in locked

    def test_account_summary_format(self, mgr, sarah):
        summary = mgr.account_summary(sarah.upn)
        assert "Sarah Chen" in summary
        assert "Active" in summary
        assert "Technology Consulting" in summary


class TestAuditLog:
    def test_create_logged(self, mgr, sarah):
        log = mgr.audit_log(sarah.upn)
        actions = [e["action"] for e in log]
        assert "CREATE" in actions

    def test_all_actions_logged(self, mgr, sarah):
        mgr.reset_password(sarah.upn)
        mgr.add_to_group(sarah.upn, "Temp-Group")
        mgr.remove_from_group(sarah.upn, "Temp-Group")
        log = mgr.audit_log(sarah.upn)
        actions = [e["action"] for e in log]
        assert "PASSWORD_RESET" in actions
        assert "GROUP_ADD" in actions
        assert "GROUP_REMOVE" in actions

    def test_audit_filtered_by_upn(self, mgr, sarah, james):
        mgr.reset_password(sarah.upn)
        log = mgr.audit_log(sarah.upn)
        assert all(e["upn"] == sarah.upn for e in log)

    def test_full_audit_log(self, mgr, sarah, james):
        full_log = mgr.audit_log()
        upns = {e["upn"] for e in full_log}
        assert sarah.upn in upns
        assert james.upn in upns

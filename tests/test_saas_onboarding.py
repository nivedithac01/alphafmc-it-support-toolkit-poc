"""Tests for SaaS Onboarding Automation."""
import pytest
from saas_onboarding import (
    SaaSOnboardingManager, Employee, Platform, AccessStatus, SaaSLicence
)


@pytest.fixture
def manager():
    mgr = SaaSOnboardingManager()
    mgr.register_employee(Employee(
        emp_id="T001",
        full_name="Alice Brown",
        email="a.brown@alphafmc.com",
        department="Technology Consulting",
        manager_email="manager@alphafmc.com",
        start_date="2026-04-07",
    ))
    mgr.register_employee(Employee(
        emp_id="T002",
        full_name="Bob Smith",
        email="b.smith@alphafmc.com",
        department="Finance",
        manager_email="manager@alphafmc.com",
        start_date="2026-04-07",
    ))
    return mgr


class TestEmployeeRegistration:
    def test_register_employee(self, manager):
        emp = manager.get_employee("T001")
        assert emp.full_name == "Alice Brown"
        assert emp.email == "a.brown@alphafmc.com"

    def test_duplicate_registration_raises(self, manager):
        with pytest.raises(ValueError, match="already registered"):
            manager.register_employee(Employee(
                emp_id="T001",
                full_name="Duplicate",
                email="dup@alphafmc.com",
                department="IT",
                manager_email="m@alphafmc.com",
                start_date="2026-04-07",
            ))

    def test_get_unknown_employee_raises(self, manager):
        with pytest.raises(KeyError, match="not found"):
            manager.get_employee("UNKNOWN")

    def test_display_name(self, manager):
        emp = manager.get_employee("T001")
        assert emp.display_name() == "A.Brown"


class TestProvisioning:
    def test_provision_all_platforms(self, manager):
        results = manager.provision("T001")
        assert len(results) == len(list(Platform))
        assert all(s == AccessStatus.PROVISIONED for s in results.values())

    def test_provision_subset(self, manager):
        results = manager.provision("T001", [Platform.SLACK, Platform.ZOOM])
        assert Platform.SLACK in results
        assert Platform.ZOOM in results
        assert Platform.BOX not in results
        assert results[Platform.SLACK] == AccessStatus.PROVISIONED

    def test_provisioned_licence_has_account_id(self, manager):
        manager.provision("T001", [Platform.SLACK])
        emp = manager.get_employee("T001")
        lic = emp.licences[Platform.SLACK]
        assert lic.account_id is not None
        assert "alphafmc" in lic.account_id

    def test_provisioned_licence_has_timestamp(self, manager):
        manager.provision("T001", [Platform.BOX])
        emp = manager.get_employee("T001")
        lic = emp.licences[Platform.BOX]
        assert lic.provisioned_at is not None

    def test_licence_type_defaults(self, manager):
        manager.provision("T001", [Platform.SLACK, Platform.ZOOM, Platform.BOX, Platform.JIRA])
        emp = manager.get_employee("T001")
        assert emp.licences[Platform.SLACK].licence_type == "Pro"
        assert emp.licences[Platform.ZOOM].licence_type == "Licensed"
        assert emp.licences[Platform.BOX].licence_type == "Business"
        assert emp.licences[Platform.JIRA].licence_type == "Standard"


class TestDeprovisioning:
    def test_deprovision_all(self, manager):
        manager.provision("T001")
        results = manager.deprovision("T001")
        assert all(s == AccessStatus.DEPROVISIONED for s in results.values())

    def test_deprovision_subset(self, manager):
        manager.provision("T001")
        results = manager.deprovision("T001", [Platform.SLACK, Platform.ZOOM])
        assert results[Platform.SLACK] == AccessStatus.DEPROVISIONED
        assert results[Platform.ZOOM] == AccessStatus.DEPROVISIONED

    def test_deprovision_unprovisioned_returns_failed(self, manager):
        results = manager.deprovision("T001", [Platform.SLACK])
        assert results[Platform.SLACK] == AccessStatus.FAILED

    def test_deprovision_timestamp_set(self, manager):
        manager.provision("T001", [Platform.BOX])
        manager.deprovision("T001", [Platform.BOX])
        emp = manager.get_employee("T001")
        assert emp.licences[Platform.BOX].deprovisioned_at is not None

    def test_double_deprovision_idempotent(self, manager):
        manager.provision("T001", [Platform.JIRA])
        manager.deprovision("T001", [Platform.JIRA])
        # Second deprovision should skip (already deprovisioned)
        results = manager.deprovision("T001", [Platform.JIRA])
        assert results[Platform.JIRA] == AccessStatus.DEPROVISIONED


class TestLicenceCounts:
    def test_active_licence_count(self, manager):
        manager.provision("T001", [Platform.SLACK, Platform.ZOOM])
        manager.provision("T002", [Platform.SLACK])
        counts = manager.active_licence_count()
        assert counts[Platform.SLACK] == 2
        assert counts[Platform.ZOOM] == 1
        assert counts[Platform.BOX] == 0

    def test_count_drops_after_deprovision(self, manager):
        manager.provision("T001", [Platform.SLACK])
        assert manager.active_licence_count()[Platform.SLACK] == 1
        manager.deprovision("T001", [Platform.SLACK])
        assert manager.active_licence_count()[Platform.SLACK] == 0


class TestAuditLog:
    def test_provision_logged(self, manager):
        manager.provision("T001", [Platform.SLACK])
        log = manager.audit_log("T001")
        actions = [e["action"] for e in log]
        assert "PROVISION" in actions

    def test_deprovision_logged(self, manager):
        manager.provision("T001", [Platform.SLACK])
        manager.deprovision("T001", [Platform.SLACK])
        log = manager.audit_log("T001")
        actions = [e["action"] for e in log]
        assert "DEPROVISION" in actions

    def test_audit_filtered_by_emp(self, manager):
        manager.provision("T001", [Platform.SLACK])
        manager.provision("T002", [Platform.SLACK])
        log = manager.audit_log("T001")
        assert all(e["emp_id"] == "T001" for e in log)


class TestAccessSummary:
    def test_access_summary_format(self, manager):
        manager.provision("T001", [Platform.SLACK])
        summary = manager.access_summary("T001")
        assert "Alice Brown" in summary
        assert "Slack" in summary
        assert "Provisioned" in summary

    def test_access_summary_no_licences(self, manager):
        summary = manager.access_summary("T001")
        assert "No licences" in summary

"""Tests for Halo-Style Incident Tracker."""
import pytest
from datetime import datetime, timedelta
from incident_tracker import (
    IncidentTracker, Priority, IncidentStatus, Category, SLA_TARGETS
)


@pytest.fixture
def tracker():
    return IncidentTracker(agent_name="Test Agent")


@pytest.fixture
def open_p1(tracker):
    return tracker.open_incident(
        "Network outage", "All users affected", Priority.P1, Category.NETWORK, "user@test.com"
    )


@pytest.fixture
def open_p3(tracker):
    return tracker.open_incident(
        "Software install", "Need Adobe", Priority.P3, Category.SOFTWARE, "user@test.com"
    )


class TestIncidentCreation:
    def test_open_incident_creates_id(self, tracker):
        inc = tracker.open_incident("Test", "Desc", Priority.P2, Category.HARDWARE, "u@t.com")
        assert inc.incident_id == "INC-0001"

    def test_sequential_ids(self, tracker):
        inc1 = tracker.open_incident("A", "D", Priority.P1, Category.SAAS, "u@t.com")
        inc2 = tracker.open_incident("B", "D", Priority.P2, Category.SAAS, "u@t.com")
        assert inc1.incident_id == "INC-0001"
        assert inc2.incident_id == "INC-0002"

    def test_initial_status_open(self, open_p1):
        assert open_p1.status == IncidentStatus.OPEN

    def test_audit_entry_on_open(self, open_p1):
        assert len(open_p1.audit) == 1
        assert open_p1.audit[0].action == "OPEN"

    def test_sla_target_minutes(self, open_p1):
        assert open_p1.sla_target_minutes() == 15

    def test_p3_sla_target(self, open_p3):
        assert open_p3.sla_target_minutes() == 240


class TestLifecycle:
    def test_assign(self, tracker, open_p1):
        tracker.assign(open_p1.incident_id, "Agent A")
        assert open_p1.status == IncidentStatus.IN_PROGRESS
        assert open_p1.assigned_to == "Agent A"

    def test_assign_wrong_status_raises(self, tracker, open_p1):
        tracker.assign(open_p1.incident_id, "Agent A")
        tracker.resolve(open_p1.incident_id, "Fixed")
        with pytest.raises(ValueError):
            tracker.assign(open_p1.incident_id, "Agent B")

    def test_escalate(self, tracker, open_p1):
        tracker.assign(open_p1.incident_id, "Agent A")
        tracker.escalate(open_p1.incident_id, "Needs vendor")
        assert open_p1.status == IncidentStatus.ESCALATED
        assert open_p1.was_escalated is True

    def test_escalate_from_open(self, tracker, open_p1):
        tracker.escalate(open_p1.incident_id, "Needs vendor")
        assert open_p1.status == IncidentStatus.ESCALATED

    def test_escalate_resolved_raises(self, tracker, open_p1):
        tracker.resolve(open_p1.incident_id, "Fixed")
        with pytest.raises(ValueError):
            tracker.escalate(open_p1.incident_id, "Too late")

    def test_resolve(self, tracker, open_p1):
        tracker.resolve(open_p1.incident_id, "Fixed it")
        assert open_p1.status == IncidentStatus.RESOLVED
        assert open_p1.resolved_at is not None

    def test_resolve_closed_raises(self, tracker, open_p1):
        tracker.resolve(open_p1.incident_id, "Fixed")
        tracker.close(open_p1.incident_id)
        with pytest.raises(ValueError):
            tracker.resolve(open_p1.incident_id, "Again")

    def test_close_requires_resolved(self, tracker, open_p1):
        with pytest.raises(ValueError):
            tracker.close(open_p1.incident_id)

    def test_close(self, tracker, open_p1):
        tracker.resolve(open_p1.incident_id, "Fixed")
        tracker.close(open_p1.incident_id)
        assert open_p1.status == IncidentStatus.CLOSED
        assert open_p1.closed_at is not None

    def test_full_lifecycle_audit_trail(self, tracker, open_p1):
        tracker.assign(open_p1.incident_id, "Agent A")
        tracker.resolve(open_p1.incident_id, "Fixed")
        tracker.close(open_p1.incident_id)
        actions = [e.action for e in open_p1.audit]
        assert actions == ["OPEN", "ASSIGN", "RESOLVE", "CLOSE"]


class TestSLACompliance:
    def test_not_breached_fresh_incident(self, open_p1):
        assert open_p1.is_sla_breached() is False

    def test_breached_when_past_deadline(self, tracker):
        inc = tracker.open_incident("Old", "Desc", Priority.P1, Category.SAAS, "u@t.com")
        past = datetime.utcnow() - timedelta(minutes=20)
        inc.opened_at = past
        assert inc.is_sla_breached() is True

    def test_sla_compliance_rate_all_compliant(self, tracker):
        inc = tracker.open_incident("Fast", "Desc", Priority.P3, Category.SOFTWARE, "u@t.com")
        tracker.resolve(inc.incident_id, "Fixed quickly")
        assert tracker.sla_compliance_rate() == 1.0

    def test_sla_compliance_rate_none_resolved(self, tracker, open_p1):
        assert tracker.sla_compliance_rate() == 1.0  # No resolved → perfect by default

    def test_open_sla_breaches(self, tracker):
        inc = tracker.open_incident("Stale", "Desc", Priority.P1, Category.NETWORK, "u@t.com")
        inc.opened_at = datetime.utcnow() - timedelta(minutes=30)
        breaches = tracker.open_sla_breaches()
        assert inc in breaches

    def test_no_sla_breach_for_resolved(self, tracker):
        inc = tracker.open_incident("Stale", "Desc", Priority.P1, Category.NETWORK, "u@t.com")
        inc.opened_at = datetime.utcnow() - timedelta(minutes=30)
        tracker.resolve(inc.incident_id, "Fixed")
        breaches = tracker.open_sla_breaches()
        assert inc not in breaches


class TestFCRRate:
    def test_fcr_100_no_escalation(self, tracker):
        inc = tracker.open_incident("Easy", "Desc", Priority.P3, Category.ACCESS, "u@t.com")
        tracker.resolve(inc.incident_id, "Fixed")
        assert tracker.first_call_resolution_rate() == 1.0

    def test_fcr_drops_with_escalation(self, tracker):
        inc1 = tracker.open_incident("A", "D", Priority.P2, Category.AV, "u@t.com")
        inc2 = tracker.open_incident("B", "D", Priority.P2, Category.AV, "u@t.com")
        tracker.escalate(inc1.incident_id, "Needs vendor")
        tracker.resolve(inc1.incident_id, "Resolved after escalation")
        tracker.resolve(inc2.incident_id, "First call resolved")
        assert tracker.first_call_resolution_rate() == 0.5

    def test_fcr_no_resolved_returns_1(self, tracker, open_p1):
        assert tracker.first_call_resolution_rate() == 1.0


class TestReporting:
    def test_incidents_by_category(self, tracker):
        tracker.open_incident("A", "D", Priority.P1, Category.SAAS, "u@t.com")
        tracker.open_incident("B", "D", Priority.P2, Category.SAAS, "u@t.com")
        tracker.open_incident("C", "D", Priority.P3, Category.HARDWARE, "u@t.com")
        counts = tracker.incidents_by_category()
        assert counts[Category.SAAS] == 2
        assert counts[Category.HARDWARE] == 1
        assert counts[Category.NETWORK] == 0

    def test_summary_contains_totals(self, tracker):
        tracker.open_incident("A", "D", Priority.P1, Category.SAAS, "u@t.com")
        summary = tracker.summary()
        assert "Total incidents" in summary
        assert "1" in summary

    def test_get_nonexistent_raises(self, tracker):
        with pytest.raises(KeyError):
            tracker._get("INC-9999")

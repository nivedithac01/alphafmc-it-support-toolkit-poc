"""
Halo-Style Incident Tracker with SLA Monitoring
Simulates P1-P4 incident lifecycle management with SLA breach detection and
first-call resolution (FCR) rate calculation — matching Alpha FMC BusOps workflows.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
from typing import Optional


class Priority(str, Enum):
    P1 = "P1"   # Critical — 15 min SLA
    P2 = "P2"   # High — 60 min SLA
    P3 = "P3"   # Medium — 4 hr SLA
    P4 = "P4"   # Low — 8 hr SLA


class IncidentStatus(str, Enum):
    OPEN = "Open"
    IN_PROGRESS = "In Progress"
    ESCALATED = "Escalated"
    RESOLVED = "Resolved"
    CLOSED = "Closed"


class Category(str, Enum):
    HARDWARE = "Hardware"
    SOFTWARE = "Software"
    NETWORK = "Network"
    SAAS = "SaaS / Cloud Tool"
    AV = "A/V & Conferencing"
    ACCESS = "Access & Permissions"
    OTHER = "Other"


# SLA response time targets in minutes
SLA_TARGETS: dict[Priority, int] = {
    Priority.P1: 15,
    Priority.P2: 60,
    Priority.P3: 240,
    Priority.P4: 480,
}


@dataclass
class AuditEntry:
    timestamp: datetime
    action: str
    agent: str
    note: str


@dataclass
class Incident:
    incident_id: str
    title: str
    description: str
    priority: Priority
    category: Category
    reporter_email: str
    assigned_to: Optional[str] = None
    status: IncidentStatus = IncidentStatus.OPEN
    opened_at: datetime = field(default_factory=datetime.utcnow)
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    was_escalated: bool = False
    audit: list[AuditEntry] = field(default_factory=list)

    def sla_target_minutes(self) -> int:
        return SLA_TARGETS[self.priority]

    def minutes_open(self, reference: datetime | None = None) -> float:
        end = reference or self.resolved_at or datetime.utcnow()
        return (end - self.opened_at).total_seconds() / 60

    def is_sla_breached(self, reference: datetime | None = None) -> bool:
        return self.minutes_open(reference) > self.sla_target_minutes()

    def resolution_minutes(self) -> Optional[float]:
        if self.resolved_at:
            return (self.resolved_at - self.opened_at).total_seconds() / 60
        return None


class IncidentTracker:
    """
    Halo-style incident tracker simulating BusOps IT support workflows
    at a management consulting firm. Tracks lifecycle, SLA compliance,
    and first-call resolution metrics.
    """

    def __init__(self, agent_name: str = "BusOps IT") -> None:
        self._incidents: dict[str, Incident] = {}
        self._counter: int = 0
        self.agent_name = agent_name

    def _next_id(self) -> str:
        self._counter += 1
        return f"INC-{self._counter:04d}"

    # ------------------------------------------------------------------ #
    # Lifecycle operations
    # ------------------------------------------------------------------ #

    def open_incident(self, title: str, description: str, priority: Priority,
                      category: Category, reporter_email: str) -> Incident:
        inc_id = self._next_id()
        now = datetime.utcnow()
        inc = Incident(
            incident_id=inc_id,
            title=title,
            description=description,
            priority=priority,
            category=category,
            reporter_email=reporter_email,
            opened_at=now,
        )
        inc.audit.append(AuditEntry(now, "OPEN", self.agent_name, f"Incident opened by {reporter_email}"))
        self._incidents[inc_id] = inc
        return inc

    def assign(self, incident_id: str, assignee: str) -> Incident:
        inc = self._get(incident_id)
        if inc.status not in (IncidentStatus.OPEN, IncidentStatus.ESCALATED):
            raise ValueError(f"Cannot assign incident in status {inc.status.value}")
        inc.assigned_to = assignee
        inc.status = IncidentStatus.IN_PROGRESS
        now = datetime.utcnow()
        inc.audit.append(AuditEntry(now, "ASSIGN", self.agent_name, f"Assigned to {assignee}"))
        return inc

    def escalate(self, incident_id: str, reason: str) -> Incident:
        inc = self._get(incident_id)
        if inc.status not in (IncidentStatus.OPEN, IncidentStatus.IN_PROGRESS):
            raise ValueError(f"Cannot escalate incident in status {inc.status.value}")
        inc.status = IncidentStatus.ESCALATED
        inc.was_escalated = True
        now = datetime.utcnow()
        inc.audit.append(AuditEntry(now, "ESCALATE", self.agent_name, reason))
        return inc

    def resolve(self, incident_id: str, resolution_note: str) -> Incident:
        inc = self._get(incident_id)
        if inc.status == IncidentStatus.CLOSED:
            raise ValueError("Cannot resolve a closed incident.")
        now = datetime.utcnow()
        inc.status = IncidentStatus.RESOLVED
        inc.resolved_at = now
        inc.audit.append(AuditEntry(now, "RESOLVE", self.agent_name, resolution_note))
        return inc

    def close(self, incident_id: str) -> Incident:
        inc = self._get(incident_id)
        if inc.status != IncidentStatus.RESOLVED:
            raise ValueError(f"Incident must be Resolved before closing (current: {inc.status.value})")
        now = datetime.utcnow()
        inc.status = IncidentStatus.CLOSED
        inc.closed_at = now
        inc.audit.append(AuditEntry(now, "CLOSE", self.agent_name, "Incident closed"))
        return inc

    # ------------------------------------------------------------------ #
    # Reporting
    # ------------------------------------------------------------------ #

    def sla_compliance_rate(self) -> float:
        """
        Returns the SLA compliance rate (0.0–1.0) for all resolved/closed incidents.
        An incident complies if it was resolved within its SLA target.
        """
        resolved = [i for i in self._incidents.values() if i.resolved_at]
        if not resolved:
            return 1.0
        compliant = sum(
            1 for i in resolved
            if i.minutes_open(i.resolved_at) <= i.sla_target_minutes()
        )
        return compliant / len(resolved)

    def first_call_resolution_rate(self) -> float:
        """
        Returns FCR rate: proportion of resolved incidents that were NOT escalated.
        """
        resolved = [i for i in self._incidents.values() if i.resolved_at]
        if not resolved:
            return 1.0
        fcr_count = sum(1 for i in resolved if not i.was_escalated)
        return fcr_count / len(resolved)

    def open_sla_breaches(self) -> list[Incident]:
        """Return all open/in-progress incidents that have breached their SLA."""
        return [
            i for i in self._incidents.values()
            if i.status in (IncidentStatus.OPEN, IncidentStatus.IN_PROGRESS, IncidentStatus.ESCALATED)
            and i.is_sla_breached()
        ]

    def incidents_by_category(self) -> dict[Category, int]:
        counts: dict[Category, int] = {c: 0 for c in Category}
        for inc in self._incidents.values():
            counts[inc.category] += 1
        return counts

    def summary(self) -> str:
        total = len(self._incidents)
        open_cnt = sum(1 for i in self._incidents.values() if i.status == IncidentStatus.OPEN)
        in_prog = sum(1 for i in self._incidents.values() if i.status == IncidentStatus.IN_PROGRESS)
        resolved = sum(1 for i in self._incidents.values() if i.status in (IncidentStatus.RESOLVED, IncidentStatus.CLOSED))
        breaches = len(self.open_sla_breaches())
        sla_rate = self.sla_compliance_rate()
        fcr_rate = self.first_call_resolution_rate()
        return (
            f"Incident Summary\n"
            f"  Total incidents:       {total}\n"
            f"  Open:                  {open_cnt}\n"
            f"  In Progress:           {in_prog}\n"
            f"  Resolved/Closed:       {resolved}\n"
            f"  Active SLA breaches:   {breaches}\n"
            f"  SLA compliance rate:   {sla_rate:.0%}\n"
            f"  First-call resolution: {fcr_rate:.0%}"
        )

    def _get(self, incident_id: str) -> Incident:
        if incident_id not in self._incidents:
            raise KeyError(f"Incident {incident_id} not found.")
        return self._incidents[incident_id]


# ------------------------------------------------------------------ #
# Sample usage
# ------------------------------------------------------------------ #

if __name__ == "__main__":
    tracker = IncidentTracker(agent_name="Niveditha C.")

    # Open incidents
    inc1 = tracker.open_incident(
        "Slack workspace unreachable — entire London office",
        "Users reporting Slack down since 09:15. Affects all staff on 4th floor.",
        Priority.P1, Category.SAAS, "office.manager@alphafmc.com"
    )
    inc2 = tracker.open_incident(
        "Zoom Rooms not connecting in Boardroom B",
        "Boardroom B Zoom Room fails to join calls. Client presentation at 11:00.",
        Priority.P2, Category.AV, "j.chen@alphafmc.com"
    )
    inc3 = tracker.open_incident(
        "Laptop not booting — Windows startup failure",
        "Analyst's laptop shows BSOD on startup. Recovery mode does not help.",
        Priority.P2, Category.HARDWARE, "m.patel@alphafmc.com"
    )
    inc4 = tracker.open_incident(
        "Box access denied for new starter",
        "New hire A002 cannot access Box shared drive after provisioning.",
        Priority.P3, Category.ACCESS, "a.okafor@alphafmc.com"
    )

    # Work through lifecycle
    tracker.assign(inc1.incident_id, "Niveditha C.")
    tracker.resolve(inc1.incident_id, "Slack service restored after DNS cache flush and workspace reconnect.")
    tracker.close(inc1.incident_id)

    tracker.assign(inc2.incident_id, "Niveditha C.")
    tracker.escalate(inc2.incident_id, "Zoom Room codec firmware update required — escalated to AV vendor.")
    tracker.resolve(inc2.incident_id, "Vendor pushed firmware update remotely. Room operational at 10:45.")
    tracker.close(inc2.incident_id)

    tracker.assign(inc3.incident_id, "Niveditha C.")
    tracker.resolve(inc3.incident_id, "Restored from WinRE. Corrupt driver update rolled back. Tested stable.")
    tracker.close(inc3.incident_id)

    tracker.assign(inc4.incident_id, "Niveditha C.")
    tracker.resolve(inc4.incident_id, "Box licence sync lag — manually triggered licence refresh. Access confirmed.")
    tracker.close(inc4.incident_id)

    print(tracker.summary())
    print(f"\nSLA compliance: {tracker.sla_compliance_rate():.0%}")
    print(f"First-call resolution: {tracker.first_call_resolution_rate():.0%}")

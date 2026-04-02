"""
SaaS Onboarding Automation
Simulates provisioning and deprovisioning workflows for Slack, Zoom, Box, and Jira
in a consulting-firm BusOps environment — built for the Junior IT Support Engineer
role at Alpha FMC.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
from typing import Optional


class Platform(str, Enum):
    SLACK = "Slack"
    ZOOM = "Zoom"
    BOX = "Box"
    JIRA = "Jira"
    ASANA = "Asana"
    TEAMS = "Microsoft Teams"


class AccessStatus(str, Enum):
    PROVISIONED = "Provisioned"
    DEPROVISIONED = "Deprovisioned"
    PENDING = "Pending"
    FAILED = "Failed"


@dataclass
class SaaSLicence:
    platform: Platform
    licence_type: str        # e.g. "Standard", "Pro", "Business+"
    status: AccessStatus = AccessStatus.PENDING
    provisioned_at: Optional[datetime] = None
    deprovisioned_at: Optional[datetime] = None
    account_id: Optional[str] = None
    error: Optional[str] = None


@dataclass
class Employee:
    emp_id: str
    full_name: str
    email: str
    department: str
    manager_email: str
    start_date: str
    licences: dict[Platform, SaaSLicence] = field(default_factory=dict)

    def display_name(self) -> str:
        parts = self.full_name.strip().split()
        return f"{parts[0][0]}.{parts[-1]}" if len(parts) >= 2 else self.full_name


class SaaSOnboardingManager:
    """
    Manages provisioning and deprovisioning of SaaS tool access for employees.
    Simulates the BusOps IT onboarding workflow at a management consulting firm.
    """

    # Standard licence tiers per platform
    DEFAULT_LICENCES = {
        Platform.SLACK: "Pro",
        Platform.ZOOM: "Licensed",
        Platform.BOX: "Business",
        Platform.JIRA: "Standard",
        Platform.ASANA: "Premium",
        Platform.TEAMS: "Microsoft 365 E3",
    }

    def __init__(self) -> None:
        self._employees: dict[str, Employee] = {}
        self._audit_log: list[dict] = []

    # ------------------------------------------------------------------ #
    # Employee registry
    # ------------------------------------------------------------------ #

    def register_employee(self, employee: Employee) -> None:
        """Register a new employee before provisioning."""
        if employee.emp_id in self._employees:
            raise ValueError(f"Employee {employee.emp_id} already registered.")
        self._employees[employee.emp_id] = employee
        self._log("REGISTER", employee.emp_id, "Employee registered")

    def get_employee(self, emp_id: str) -> Employee:
        if emp_id not in self._employees:
            raise KeyError(f"Employee {emp_id} not found.")
        return self._employees[emp_id]

    # ------------------------------------------------------------------ #
    # Provisioning
    # ------------------------------------------------------------------ #

    def provision(self, emp_id: str, platforms: list[Platform] | None = None) -> dict[Platform, AccessStatus]:
        """
        Provision SaaS access for an employee.
        If platforms is None, provision all default platforms.
        Returns a dict mapping platform → resulting status.
        """
        emp = self.get_employee(emp_id)
        targets = platforms or list(Platform)
        results: dict[Platform, AccessStatus] = {}

        for platform in targets:
            licence_type = self.DEFAULT_LICENCES.get(platform, "Standard")
            account_id = f"{emp.display_name().lower()}@alphafmc.{platform.value.lower().replace(' ', '')}"

            licence = SaaSLicence(
                platform=platform,
                licence_type=licence_type,
                status=AccessStatus.PROVISIONED,
                provisioned_at=datetime.utcnow(),
                account_id=account_id,
            )
            emp.licences[platform] = licence
            results[platform] = AccessStatus.PROVISIONED
            self._log("PROVISION", emp_id, f"{platform.value} — {licence_type} — {account_id}")

        return results

    def deprovision(self, emp_id: str, platforms: list[Platform] | None = None) -> dict[Platform, AccessStatus]:
        """
        Revoke SaaS access for an employee (offboarding).
        If platforms is None, deprovision all active licences.
        Returns a dict mapping platform → resulting status.
        """
        emp = self.get_employee(emp_id)
        targets = platforms or list(emp.licences.keys())
        results: dict[Platform, AccessStatus] = {}

        for platform in targets:
            if platform not in emp.licences:
                results[platform] = AccessStatus.FAILED
                self._log("DEPROVISION_SKIP", emp_id, f"{platform.value} — no active licence found")
                continue

            licence = emp.licences[platform]
            if licence.status != AccessStatus.PROVISIONED:
                results[platform] = licence.status
                continue

            licence.status = AccessStatus.DEPROVISIONED
            licence.deprovisioned_at = datetime.utcnow()
            results[platform] = AccessStatus.DEPROVISIONED
            self._log("DEPROVISION", emp_id, f"{platform.value} — licence revoked")

        return results

    # ------------------------------------------------------------------ #
    # Status reporting
    # ------------------------------------------------------------------ #

    def access_summary(self, emp_id: str) -> str:
        emp = self.get_employee(emp_id)
        lines = [f"Access Summary: {emp.full_name} ({emp.emp_id})"]
        if not emp.licences:
            lines.append("  No licences provisioned.")
        for platform, lic in emp.licences.items():
            ts = lic.provisioned_at.strftime("%Y-%m-%d %H:%M") if lic.provisioned_at else "—"
            lines.append(f"  {platform.value:20s} [{lic.status.value:15s}]  {lic.licence_type}  provisioned:{ts}")
        return "\n".join(lines)

    def active_licence_count(self) -> dict[Platform, int]:
        """Return number of active licences per platform across all employees."""
        counts: dict[Platform, int] = {p: 0 for p in Platform}
        for emp in self._employees.values():
            for platform, lic in emp.licences.items():
                if lic.status == AccessStatus.PROVISIONED:
                    counts[platform] += 1
        return counts

    # ------------------------------------------------------------------ #
    # Audit log
    # ------------------------------------------------------------------ #

    def _log(self, action: str, emp_id: str, detail: str) -> None:
        self._audit_log.append({
            "timestamp": datetime.utcnow().isoformat(),
            "action": action,
            "emp_id": emp_id,
            "detail": detail,
        })

    def audit_log(self, emp_id: str | None = None) -> list[dict]:
        if emp_id:
            return [e for e in self._audit_log if e["emp_id"] == emp_id]
        return list(self._audit_log)


# ------------------------------------------------------------------ #
# Sample usage
# ------------------------------------------------------------------ #

def make_sample_manager() -> SaaSOnboardingManager:
    mgr = SaaSOnboardingManager()

    mgr.register_employee(Employee(
        emp_id="A001",
        full_name="Sarah Chen",
        email="s.chen@alphafmc.com",
        department="Technology Consulting",
        manager_email="d.jones@alphafmc.com",
        start_date="2026-04-07",
    ))

    mgr.register_employee(Employee(
        emp_id="A002",
        full_name="James Okafor",
        email="j.okafor@alphafmc.com",
        department="Asset Management Advisory",
        manager_email="l.smith@alphafmc.com",
        start_date="2026-04-07",
    ))

    return mgr


if __name__ == "__main__":
    mgr = make_sample_manager()

    # Provision Sarah on all platforms
    mgr.provision("A001")
    print(mgr.access_summary("A001"))
    print()

    # Provision James on a subset
    mgr.provision("A002", [Platform.SLACK, Platform.ZOOM, Platform.JIRA])
    print(mgr.access_summary("A002"))
    print()

    # Deprovision Sarah (offboarding)
    mgr.deprovision("A001")
    print(mgr.access_summary("A001"))
    print()

    # Active licence counts
    counts = mgr.active_licence_count()
    print("Active licences by platform:")
    for platform, count in counts.items():
        print(f"  {platform.value}: {count}")

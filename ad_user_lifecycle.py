"""
Azure AD / Active Directory User Lifecycle Manager
Simulates user account provisioning, modification, and deprovisioning workflows
for a hybrid Azure AD + on-premises Active Directory environment — as used in
Alpha FMC's BusOps IT support function.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
from typing import Optional


class AccountStatus(str, Enum):
    ACTIVE = "Active"
    DISABLED = "Disabled"
    LOCKED = "Locked"
    DELETED = "Deleted"


class UserRole(str, Enum):
    EMPLOYEE = "Employee"
    CONTRACTOR = "Contractor"
    SERVICE_ACCOUNT = "Service Account"
    ADMIN = "IT Admin"


@dataclass
class ADAccount:
    username: str           # e.g. s.chen
    upn: str               # e.g. s.chen@alphafmc.com
    display_name: str
    department: str
    role: UserRole
    groups: list[str] = field(default_factory=list)
    status: AccountStatus = AccountStatus.ACTIVE
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_modified: datetime = field(default_factory=datetime.utcnow)
    last_login: Optional[datetime] = None
    password_last_set: datetime = field(default_factory=datetime.utcnow)
    failed_login_attempts: int = 0
    disabled_reason: Optional[str] = None

    def is_active(self) -> bool:
        return self.status == AccountStatus.ACTIVE


class ADUserLifecycleManager:
    """
    Simulates IT admin tasks for Active Directory / Azure AD user lifecycle management:
    - Create accounts with appropriate group memberships
    - Modify department and role assignments
    - Handle password resets and account unlocks
    - Disable accounts on offboarding
    - Generate audit-ready account activity reports
    """

    # Default groups per department
    DEPT_GROUPS: dict[str, list[str]] = {
        "Technology Consulting": ["Tech-All", "VPN-Users", "O365-E3", "Slack-Pro", "Jira-Users"],
        "Asset Management Advisory": ["AM-All", "VPN-Users", "O365-E3", "Slack-Pro", "Bloomberg-Access"],
        "Finance": ["Finance-All", "VPN-Users", "O365-E3", "Slack-Pro"],
        "HR": ["HR-All", "VPN-Users", "O365-E3", "Slack-Pro", "HRIS-Access"],
        "IT": ["IT-Admin", "VPN-Admins", "O365-E5", "Slack-Pro", "AD-Admins"],
    }

    def __init__(self) -> None:
        self._accounts: dict[str, ADAccount] = {}  # keyed by UPN
        self._audit_log: list[dict] = []

    # ------------------------------------------------------------------ #
    # Account creation
    # ------------------------------------------------------------------ #

    def create_account(self, first_name: str, last_name: str, department: str,
                       role: UserRole = UserRole.EMPLOYEE,
                       domain: str = "alphafmc.com") -> ADAccount:
        """
        Create a new AD/Azure AD account with standard group memberships.
        Follows Alpha FMC naming convention: firstname.lastname@domain
        """
        username = f"{first_name[0].lower()}.{last_name.lower()}"
        upn = f"{username}@{domain}"

        if upn in self._accounts:
            raise ValueError(f"Account {upn} already exists.")

        groups = list(self.DEPT_GROUPS.get(department, ["VPN-Users", "O365-E3"]))

        account = ADAccount(
            username=username,
            upn=upn,
            display_name=f"{first_name} {last_name}",
            department=department,
            role=role,
            groups=groups,
        )
        self._accounts[upn] = account
        self._log("CREATE", upn, f"Account created for {department} — groups: {groups}")
        return account

    # ------------------------------------------------------------------ #
    # Day-to-day operations
    # ------------------------------------------------------------------ #

    def reset_password(self, upn: str, force_change_at_login: bool = True) -> str:
        account = self._get(upn)
        if account.status == AccountStatus.DELETED:
            raise ValueError(f"Cannot reset password for deleted account: {upn}")
        account.password_last_set = datetime.utcnow()
        account.failed_login_attempts = 0
        if account.status == AccountStatus.LOCKED:
            account.status = AccountStatus.ACTIVE
        self._log("PASSWORD_RESET", upn, f"Password reset; force_change_at_login={force_change_at_login}")
        temp_password = f"AlphaFMC-{upn.split('.')[0].capitalize()}#2026"
        return temp_password

    def unlock_account(self, upn: str) -> ADAccount:
        account = self._get(upn)
        if account.status != AccountStatus.LOCKED:
            raise ValueError(f"Account {upn} is not locked (status: {account.status.value})")
        account.status = AccountStatus.ACTIVE
        account.failed_login_attempts = 0
        account.last_modified = datetime.utcnow()
        self._log("UNLOCK", upn, "Account unlocked after lockout")
        return account

    def record_failed_login(self, upn: str, lockout_threshold: int = 5) -> ADAccount:
        account = self._get(upn)
        if not account.is_active():
            return account
        account.failed_login_attempts += 1
        if account.failed_login_attempts >= lockout_threshold:
            account.status = AccountStatus.LOCKED
            self._log("LOCKOUT", upn, f"Account locked after {account.failed_login_attempts} failed attempts")
        return account

    def add_to_group(self, upn: str, group: str) -> None:
        account = self._get(upn)
        if group not in account.groups:
            account.groups.append(group)
            account.last_modified = datetime.utcnow()
            self._log("GROUP_ADD", upn, f"Added to group: {group}")

    def remove_from_group(self, upn: str, group: str) -> None:
        account = self._get(upn)
        if group in account.groups:
            account.groups.remove(group)
            account.last_modified = datetime.utcnow()
            self._log("GROUP_REMOVE", upn, f"Removed from group: {group}")

    def change_department(self, upn: str, new_department: str) -> ADAccount:
        account = self._get(upn)
        old_dept = account.department

        # Remove old department groups
        old_groups = self.DEPT_GROUPS.get(old_dept, [])
        new_groups = self.DEPT_GROUPS.get(new_department, ["VPN-Users", "O365-E3"])

        for g in old_groups:
            if g not in new_groups and g in account.groups:
                account.groups.remove(g)
        for g in new_groups:
            if g not in account.groups:
                account.groups.append(g)

        account.department = new_department
        account.last_modified = datetime.utcnow()
        self._log("DEPT_CHANGE", upn, f"Department changed: {old_dept} → {new_department}")
        return account

    # ------------------------------------------------------------------ #
    # Offboarding
    # ------------------------------------------------------------------ #

    def disable_account(self, upn: str, reason: str) -> ADAccount:
        """Disable an account on offboarding — remove all groups, revoke VPN."""
        account = self._get(upn)
        if account.status == AccountStatus.DELETED:
            raise ValueError(f"Account {upn} is already deleted.")
        account.status = AccountStatus.DISABLED
        account.groups.clear()
        account.disabled_reason = reason
        account.last_modified = datetime.utcnow()
        self._log("DISABLE", upn, f"Account disabled: {reason}")
        return account

    # ------------------------------------------------------------------ #
    # Reporting
    # ------------------------------------------------------------------ #

    def stale_account_report(self, days_inactive: int = 90) -> list[ADAccount]:
        """Return active accounts with no login recorded or login older than threshold."""
        threshold = datetime.utcnow().timestamp() - days_inactive * 86400
        stale = []
        for account in self._accounts.values():
            if account.status != AccountStatus.ACTIVE:
                continue
            if account.last_login is None:
                stale.append(account)
            elif account.last_login.timestamp() < threshold:
                stale.append(account)
        return stale

    def locked_accounts(self) -> list[ADAccount]:
        return [a for a in self._accounts.values() if a.status == AccountStatus.LOCKED]

    def account_summary(self, upn: str) -> str:
        a = self._get(upn)
        return (
            f"Account: {a.display_name} ({a.upn})\n"
            f"  Status:    {a.status.value}\n"
            f"  Dept:      {a.department}\n"
            f"  Role:      {a.role.value}\n"
            f"  Groups:    {', '.join(a.groups) if a.groups else 'None'}\n"
            f"  Created:   {a.created_at.strftime('%Y-%m-%d')}\n"
            f"  Last mod:  {a.last_modified.strftime('%Y-%m-%d')}\n"
            f"  Pwd set:   {a.password_last_set.strftime('%Y-%m-%d')}"
        )

    def _get(self, upn: str) -> ADAccount:
        if upn not in self._accounts:
            raise KeyError(f"Account {upn} not found.")
        return self._accounts[upn]

    def _log(self, action: str, upn: str, detail: str) -> None:
        self._audit_log.append({
            "timestamp": datetime.utcnow().isoformat(),
            "action": action,
            "upn": upn,
            "detail": detail,
        })

    def audit_log(self, upn: str | None = None) -> list[dict]:
        if upn:
            return [e for e in self._audit_log if e["upn"] == upn]
        return list(self._audit_log)


if __name__ == "__main__":
    mgr = ADUserLifecycleManager()

    # New starter
    acc = mgr.create_account("Sarah", "Chen", "Technology Consulting")
    print(mgr.account_summary(acc.upn))
    print()

    # Simulate failed logins → lockout
    for _ in range(5):
        mgr.record_failed_login(acc.upn)
    print(f"Status after 5 failed logins: {acc.status.value}")
    print(f"Locked accounts: {[a.upn for a in mgr.locked_accounts()]}")

    # Unlock and reset password
    mgr.unlock_account(acc.upn)
    temp_pw = mgr.reset_password(acc.upn)
    print(f"Temporary password: {temp_pw}")
    print()

    # Department transfer
    mgr.change_department(acc.upn, "Asset Management Advisory")
    print(mgr.account_summary(acc.upn))
    print()

    # Offboarding
    mgr.disable_account(acc.upn, "Employee left organisation 2026-04-07")
    print(f"Status after offboarding: {acc.status.value}")
    print(f"Groups after offboarding: {acc.groups}")

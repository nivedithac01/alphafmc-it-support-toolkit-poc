# Alpha FMC IT Support Toolkit — POC

A proof-of-concept toolkit demonstrating core IT support workflows for a hybrid
Azure AD + SaaS environment — as operated by a BusOps IT Support Engineer at a
management consulting firm.

## Modules

### `saas_onboarding.py` — SaaS Provisioning & Deprovisioning
Automates provisioning and offboarding of SaaS tool access across:
- **Slack** (Pro), **Zoom** (Licensed), **Box** (Business)
- **Jira** (Standard), **Asana** (Premium), **Microsoft Teams** (E3)

Key class: `SaaSOnboardingManager` — supports per-employee provisioning, selective
platform targeting, deprovision on offboarding, and audit logging.

### `incident_tracker.py` — Halo-Style Incident Tracker with SLA Monitoring
Simulates P1–P4 incident lifecycle management with:
- **SLA targets**: P1 = 15 min, P2 = 60 min, P3 = 4 hr, P4 = 8 hr
- **SLA compliance rate** and **First-Call Resolution (FCR) rate** calculations
- Full audit trail per incident (OPEN → ASSIGN → ESCALATE → RESOLVE → CLOSE)

### `ad_user_lifecycle.py` — Azure AD / Active Directory User Lifecycle
Covers the full onboarding-to-offboarding lifecycle:
- **Account creation** with department-based group auto-assignment
- **Password reset**, account **unlock**, failed-login **lockout** detection
- **Department transfers** (removes old groups, adds new)
- **Offboarding** (disable, clear all groups)
- **Stale account report** (90-day inactive threshold)

### `av_health_checker.py` — A/V & Conference Room Health Checker
Proactive health monitoring for Zoom Rooms, Microsoft Teams Rooms, and
standalone A/V equipment:
- Component-level status (`OK` / `DEGRADED` / `OFFLINE`)
- Room status derived from component states
- **Daily Readiness Report** with error codes and descriptions

## Running Tests

```bash
pip install -r requirements.txt
pytest
```

## Architecture

```
alphafmc-it-support-toolkit-poc/
├── saas_onboarding.py       # SaaS access provisioning/deprovisioning
├── incident_tracker.py      # P1-P4 incident lifecycle + SLA monitoring
├── ad_user_lifecycle.py     # AD user create/modify/disable/audit
├── av_health_checker.py     # A/V room health + daily readiness report
├── tests/
│   ├── test_saas_onboarding.py
│   ├── test_incident_tracker.py
│   ├── test_ad_user_lifecycle.py
│   └── test_av_health_checker.py
├── requirements.txt
└── pytest.ini
```

## Tech Stack

- Python 3.10+ (dataclasses, enums, type hints)
- pytest 8.x (unit tests)
- No external dependencies beyond the standard library and pytest

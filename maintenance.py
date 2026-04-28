"""
maintenance.py
--------------
Tracks engine running hours, scheduled maintenance intervals, spare parts
needs, and MLC 2006 crew watch-hour fatigue compliance.

Usage:
    from maintenance import MaintenanceTracker, CrewMember, WatchSystem

    tracker = MaintenanceTracker()
    tracker.log_running_hours(8.5)
    alerts = tracker.get_due_alerts()

    crew = [CrewMember("Capt. Singh", "Master"), ...]
    fatigue = tracker.check_fatigue_compliance(crew)
"""

import json
import os
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple


# ---------------------------------------------------------------------------
# Maintenance intervals (hours) per component — industry standard
# ---------------------------------------------------------------------------
MAINTENANCE_INTERVALS: Dict[str, Dict] = {
    "Main Engine": {
        "service_hours": 1000,
        "major_overhaul_hours": 8000,
        "description": "Cylinder head inspection, fuel injector service",
    },
    "Auxiliary Engine": {
        "service_hours": 500,
        "major_overhaul_hours": 4000,
        "description": "Oil change, filter replacement, injector check",
    },
    "Fuel Separator": {
        "service_hours": 500,
        "major_overhaul_hours": 2000,
        "description": "Bowl cleaning, disk stack inspection",
    },
    "Lube Oil System": {
        "service_hours": 750,
        "major_overhaul_hours": 3000,
        "description": "Oil analysis, filter change, cooler inspection",
    },
    "Steering Gear": {
        "service_hours": 2000,
        "major_overhaul_hours": 8000,
        "description": "Hydraulic fluid check, ram seals inspection",
    },
    "Bilge Pump": {
        "service_hours": 500,
        "major_overhaul_hours": 2000,
        "description": "Seal and impeller inspection",
    },
    "Fire Pump": {
        "service_hours": 250,
        "major_overhaul_hours": 1000,
        "description": "Test run, seal inspection, valve check",
    },
    "Lifeboat Engine": {
        "service_hours": 250,
        "major_overhaul_hours": 1000,
        "description": "Monthly test run, annual service",
    },
}

# MLC 2006 — Maritime Labour Convention watch hour limits
MLC_MAX_HOURS_PER_DAY   = 14    # Maximum hours of work in any 24-hour period
MLC_MIN_REST_PER_DAY    = 10    # Minimum hours of rest in any 24-hour period
MLC_MIN_REST_PER_7_DAYS = 77    # Minimum rest hours in any 7-day period
MLC_MAX_WORK_PER_7_DAYS = 91    # Maximum hours of work in any 7-day period


@dataclass
class MaintenanceItem:
    component: str
    hours_since_last_service: float = 0.0
    hours_since_major_overhaul: float = 0.0
    last_service_date: Optional[str] = None
    last_overhaul_date: Optional[str] = None
    notes: str = ""


@dataclass
class MaintenanceAlert:
    component:   str
    alert_type:  str    # 'service_due', 'overhaul_due', 'overdue'
    hours_over:  float  # hours past the interval (0 = exactly due)
    message:     str
    severity:    str    # 'info', 'warning', 'critical'


@dataclass
class WatchEntry:
    """A single on-watch or off-watch period for a crew member."""
    start_time: str     # ISO datetime
    end_time:   str     # ISO datetime
    is_on_watch: bool   # True = working, False = resting


@dataclass
class CrewMember:
    name:         str
    rank:         str
    watch_log:    List[WatchEntry] = field(default_factory=list)
    total_hours_on_watch_7d:  float = 0.0
    total_hours_rest_7d:      float = 0.0


@dataclass
class FatigueReport:
    crew_member:      str
    rank:             str
    hours_on_watch_7d: float
    hours_rest_7d:    float
    max_consecutive_on_watch_h: float
    compliant:        bool
    violations:       List[str]


class WatchSystem(str):
    """Common maritime watch systems."""
    THREE_WATCH  = "3-watch (4-on/8-off)"
    TWO_WATCH    = "2-watch (6-on/6-off)"
    FOUR_WATCH   = "4-watch (6-on/18-off)"


WATCH_HOURS = {
    WatchSystem.THREE_WATCH: (4.0, 8.0),
    WatchSystem.TWO_WATCH:   (6.0, 6.0),
    WatchSystem.FOUR_WATCH:  (6.0, 18.0),
}


class MaintenanceTracker:
    """
    Tracks engine running hours and maintenance due dates,
    and checks MLC 2006 crew fatigue compliance.
    """

    def __init__(self):
        self.total_running_hours: float = 0.0
        self.items: Dict[str, MaintenanceItem] = {
            name: MaintenanceItem(component=name)
            for name in MAINTENANCE_INTERVALS
        }

    def log_running_hours(self, hours: float) -> None:
        """
        Accumulate engine running hours across all tracked components.

        Args:
            hours: Hours to add (e.g. from a simulation time step).
        """
        if hours < 0:
            raise ValueError("Hours cannot be negative.")
        self.total_running_hours += hours
        for item in self.items.values():
            item.hours_since_last_service  += hours
            item.hours_since_major_overhaul += hours

    def record_service(self, component: str, service_type: str = "service") -> None:
        """
        Record that a component has been serviced, resetting its counter.

        Args:
            component:    Name of the component (must match MAINTENANCE_INTERVALS).
            service_type: 'service' or 'overhaul'.
        """
        if component not in self.items:
            raise ValueError(f"Unknown component: {component}. "
                             f"Valid options: {list(self.items.keys())}")
        now = datetime.utcnow().isoformat()
        if service_type == "overhaul":
            self.items[component].hours_since_major_overhaul = 0.0
            self.items[component].last_overhaul_date = now
        else:
            self.items[component].hours_since_last_service = 0.0
            self.items[component].last_service_date = now

    def get_due_alerts(self, warn_within_hours: float = 100.0) -> List[MaintenanceAlert]:
        """
        Return alerts for components approaching or past their service intervals.

        Args:
            warn_within_hours: Generate a warning if service is due within
                               this many hours (default 100).

        Returns:
            List of MaintenanceAlert sorted by severity (critical first).
        """
        alerts: List[MaintenanceAlert] = []

        for name, item in self.items.items():
            interval = MAINTENANCE_INTERVALS[name]
            svc_interval = interval["service_hours"]
            ovh_interval = interval["major_overhaul_hours"]

            # --- Regular service check ---
            hours_to_svc = svc_interval - item.hours_since_last_service
            if hours_to_svc <= 0:
                alerts.append(MaintenanceAlert(
                    component  = name,
                    alert_type = "overdue",
                    hours_over = abs(hours_to_svc),
                    message    = f"{name} service overdue by {abs(hours_to_svc):.0f} h — {interval['description']}",
                    severity   = "critical",
                ))
            elif hours_to_svc <= warn_within_hours:
                alerts.append(MaintenanceAlert(
                    component  = name,
                    alert_type = "service_due",
                    hours_over = 0.0,
                    message    = f"{name} service due in {hours_to_svc:.0f} h — {interval['description']}",
                    severity   = "warning",
                ))

            # --- Major overhaul check ---
            hours_to_ovh = ovh_interval - item.hours_since_major_overhaul
            if hours_to_ovh <= 0:
                alerts.append(MaintenanceAlert(
                    component  = name,
                    alert_type = "overhaul_due",
                    hours_over = abs(hours_to_ovh),
                    message    = f"{name} MAJOR OVERHAUL overdue by {abs(hours_to_ovh):.0f} h",
                    severity   = "critical",
                ))
            elif hours_to_ovh <= warn_within_hours * 5:
                alerts.append(MaintenanceAlert(
                    component  = name,
                    alert_type = "overhaul_due",
                    hours_over = 0.0,
                    message    = f"{name} major overhaul due in {hours_to_ovh:.0f} h",
                    severity   = "info",
                ))

        # Sort: critical first, then warning, then info
        severity_order = {"critical": 0, "warning": 1, "info": 2}
        alerts.sort(key=lambda a: severity_order.get(a.severity, 3))
        return alerts

    def get_status_table(self) -> List[Dict]:
        """
        Return a list of dicts suitable for a Streamlit st.dataframe() display.
        Each row = one tracked component with hours and % until next service.
        """
        rows = []
        for name, item in self.items.items():
            interval = MAINTENANCE_INTERVALS[name]
            svc_int  = interval["service_hours"]
            ovh_int  = interval["major_overhaul_hours"]
            svc_pct  = min(100, (item.hours_since_last_service / svc_int) * 100)
            ovh_pct  = min(100, (item.hours_since_major_overhaul / ovh_int) * 100)

            rows.append({
                "Component":          name,
                "Hours since service": round(item.hours_since_last_service, 1),
                "Service interval":   svc_int,
                "Service %":          round(svc_pct, 1),
                "Overhaul %":         round(ovh_pct, 1),
                "Status":             "OVERDUE" if svc_pct >= 100 else (
                                      "Due soon" if svc_pct >= 90 else "OK"),
            })
        return rows

    # ------------------------------------------------------------------
    # MLC 2006 Crew Fatigue Compliance
    # ------------------------------------------------------------------

    def generate_watch_schedule(
        self,
        crew_members: List[CrewMember],
        voyage_start: datetime,
        voyage_hours: float,
        watch_system: str = WatchSystem.THREE_WATCH,
    ) -> List[CrewMember]:
        """
        Assign a watch schedule to crew members for a voyage.

        Args:
            crew_members:   List of CrewMember objects.
            voyage_start:   Start of voyage (UTC datetime).
            voyage_hours:   Total voyage duration in hours.
            watch_system:   Watch rotation system string.

        Returns:
            Updated crew_members list with watch_log populated.
        """
        on_h, off_h = WATCH_HOURS.get(watch_system, (4.0, 8.0))
        cycle = on_h + off_h

        for i, member in enumerate(crew_members):
            # Stagger watch starts so not everyone is on at the same time
            offset_hours = (i % 3) * (cycle / 3)
            member.watch_log = []
            current = voyage_start + timedelta(hours=offset_hours)
            elapsed = 0.0

            while elapsed < voyage_hours:
                # On-watch period
                on_end = current + timedelta(hours=on_h)
                member.watch_log.append(WatchEntry(
                    start_time  = current.isoformat(),
                    end_time    = on_end.isoformat(),
                    is_on_watch = True,
                ))
                current  = on_end
                elapsed += on_h

                # Off-watch (rest) period
                off_end = current + timedelta(hours=off_h)
                member.watch_log.append(WatchEntry(
                    start_time  = current.isoformat(),
                    end_time    = off_end.isoformat(),
                    is_on_watch = False,
                ))
                current  = off_end
                elapsed += off_h

            # Tally 7-day totals
            week_entries = member.watch_log[:int(168 / (on_h + off_h)) * 2]
            member.total_hours_on_watch_7d = sum(
                on_h for e in week_entries if e.is_on_watch
            )
            member.total_hours_rest_7d = sum(
                off_h for e in week_entries if not e.is_on_watch
            )

        return crew_members

    def check_fatigue_compliance(
        self,
        crew_members: List[CrewMember],
        watch_system: str = WatchSystem.THREE_WATCH,
    ) -> List[FatigueReport]:
        """
        Check each crew member against MLC 2006 limits.

        Returns:
            List of FatigueReport objects, one per crew member.
        """
        on_h, off_h = WATCH_HOURS.get(watch_system, (4.0, 8.0))
        reports: List[FatigueReport] = []

        for member in crew_members:
            violations: List[str] = []

            # Check 7-day work limit
            if member.total_hours_on_watch_7d > MLC_MAX_WORK_PER_7_DAYS:
                violations.append(
                    f"Exceeds max {MLC_MAX_WORK_PER_7_DAYS}h work/week "
                    f"({member.total_hours_on_watch_7d:.1f}h actual)"
                )

            # Check 7-day rest minimum
            if member.total_hours_rest_7d < MLC_MIN_REST_PER_7_DAYS:
                violations.append(
                    f"Below minimum {MLC_MIN_REST_PER_7_DAYS}h rest/week "
                    f"({member.total_hours_rest_7d:.1f}h actual)"
                )

            # Check max consecutive on-watch hours
            if on_h > MLC_MAX_HOURS_PER_DAY:
                violations.append(
                    f"Single watch period {on_h}h exceeds {MLC_MAX_HOURS_PER_DAY}h daily limit"
                )

            reports.append(FatigueReport(
                crew_member             = member.name,
                rank                    = member.rank,
                hours_on_watch_7d       = round(member.total_hours_on_watch_7d, 1),
                hours_rest_7d           = round(member.total_hours_rest_7d, 1),
                max_consecutive_on_watch_h = on_h,
                compliant               = len(violations) == 0,
                violations              = violations,
            ))

        return reports

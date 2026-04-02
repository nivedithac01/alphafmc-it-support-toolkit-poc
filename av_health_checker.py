"""
A/V & Conference Room Health Checker
Simulates proactive audio/video conferencing equipment health monitoring
for office meeting rooms — as used by Alpha FMC BusOps IT support.
Covers Zoom Rooms, Microsoft Teams Rooms, and standalone A/V equipment.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
from typing import Optional


class RoomStatus(str, Enum):
    HEALTHY = "Healthy"
    DEGRADED = "Degraded"
    OFFLINE = "Offline"
    MAINTENANCE = "Maintenance"


class ComponentStatus(str, Enum):
    OK = "OK"
    DEGRADED = "Degraded"
    OFFLINE = "Offline"
    UNKNOWN = "Unknown"


class RoomPlatform(str, Enum):
    ZOOM_ROOMS = "Zoom Rooms"
    TEAMS_ROOMS = "Microsoft Teams Rooms"
    STANDALONE_AV = "Standalone A/V"


@dataclass
class AVComponent:
    name: str                         # e.g. "Polycom Camera", "Jabra Speakerphone"
    component_type: str               # "camera", "microphone", "display", "codec", "controller"
    status: ComponentStatus = ComponentStatus.OK
    firmware_version: Optional[str] = None
    last_checked: datetime = field(default_factory=datetime.utcnow)
    error_code: Optional[str] = None
    error_description: Optional[str] = None


@dataclass
class MeetingRoom:
    room_id: str
    room_name: str
    floor: str
    capacity: int
    platform: RoomPlatform
    components: list[AVComponent] = field(default_factory=list)
    status: RoomStatus = RoomStatus.HEALTHY
    last_full_check: datetime = field(default_factory=datetime.utcnow)
    next_meeting: Optional[str] = None

    def add_component(self, component: AVComponent) -> None:
        self.components.append(component)

    def compute_status(self) -> RoomStatus:
        """
        Derive room health from component statuses:
        - Any OFFLINE component → OFFLINE
        - Any DEGRADED component → DEGRADED
        - All OK → HEALTHY
        """
        statuses = [c.status for c in self.components]
        if ComponentStatus.OFFLINE in statuses:
            self.status = RoomStatus.OFFLINE
        elif ComponentStatus.DEGRADED in statuses:
            self.status = RoomStatus.DEGRADED
        else:
            self.status = RoomStatus.HEALTHY
        return self.status

    def degraded_components(self) -> list[AVComponent]:
        return [c for c in self.components
                if c.status in (ComponentStatus.DEGRADED, ComponentStatus.OFFLINE)]


class AVHealthChecker:
    """
    Manages health checks for all meeting rooms and A/V equipment.
    Generates daily readiness reports to prevent zero-downtime disruptions.
    """

    def __init__(self) -> None:
        self._rooms: dict[str, MeetingRoom] = {}
        self._check_log: list[dict] = []

    def register_room(self, room: MeetingRoom) -> None:
        self._rooms[room.room_id] = room

    def run_health_check(self, room_id: str) -> MeetingRoom:
        """Run a full component health check for a room and update its status."""
        room = self._get_room(room_id)
        room.last_full_check = datetime.utcnow()
        status = room.compute_status()
        self._check_log.append({
            "timestamp": datetime.utcnow().isoformat(),
            "room_id": room_id,
            "room_name": room.room_name,
            "status": status.value,
            "degraded_components": [c.name for c in room.degraded_components()],
        })
        return room

    def run_all_checks(self) -> dict[str, RoomStatus]:
        """Run health checks across all registered rooms. Returns room_id → status."""
        results = {}
        for room_id in self._rooms:
            room = self.run_health_check(room_id)
            results[room_id] = room.status
        return results

    def rooms_requiring_attention(self) -> list[MeetingRoom]:
        """Return all rooms that are DEGRADED or OFFLINE."""
        return [
            r for r in self._rooms.values()
            if r.status in (RoomStatus.DEGRADED, RoomStatus.OFFLINE)
        ]

    def daily_readiness_report(self) -> str:
        total = len(self._rooms)
        healthy = sum(1 for r in self._rooms.values() if r.status == RoomStatus.HEALTHY)
        degraded = sum(1 for r in self._rooms.values() if r.status == RoomStatus.DEGRADED)
        offline = sum(1 for r in self._rooms.values() if r.status == RoomStatus.OFFLINE)

        lines = [
            f"A/V Daily Readiness Report — {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC",
            f"{'='*55}",
            f"  Total rooms:    {total}",
            f"  Healthy:        {healthy}",
            f"  Degraded:       {degraded}",
            f"  Offline:        {offline}",
            "",
        ]

        for room in self._rooms.values():
            icon = {"Healthy": "✓", "Degraded": "⚠", "Offline": "✗", "Maintenance": "⚙"}.get(room.status.value, "?")
            lines.append(f"  {icon} {room.room_name} ({room.platform.value}) — {room.status.value}")
            if room.degraded_components():
                for comp in room.degraded_components():
                    err = f" [{comp.error_code}: {comp.error_description}]" if comp.error_code else ""
                    lines.append(f"      → {comp.name} ({comp.component_type}): {comp.status.value}{err}")

        return "\n".join(lines)

    def _get_room(self, room_id: str) -> MeetingRoom:
        if room_id not in self._rooms:
            raise KeyError(f"Room {room_id} not registered.")
        return self._rooms[room_id]


def make_sample_office() -> AVHealthChecker:
    checker = AVHealthChecker()

    # Boardroom A — fully healthy Zoom Room
    board_a = MeetingRoom("BR-A", "Boardroom A", "4th Floor", 12, RoomPlatform.ZOOM_ROOMS,
                          next_meeting="10:00 Client Strategy Review")
    board_a.add_component(AVComponent("Polycom Studio X70", "codec", ComponentStatus.OK, "3.15.1"))
    board_a.add_component(AVComponent("4K PTZ Camera", "camera", ComponentStatus.OK, "2.8.0"))
    board_a.add_component(AVComponent("Jabra Speak2 75", "microphone", ComponentStatus.OK))
    board_a.add_component(AVComponent("85\" Samsung Display", "display", ComponentStatus.OK))
    board_a.add_component(AVComponent("Zoom Rooms Controller", "controller", ComponentStatus.OK, "6.2.0"))

    # Boardroom B — degraded (codec firmware needs update)
    board_b = MeetingRoom("BR-B", "Boardroom B", "4th Floor", 8, RoomPlatform.ZOOM_ROOMS,
                          next_meeting="11:00 Client Presentation")
    board_b.add_component(AVComponent("Polycom Studio X50", "codec",
                                       ComponentStatus.DEGRADED, "3.10.2",
                                       error_code="FW-OUTDATED",
                                       error_description="Firmware 3.10.2 < required 3.14.x"))
    board_b.add_component(AVComponent("Logitech Rally Camera", "camera", ComponentStatus.OK))
    board_b.add_component(AVComponent("Jabra Speak2 75", "microphone", ComponentStatus.OK))
    board_b.add_component(AVComponent("75\" LG Display", "display", ComponentStatus.OK))

    # Meeting Room 1 — Teams Room, offline display
    mr1 = MeetingRoom("MR-01", "Meeting Room 1", "3rd Floor", 6, RoomPlatform.TEAMS_ROOMS)
    mr1.add_component(AVComponent("Lenovo ThinkSmart Hub", "codec", ComponentStatus.OK, "1.1.5"))
    mr1.add_component(AVComponent("Logitech Brio", "camera", ComponentStatus.OK))
    mr1.add_component(AVComponent("55\" Samsung Display", "display",
                                   ComponentStatus.OFFLINE,
                                   error_code="HDMI-NO-SIGNAL",
                                   error_description="HDMI cable disconnected or display powered off"))

    # Huddle Room 1 — standalone A/V, healthy
    hr1 = MeetingRoom("HR-01", "Huddle Room 1", "2nd Floor", 4, RoomPlatform.STANDALONE_AV)
    hr1.add_component(AVComponent("Jabra PanaCast 20", "camera", ComponentStatus.OK))
    hr1.add_component(AVComponent("Jabra Speak 510", "microphone", ComponentStatus.OK))
    hr1.add_component(AVComponent("Dell 27\" Monitor", "display", ComponentStatus.OK))

    checker.register_room(board_a)
    checker.register_room(board_b)
    checker.register_room(mr1)
    checker.register_room(hr1)
    return checker


if __name__ == "__main__":
    checker = make_sample_office()
    checker.run_all_checks()
    print(checker.daily_readiness_report())

    print("\nRooms requiring attention:")
    for room in checker.rooms_requiring_attention():
        print(f"  → {room.room_name}: {[c.name for c in room.degraded_components()]}")

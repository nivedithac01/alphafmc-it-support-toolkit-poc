"""Tests for A/V & Conference Room Health Checker."""
import pytest
from av_health_checker import (
    AVHealthChecker, MeetingRoom, AVComponent,
    RoomStatus, ComponentStatus, RoomPlatform, make_sample_office
)


@pytest.fixture
def checker():
    return AVHealthChecker()


@pytest.fixture
def healthy_room():
    room = MeetingRoom("R-001", "Test Room", "1st Floor", 8, RoomPlatform.ZOOM_ROOMS)
    room.add_component(AVComponent("Camera", "camera", ComponentStatus.OK))
    room.add_component(AVComponent("Microphone", "microphone", ComponentStatus.OK))
    room.add_component(AVComponent("Display", "display", ComponentStatus.OK))
    return room


@pytest.fixture
def degraded_room():
    room = MeetingRoom("R-002", "Degraded Room", "2nd Floor", 4, RoomPlatform.TEAMS_ROOMS)
    room.add_component(AVComponent("Camera", "camera", ComponentStatus.OK))
    room.add_component(AVComponent("Codec", "codec", ComponentStatus.DEGRADED,
                                   error_code="FW-OUTDATED",
                                   error_description="Firmware update required"))
    return room


@pytest.fixture
def offline_room():
    room = MeetingRoom("R-003", "Offline Room", "3rd Floor", 6, RoomPlatform.STANDALONE_AV)
    room.add_component(AVComponent("Display", "display", ComponentStatus.OK))
    room.add_component(AVComponent("Camera", "camera", ComponentStatus.OFFLINE,
                                   error_code="NO-SIGNAL",
                                   error_description="Camera disconnected"))
    return room


class TestAVComponent:
    def test_default_status_ok(self):
        comp = AVComponent("Test Cam", "camera")
        assert comp.status == ComponentStatus.OK

    def test_component_with_firmware(self):
        comp = AVComponent("Codec", "codec", ComponentStatus.OK, "3.15.1")
        assert comp.firmware_version == "3.15.1"

    def test_component_with_error(self):
        comp = AVComponent("Display", "display", ComponentStatus.OFFLINE,
                           error_code="HDMI-FAIL", error_description="No signal")
        assert comp.error_code == "HDMI-FAIL"
        assert comp.error_description == "No signal"


class TestMeetingRoomStatus:
    def test_all_ok_is_healthy(self, healthy_room):
        status = healthy_room.compute_status()
        assert status == RoomStatus.HEALTHY

    def test_degraded_component_makes_room_degraded(self, degraded_room):
        status = degraded_room.compute_status()
        assert status == RoomStatus.DEGRADED

    def test_offline_component_makes_room_offline(self, offline_room):
        status = offline_room.compute_status()
        assert status == RoomStatus.OFFLINE

    def test_offline_takes_priority_over_degraded(self):
        room = MeetingRoom("R-004", "Mixed", "4th Floor", 10, RoomPlatform.ZOOM_ROOMS)
        room.add_component(AVComponent("A", "camera", ComponentStatus.DEGRADED))
        room.add_component(AVComponent("B", "display", ComponentStatus.OFFLINE))
        assert room.compute_status() == RoomStatus.OFFLINE

    def test_degraded_components_list(self, degraded_room):
        degraded_room.compute_status()
        degraded = degraded_room.degraded_components()
        assert len(degraded) == 1
        assert degraded[0].name == "Codec"

    def test_degraded_includes_offline(self, offline_room):
        offline_room.compute_status()
        problem_comps = offline_room.degraded_components()
        assert any(c.status == ComponentStatus.OFFLINE for c in problem_comps)

    def test_healthy_room_no_degraded_components(self, healthy_room):
        healthy_room.compute_status()
        assert healthy_room.degraded_components() == []

    def test_add_component(self):
        room = MeetingRoom("R-005", "Empty", "1st Floor", 2, RoomPlatform.STANDALONE_AV)
        assert len(room.components) == 0
        room.add_component(AVComponent("Cam", "camera"))
        assert len(room.components) == 1


class TestAVHealthChecker:
    def test_register_room(self, checker, healthy_room):
        checker.register_room(healthy_room)
        # Should not raise

    def test_run_health_check(self, checker, healthy_room):
        checker.register_room(healthy_room)
        result = checker.run_health_check("R-001")
        assert result.status == RoomStatus.HEALTHY

    def test_run_health_check_unknown_room_raises(self, checker):
        with pytest.raises(KeyError, match="not registered"):
            checker.run_health_check("UNKNOWN")

    def test_run_all_checks(self, checker, healthy_room, degraded_room, offline_room):
        checker.register_room(healthy_room)
        checker.register_room(degraded_room)
        checker.register_room(offline_room)
        results = checker.run_all_checks()
        assert results["R-001"] == RoomStatus.HEALTHY
        assert results["R-002"] == RoomStatus.DEGRADED
        assert results["R-003"] == RoomStatus.OFFLINE

    def test_rooms_requiring_attention(self, checker, healthy_room, degraded_room, offline_room):
        checker.register_room(healthy_room)
        checker.register_room(degraded_room)
        checker.register_room(offline_room)
        checker.run_all_checks()
        attention = checker.rooms_requiring_attention()
        attention_ids = {r.room_id for r in attention}
        assert "R-001" not in attention_ids
        assert "R-002" in attention_ids
        assert "R-003" in attention_ids

    def test_daily_readiness_report_format(self, checker, healthy_room, degraded_room):
        checker.register_room(healthy_room)
        checker.register_room(degraded_room)
        checker.run_all_checks()
        report = checker.daily_readiness_report()
        assert "Total rooms" in report
        assert "Healthy" in report
        assert "Degraded" in report

    def test_report_includes_error_details(self, checker, degraded_room):
        checker.register_room(degraded_room)
        checker.run_all_checks()
        report = checker.daily_readiness_report()
        assert "FW-OUTDATED" in report


class TestSampleOffice:
    def test_sample_office_creates_4_rooms(self):
        checker = make_sample_office()
        checker.run_all_checks()
        results = checker.run_all_checks()
        assert len(results) == 4

    def test_boardroom_a_healthy(self):
        checker = make_sample_office()
        checker.run_all_checks()
        attention_ids = {r.room_id for r in checker.rooms_requiring_attention()}
        assert "BR-A" not in attention_ids

    def test_boardroom_b_degraded(self):
        checker = make_sample_office()
        checker.run_all_checks()
        attention_ids = {r.room_id for r in checker.rooms_requiring_attention()}
        assert "BR-B" in attention_ids

    def test_meeting_room_1_offline(self):
        checker = make_sample_office()
        checker.run_all_checks()
        results = checker.run_all_checks()
        assert results["MR-01"] == RoomStatus.OFFLINE

    def test_huddle_room_1_healthy(self):
        checker = make_sample_office()
        checker.run_all_checks()
        results = checker.run_all_checks()
        assert results["HR-01"] == RoomStatus.HEALTHY

    def test_readiness_report_runs(self):
        checker = make_sample_office()
        checker.run_all_checks()
        report = checker.daily_readiness_report()
        assert len(report) > 100  # Non-trivial output
        assert "✓" in report
        assert "⚠" in report
        assert "✗" in report

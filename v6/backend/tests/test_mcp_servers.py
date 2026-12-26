"""
Tests for the MCP server tools — One Eye Clinic and City Care Lab.
No network calls — tests the tool functions directly with an in-memory DB.
"""
import json
import pytest
from datetime import date, timedelta
from unittest.mock import patch, MagicMock

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ── Helpers ───────────────────────────────────────────────────────────────────

def _patch_db(db):
    ctx = MagicMock()
    ctx.return_value = db
    ctx.query = db.query
    ctx.get   = db.get
    ctx.add   = db.add
    ctx.commit = db.commit
    ctx.refresh = db.refresh
    ctx.close = MagicMock()
    return ctx


# ── One Eye MCP Server tests ──────────────────────────────────────────────────

class TestOneEyeMCPTools:

    def _seed(self, db):
        from models.user import User
        from models.doctor import Doctor
        from models.patient import Patient
        from models.timeslot import TimeSlot
        from models.appointment import Appointment
        from services.auth_service import hash_password

        du = User(email="doc@test.com", password_hash=hash_password("x"), role="doctor")
        db.add(du); db.flush()
        doctor = Doctor(user_id=du.id, full_name="Dr. Test", specialization="Ophthalmologist")
        db.add(doctor); db.flush()

        pu = User(email="pat@test.com", password_hash=hash_password("x"), role="patient")
        db.add(pu); db.flush()
        patient = Patient(user_id=pu.id, full_name="Test Patient",
                          date_of_birth=date(1990,1,1), contact_number="9876543210")
        db.add(patient); db.flush()

        slot = TimeSlot(doctor_id=doctor.id,
                        slot_date=date.today() + timedelta(days=1),
                        start_time="10:00", is_available=True)
        db.add(slot); db.flush()
        db.commit()
        return {"doctor": doctor, "patient": patient, "slot": slot}

    def test_get_available_slots_returns_slots(self, db):
        seed = self._seed(db)
        from mcp_servers.one_eye_server import get_available_slots
        slot_date = str(date.today() + timedelta(days=1))
        with patch("mcp_servers.one_eye_server.SessionLocal", return_value=_patch_db(db)):
            result = get_available_slots(slot_date)
        assert "10:00" in result

    def test_get_available_slots_no_slots(self, db):
        self._seed(db)
        from mcp_servers.one_eye_server import get_available_slots
        with patch("mcp_servers.one_eye_server.SessionLocal", return_value=_patch_db(db)):
            result = get_available_slots("2099-01-01")
        assert "No available slots" in result

    def test_book_appointment_success(self, db):
        seed = self._seed(db)
        from mcp_servers.one_eye_server import book_appointment
        slot_date = str(date.today() + timedelta(days=1))
        with patch("mcp_servers.one_eye_server.SessionLocal", return_value=_patch_db(db)):
            result = book_appointment("Test Patient", slot_date, "10:00")
        assert "✅" in result
        assert "booked" in result.lower()

    def test_book_appointment_patient_not_found(self, db):
        self._seed(db)
        from mcp_servers.one_eye_server import book_appointment
        with patch("mcp_servers.one_eye_server.SessionLocal", return_value=_patch_db(db)):
            result = book_appointment("Nobody", "2026-12-28", "10:00")
        assert "not found" in result.lower()

    def test_book_appointment_slot_unavailable(self, db):
        seed = self._seed(db)
        seed["slot"].is_available = False
        db.commit()
        from mcp_servers.one_eye_server import book_appointment
        slot_date = str(date.today() + timedelta(days=1))
        with patch("mcp_servers.one_eye_server.SessionLocal", return_value=_patch_db(db)):
            result = book_appointment("Test Patient", slot_date, "10:00")
        assert "No available slot" in result

    def test_cancel_appointment_success(self, db):
        seed = self._seed(db)
        from models.appointment import Appointment
        appt = Appointment(patient_id=seed["patient"].id, doctor_id=seed["doctor"].id,
                           timeslot_id=seed["slot"].id, status="scheduled")
        db.add(appt)
        seed["slot"].is_available = False
        db.commit()
        from mcp_servers.one_eye_server import cancel_appointment
        with patch("mcp_servers.one_eye_server.SessionLocal", return_value=_patch_db(db)):
            result = cancel_appointment("Test Patient")
        assert "✅" in result
        assert "cancelled" in result.lower()

    def test_cancel_appointment_no_active_appointment(self, db):
        self._seed(db)
        from mcp_servers.one_eye_server import cancel_appointment
        with patch("mcp_servers.one_eye_server.SessionLocal", return_value=_patch_db(db)):
            result = cancel_appointment("Test Patient")
        assert "No active appointment" in result

    def test_get_patient_appointments_success(self, db):
        seed = self._seed(db)
        from models.appointment import Appointment
        appt = Appointment(patient_id=seed["patient"].id, doctor_id=seed["doctor"].id,
                           timeslot_id=seed["slot"].id, status="scheduled")
        db.add(appt); db.commit()
        from mcp_servers.one_eye_server import get_patient_appointments
        with patch("mcp_servers.one_eye_server.SessionLocal", return_value=_patch_db(db)):
            result = get_patient_appointments("Test Patient")
        assert "Test Patient" in result
        assert "scheduled" in result.lower()

    def test_get_patient_info_success(self, db):
        self._seed(db)
        from mcp_servers.one_eye_server import get_patient_info
        with patch("mcp_servers.one_eye_server.SessionLocal", return_value=_patch_db(db)):
            result = get_patient_info("Test Patient")
        assert "Test Patient" in result
        assert "1990" in result

    def test_save_visit_summary_success(self, db):
        seed = self._seed(db)
        from models.appointment import Appointment
        appt = Appointment(patient_id=seed["patient"].id, doctor_id=seed["doctor"].id,
                           timeslot_id=seed["slot"].id, status="scheduled")
        db.add(appt); db.commit()
        from mcp_servers.one_eye_server import save_visit_summary
        with patch("mcp_servers.one_eye_server.SessionLocal", return_value=_patch_db(db)):
            result = save_visit_summary(appt.id, "Patient has myopia.")
        assert "✅" in result
        db.expire_all()
        assert db.get(Appointment, appt.id).ai_summary == "Patient has myopia."


# ── City Care Lab MCP Server tests ────────────────────────────────────────────

class TestCityCareMCPTools:

    def test_get_test_types_returns_catalogue(self):
        from mcp_servers.city_care_lab_server import get_test_types
        result = get_test_types()
        assert "HbA1c" in result
        assert "Eye Pressure" in result

    def test_check_lab_availability_known_test(self):
        from mcp_servers.city_care_lab_server import check_lab_availability
        result = check_lab_availability("HbA1c", "2026-12-28")
        assert "available" in result.lower()
        assert "2026-12-28" in result

    def test_check_lab_availability_unknown_test(self):
        from mcp_servers.city_care_lab_server import check_lab_availability
        result = check_lab_availability("UnknownTest", "2026-12-28")
        assert "not found" in result.lower()

    def test_order_test_success(self):
        from mcp_servers.city_care_lab_server import order_test
        result = order_test("Priya Sharma", "HbA1c", "2026-12-28")
        assert "✅" in result
        assert "LAB-" in result
        assert "Priya Sharma" in result

    def test_order_test_unknown(self):
        from mcp_servers.city_care_lab_server import order_test
        result = order_test("Priya Sharma", "UnknownTest", "2026-12-28")
        assert "not in catalogue" in result.lower()

    def test_get_lab_results_known_patient(self):
        from mcp_servers.city_care_lab_server import get_lab_results
        result = get_lab_results("Priya Sharma")
        assert "Priya" in result
        assert "HbA1c" in result

    def test_get_lab_results_unknown_patient(self):
        from mcp_servers.city_care_lab_server import get_lab_results
        result = get_lab_results("Nobody")
        assert "No lab results" in result

    def test_add_visit_report_stored(self, tmp_path, monkeypatch):
        from mcp_servers import city_care_lab_server as lab
        # Redirect data file to tmp
        monkeypatch.setattr(lab, "_DATA_FILE", tmp_path / "test_data.json")
        monkeypatch.setattr(lab, "_RESULTS", dict(lab._SEED_RESULTS))
        result = lab.add_visit_report("Priya Sharma", "Diagnosed with myopia.", 99)
        assert "✅" in result
        assert "Priya Sharma" in result
        # Verify persisted
        data = json.loads((tmp_path / "test_data.json").read_text())
        assert any("Priya Sharma" in k for k in data)

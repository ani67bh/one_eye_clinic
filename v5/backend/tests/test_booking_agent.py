"""
Tests for the Booking Agent service.

Groups:
  TestExecuteBook        — _execute_book DB writer
  TestExecuteCancel      — _execute_cancel DB writer
  TestExecuteReschedule  — _execute_reschedule DB writer
  TestConfirm            — confirm() dispatcher
  TestChat               — chat() with mocked Gemini (intent routing + state)
  TestBookingAgentAPI    — HTTP endpoints /booking-agent/chat and /confirm

All tests use the shared in-memory SQLite test DB via conftest fixtures.
Gemini calls are mocked to avoid network dependency.
"""
import json
import pytest
from datetime import date, timedelta
from unittest.mock import patch, MagicMock

from sqlalchemy.orm import Session

from models.user import User
from models.doctor import Doctor
from models.patient import Patient
from models.timeslot import TimeSlot
from models.appointment import Appointment
from services.auth_service import hash_password
import services.booking_agent_service as svc
from tests.conftest import auth, login


# ── Shared seed + DB patch ────────────────────────────────────────────────────

def _seed(db: Session):
    """One doctor, one patient, two future slots, slot_a booked."""
    du = User(email="doc@ba.test", password_hash=hash_password("x"), role="doctor")
    db.add(du); db.flush()
    doctor = Doctor(user_id=du.id, full_name="Dr. Test", specialization="Ophthalmologist")
    db.add(doctor); db.flush()

    pu = User(email="pat@ba.test", password_hash=hash_password("x"), role="patient")
    db.add(pu); db.flush()
    patient = Patient(
        user_id=pu.id, full_name="Test Patient",
        date_of_birth=date(1990, 1, 1), contact_number="9876543210",
    )
    db.add(patient); db.flush()

    slot_a = TimeSlot(doctor_id=doctor.id,
                      slot_date=date.today() + timedelta(days=5),
                      start_time="09:00", is_available=True)
    slot_b = TimeSlot(doctor_id=doctor.id,
                      slot_date=date.today() + timedelta(days=6),
                      start_time="10:00", is_available=True)
    db.add(slot_a); db.add(slot_b); db.flush()

    appt = Appointment(patient_id=patient.id, doctor_id=doctor.id,
                       timeslot_id=slot_a.id, status="scheduled")
    db.add(appt)
    slot_a.is_available = False
    db.commit()

    return {"doctor": doctor, "patient": patient,
            "slot_a": slot_a, "slot_b": slot_b, "appt": appt}


def _patch_db(db):
    ctx = MagicMock()
    ctx.return_value = db
    ctx.query = db.query
    ctx.get = db.get
    ctx.add = db.add
    ctx.commit = db.commit
    ctx.refresh = db.refresh
    ctx.close = MagicMock()
    return ctx


def _mock_gemini(response_dict: dict):
    return patch.object(svc, "_gemini_generate", return_value=json.dumps(response_dict))


# ── _execute_book ─────────────────────────────────────────────────────────────

class TestExecuteBook:

    def test_books_available_slot(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_book({"patient_id": seed["patient"].id,
                                       "timeslot_id": seed["slot_b"].id})
        assert "✅" in reply
        assert "booked" in reply.lower()

    def test_marks_slot_unavailable_after_booking(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc._execute_book({"patient_id": seed["patient"].id, "timeslot_id": seed["slot_b"].id})
        db.expire_all()
        assert db.get(TimeSlot, seed["slot_b"].id).is_available is False

    def test_creates_appointment_record(self, db):
        seed = _seed(db)
        count_before = db.query(Appointment).count()
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc._execute_book({"patient_id": seed["patient"].id, "timeslot_id": seed["slot_b"].id})
        assert db.query(Appointment).count() == count_before + 1

    def test_reply_includes_patient_name(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_book({"patient_id": seed["patient"].id,
                                       "timeslot_id": seed["slot_b"].id})
        assert "Test Patient" in reply

    def test_fails_on_already_booked_slot(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_book({"patient_id": seed["patient"].id,
                                       "timeslot_id": seed["slot_a"].id})
        assert "❌" in reply

    def test_fails_on_nonexistent_slot(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_book({"patient_id": seed["patient"].id, "timeslot_id": 9999})
        assert "❌" in reply


# ── _execute_cancel ───────────────────────────────────────────────────────────

class TestExecuteCancel:

    def test_cancels_scheduled_appointment(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_cancel({"appointment_id": seed["appt"].id})
        assert "✅" in reply
        assert "cancelled" in reply.lower()

    def test_frees_slot_after_cancel(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc._execute_cancel({"appointment_id": seed["appt"].id})
        db.expire_all()
        assert db.get(TimeSlot, seed["slot_a"].id).is_available is True

    def test_appointment_status_set_to_cancelled(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc._execute_cancel({"appointment_id": seed["appt"].id})
        db.expire_all()
        assert db.get(Appointment, seed["appt"].id).status == "cancelled"

    def test_fails_on_nonexistent_appointment(self, db):
        _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_cancel({"appointment_id": 9999})
        assert "❌" in reply

    def test_fails_if_already_cancelled(self, db):
        seed = _seed(db)
        seed["appt"].status = "cancelled"
        db.commit()
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_cancel({"appointment_id": seed["appt"].id})
        assert "❌" in reply

    def test_fails_if_completed(self, db):
        seed = _seed(db)
        seed["appt"].status = "completed"
        db.commit()
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_cancel({"appointment_id": seed["appt"].id})
        assert "❌" in reply


# ── _execute_reschedule ───────────────────────────────────────────────────────

class TestExecuteReschedule:

    def test_reschedules_to_new_slot(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_reschedule({"appointment_id": seed["appt"].id,
                                             "new_timeslot_id": seed["slot_b"].id})
        assert "✅" in reply
        assert "rescheduled" in reply.lower()

    def test_old_slot_freed_after_reschedule(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc._execute_reschedule({"appointment_id": seed["appt"].id,
                                     "new_timeslot_id": seed["slot_b"].id})
        db.expire_all()
        assert db.get(TimeSlot, seed["slot_a"].id).is_available is True

    def test_new_slot_marked_unavailable(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc._execute_reschedule({"appointment_id": seed["appt"].id,
                                     "new_timeslot_id": seed["slot_b"].id})
        db.expire_all()
        assert db.get(TimeSlot, seed["slot_b"].id).is_available is False

    def test_appointment_timeslot_id_updated(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc._execute_reschedule({"appointment_id": seed["appt"].id,
                                     "new_timeslot_id": seed["slot_b"].id})
        db.expire_all()
        assert db.get(Appointment, seed["appt"].id).timeslot_id == seed["slot_b"].id

    def test_reply_includes_new_date(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_reschedule({"appointment_id": seed["appt"].id,
                                             "new_timeslot_id": seed["slot_b"].id})
        expected_date = str(seed["slot_b"].slot_date)
        assert expected_date in reply

    def test_fails_on_unavailable_new_slot(self, db):
        seed = _seed(db)
        seed["slot_b"].is_available = False
        db.commit()
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_reschedule({"appointment_id": seed["appt"].id,
                                             "new_timeslot_id": seed["slot_b"].id})
        assert "❌" in reply

    def test_fails_on_nonexistent_appointment(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_reschedule({"appointment_id": 9999,
                                             "new_timeslot_id": seed["slot_b"].id})
        assert "❌" in reply


# ── confirm() ─────────────────────────────────────────────────────────────────

class TestConfirm:

    def _set_pending(self, session_id, action, details, summary="summary"):
        svc._pending[session_id] = {"action": action, "summary": summary, "details": details}
        svc._history[session_id] = []

    def test_confirm_book_executes_booking(self, db):
        seed = _seed(db)
        self._set_pending("s-book", "book",
                          {"patient_id": seed["patient"].id, "timeslot_id": seed["slot_b"].id})
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            result = svc.confirm(True, "s-book")
        assert "✅" in result["reply"]
        assert result["interrupted"] is False

    def test_confirm_cancel_executes_cancel(self, db):
        seed = _seed(db)
        self._set_pending("s-cancel", "cancel", {"appointment_id": seed["appt"].id})
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            result = svc.confirm(True, "s-cancel")
        assert "✅" in result["reply"]

    def test_confirm_reschedule_executes_reschedule(self, db):
        seed = _seed(db)
        self._set_pending("s-reschedule", "reschedule",
                          {"appointment_id": seed["appt"].id,
                           "new_timeslot_id": seed["slot_b"].id})
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            result = svc.confirm(True, "s-reschedule")
        assert "✅" in result["reply"]

    def test_deny_aborts_and_clears_pending(self, db):
        seed = _seed(db)
        self._set_pending("s-deny", "book",
                          {"patient_id": seed["patient"].id, "timeslot_id": seed["slot_b"].id})
        result = svc.confirm(False, "s-deny")
        assert svc._pending.get("s-deny") is None
        assert result["interrupted"] is False

    def test_deny_does_not_modify_db(self, db):
        seed = _seed(db)
        count_before = db.query(Appointment).count()
        self._set_pending("s-deny2", "book",
                          {"patient_id": seed["patient"].id, "timeslot_id": seed["slot_b"].id})
        svc.confirm(False, "s-deny2")
        assert db.query(Appointment).count() == count_before

    def test_confirm_with_no_pending_returns_error(self, db):
        svc._pending["ghost"] = None
        svc._history["ghost"] = []
        result = svc.confirm(True, "ghost")
        assert "no pending" in result["reply"].lower()

    def test_history_updated_after_confirm(self, db):
        seed = _seed(db)
        self._set_pending("s-hist", "cancel", {"appointment_id": seed["appt"].id})
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc.confirm(True, "s-hist")
        history = svc._history.get("s-hist", [])
        assert any(m["role"] == "assistant" for m in history)

    def test_pending_cleared_after_confirm(self, db):
        seed = _seed(db)
        self._set_pending("s-clear", "cancel", {"appointment_id": seed["appt"].id})
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc.confirm(True, "s-clear")
        assert svc._pending.get("s-clear") is None


# ── chat() with mocked Gemini ─────────────────────────────────────────────────

class TestChat:

    def _run(self, db, message, session_id, gemini_resp):
        with _mock_gemini(gemini_resp), \
             patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            return svc.chat(message, session_id)

    # ── chat intent ──────────────────────────────────────────────────────────
    def test_chat_intent_returns_llm_reply(self, db):
        _seed(db)
        result = self._run(db, "Hello!", "c1",
                           {"intent": "chat", "entities": {}, "reply": "Hi!"})
        assert result["reply"] == "Hi!"
        assert result["interrupted"] is False

    def test_chat_intent_no_interrupt_data(self, db):
        _seed(db)
        result = self._run(db, "Hello!", "c2",
                           {"intent": "chat", "entities": {}, "reply": "Hi!"})
        assert result["interrupt_data"] is None

    # ── read intent ──────────────────────────────────────────────────────────
    def test_read_intent_no_interrupt(self, db):
        _seed(db)
        result = self._run(db, "List doctors", "c3", {
            "intent": "read",
            "entities": {"doctor_id": None, "slot_date": None, "patient_name": None},
            "reply": "Looking up…",
        })
        assert result["interrupted"] is False

    def test_read_intent_includes_doctor_in_reply(self, db):
        _seed(db)
        result = self._run(db, "List doctors", "c4", {
            "intent": "read",
            "entities": {"doctor_id": None, "slot_date": None, "patient_name": None},
            "reply": "Looking up…",
        })
        # execute_read_node returns doctor info
        assert "Dr." in result["reply"] or "doctor" in result["reply"].lower()

    # ── cancel intent ────────────────────────────────────────────────────────
    def test_cancel_by_name_triggers_interrupt(self, db):
        seed = _seed(db)
        result = self._run(db, "Cancel Test Patient's appointment", "c5", {
            "intent": "cancel",
            "entities": {"patient_name": "Test Patient", "appointment_id": None},
            "reply": "I'll arrange the cancellation.",
        })
        assert result["interrupted"] is True
        assert result["interrupt_data"]["action"] == "cancel"
        assert result["interrupt_data"]["details"]["appointment_id"] == seed["appt"].id

    def test_cancel_unknown_patient_no_interrupt(self, db):
        _seed(db)
        result = self._run(db, "Cancel Nobody's appointment", "c6", {
            "intent": "cancel",
            "entities": {"patient_name": "Nobody", "appointment_id": None},
            "reply": "I'll arrange it.",
        })
        assert result["interrupted"] is False
        assert "couldn't find" in result["reply"].lower()

    def test_cancel_reply_not_premature_llm_message(self, db):
        # The bug was: LLM "I'll arrange..." leaked through on failure.
        # On failure, the agent must return its own helpful message, not the LLM's reply.
        _seed(db)
        result = self._run(db, "Cancel Nobody's appointment", "c7", {
            "intent": "cancel",
            "entities": {"patient_name": "Nobody", "appointment_id": None},
            "reply": "I'll arrange the cancellation right away.",
        })
        assert "I'll arrange" not in result["reply"]

    # ── reschedule intent ────────────────────────────────────────────────────
    def test_reschedule_missing_date_asks_for_it(self, db):
        _seed(db)
        result = self._run(db, "Reschedule Test Patient", "c8", {
            "intent": "reschedule",
            "entities": {
                "patient_name": "Test Patient",
                "appointment_id": None, "new_timeslot_id": None,
                "slot_date": None, "slot_time": None,
            },
            "reply": "I'll arrange it.",
        })
        assert result["interrupted"] is False
        reply_lower = result["reply"].lower()
        assert "what date" in reply_lower or "date and time" in reply_lower or "reschedule" in reply_lower

    def test_reschedule_missing_date_shows_current_appointment(self, db):
        seed = _seed(db)
        result = self._run(db, "Reschedule Test Patient", "c9", {
            "intent": "reschedule",
            "entities": {
                "patient_name": "Test Patient",
                "appointment_id": None, "new_timeslot_id": None,
                "slot_date": None, "slot_time": None,
            },
            "reply": "I'll arrange it.",
        })
        # Agent should surface current appointment details
        assert "09:00" in result["reply"] or "currently" in result["reply"].lower()

    def test_reschedule_unknown_patient_gives_error(self, db):
        _seed(db)
        result = self._run(db, "Reschedule John Doe", "c10", {
            "intent": "reschedule",
            "entities": {
                "patient_name": "John Doe",
                "appointment_id": None, "new_timeslot_id": None,
                "slot_date": None, "slot_time": None,
            },
            "reply": "I'll arrange it.",
        })
        assert result["interrupted"] is False
        assert "couldn't find" in result["reply"].lower()

    def test_reschedule_no_appointments_asks_to_book_first(self, db):
        seed = _seed(db)
        # Mark existing appointment cancelled so patient has none
        seed["appt"].status = "cancelled"
        db.commit()
        result = self._run(db, "Reschedule Test Patient", "c11", {
            "intent": "reschedule",
            "entities": {
                "patient_name": "Test Patient",
                "appointment_id": None, "new_timeslot_id": None,
                "slot_date": None, "slot_time": None,
            },
            "reply": "I'll arrange it.",
        })
        assert result["interrupted"] is False
        assert "book" in result["reply"].lower() or "no" in result["reply"].lower()

    # ── history / multi-turn ─────────────────────────────────────────────────
    def test_history_accumulated_across_turns(self, db):
        _seed(db)
        sid = "hist-multi"
        gemini = {"intent": "chat", "entities": {}, "reply": "Turn 1"}
        with _mock_gemini(gemini), patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc.chat("First message", sid)
        gemini["reply"] = "Turn 2"
        with _mock_gemini(gemini), patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc.chat("Second message", sid)
        history = svc._history.get(sid, [])
        assert len(history) == 4  # user+bot × 2

    def test_different_sessions_are_isolated(self, db):
        _seed(db)
        g = {"intent": "chat", "entities": {}, "reply": "ok"}
        with _mock_gemini(g), patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc.chat("msg A", "sess-A")
        with _mock_gemini(g), patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc.chat("msg B", "sess-B")
        assert len(svc._history.get("sess-A", [])) == 2
        assert len(svc._history.get("sess-B", [])) == 2


# ── HTTP endpoints ─────────────────────────────────────────────────────────────

class TestBookingAgentAPI:

    def _staff_token(self, client, seeded_db):
        return login(client, "staff@test.com", "staffpass123")

    def test_chat_endpoint_requires_staff_role(self, client, seeded_db):
        # Register a patient and try to access booking agent
        client.post("/auth/register", json={
            "full_name": "P", "email": "p@t.com", "password": "pass1234",
            "date_of_birth": "1990-01-01", "contact_number": "1234567",
        })
        pat_token = login(client, "p@t.com", "pass1234")
        r = client.post("/booking-agent/chat",
                        json={"message": "hi", "session_id": "x"},
                        headers=auth(pat_token))
        assert r.status_code == 403

    def test_confirm_endpoint_requires_staff_role(self, client, seeded_db):
        client.post("/auth/register", json={
            "full_name": "P", "email": "p@t.com", "password": "pass1234",
            "date_of_birth": "1990-01-01", "contact_number": "1234567",
        })
        pat_token = login(client, "p@t.com", "pass1234")
        r = client.post("/booking-agent/confirm",
                        json={"session_id": "x", "confirmed": True},
                        headers=auth(pat_token))
        assert r.status_code == 403

    def test_chat_endpoint_unauthenticated_returns_403(self, client, seeded_db):
        r = client.post("/booking-agent/chat",
                        json={"message": "hi", "session_id": "x"})
        assert r.status_code in (401, 403)

    def test_chat_endpoint_returns_reply_shape(self, client, seeded_db):
        token = self._staff_token(client, seeded_db)
        gemini_resp = {"intent": "chat", "entities": {}, "reply": "Hello staff!"}
        with _mock_gemini(gemini_resp):
            r = client.post("/booking-agent/chat",
                            json={"message": "hi", "session_id": "api-test-1"},
                            headers=auth(token))
        assert r.status_code == 200
        data = r.json()
        assert "reply" in data
        assert "interrupted" in data
        assert "interrupt_data" in data

    def test_confirm_endpoint_no_pending_returns_message(self, client, seeded_db):
        token = self._staff_token(client, seeded_db)
        # Ensure no pending for this session
        svc._pending["api-no-pending"] = None
        svc._history["api-no-pending"] = []
        r = client.post("/booking-agent/confirm",
                        json={"session_id": "api-no-pending", "confirmed": True},
                        headers=auth(token))
        assert r.status_code == 200
        assert "reply" in r.json()

    def test_confirm_deny_returns_200(self, client, seeded_db):
        token = self._staff_token(client, seeded_db)
        svc._pending["api-deny"] = {
            "action": "book", "summary": "s",
            "details": {"patient_id": 1, "timeslot_id": 1},
        }
        svc._history["api-deny"] = []
        r = client.post("/booking-agent/confirm",
                        json={"session_id": "api-deny", "confirmed": False},
                        headers=auth(token))
        assert r.status_code == 200
        assert "cancel" in r.json()["reply"].lower() or "action" in r.json()["reply"].lower()


# ── v5-specific: rescheduled status ──────────────────────────────────────────

class TestRescheduledStatus:

    def test_reschedule_sets_status_to_rescheduled(self, db):
        seed = _seed(db)
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            svc._execute_reschedule({"appointment_id": seed["appt"].id,
                                     "new_timeslot_id": seed["slot_b"].id})
        db.expire_all()
        appt = db.get(Appointment, seed["appt"].id)
        assert appt.status == "rescheduled"

    def test_can_cancel_rescheduled_appointment(self, db):
        seed = _seed(db)
        seed["appt"].status = "rescheduled"
        db.commit()
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_cancel({"appointment_id": seed["appt"].id})
        assert "✅" in reply

    def test_cannot_cancel_completed_appointment(self, db):
        seed = _seed(db)
        seed["appt"].status = "completed"
        db.commit()
        with patch.object(svc, "SessionLocal", return_value=_patch_db(db)):
            reply = svc._execute_cancel({"appointment_id": seed["appt"].id})
        assert "❌" in reply

# One Eye Clinic — Version 3 · Test Report

**Generated:** 2026-12-20  
**Branch:** master  
**Stack:** FastAPI + SQLite · React + Vite · RAG: Hybrid BM25 + ChromaDB + Gemini

---

## Summary

| Category | Tests | Passed | Failed |
|---|---|---|---|
| Backend Pytest | 69 | 69 | 0 |
| Frontend Vitest | 38 | 38 | 0 |
| RAG Routing Tests | 8 | 8 | 0 |
| Playwright UI Flows | 7 | 7 | 0 |
| **Total** | **122** | **122** | **0** |

> All 122 tests passed with 0 failures.

---

## Backend Pytest — 69 / 69 ✅

### test_appointments.py — 14 tests
| Test | Result |
|---|---|
| test_patient_can_book_appointment | ✅ PASS |
| test_double_booking_prevented | ✅ PASS |
| test_slot_becomes_unavailable_after_booking | ✅ PASS |
| test_patient_can_see_own_appointments | ✅ PASS |
| test_patient_cannot_see_others_appointments | ✅ PASS |
| test_patient_can_cancel_outside_cutoff | ✅ PASS |
| test_slot_freed_after_cancellation | ✅ PASS |
| test_staff_can_book_for_patient | ✅ PASS |
| test_staff_missing_patient_id_returns_422 | ✅ PASS |
| test_doctor_can_complete_own_appointment | ✅ PASS |
| test_cannot_cancel_completed_appointment | ✅ PASS |
| test_patient_cannot_complete_appointment | ✅ PASS |
| test_staff_sees_all_appointments | ✅ PASS |
| test_booking_nonexistent_slot_returns_404 | ✅ PASS |

### test_auth.py — 11 tests
| Test | Result |
|---|---|
| test_patient_self_register | ✅ PASS |
| test_register_duplicate_email | ✅ PASS |
| test_register_short_password | ✅ PASS |
| test_register_invalid_contact_number | ✅ PASS |
| test_register_future_dob | ✅ PASS |
| test_login_staff | ✅ PASS |
| test_login_doctor | ✅ PASS |
| test_login_invalid_password | ✅ PASS |
| test_login_unknown_email | ✅ PASS |
| test_me_returns_current_user | ✅ PASS |
| test_me_requires_auth | ✅ PASS |

### test_database.py — 27 tests
| Test | Result |
|---|---|
| TestUserModel::test_user_created_with_correct_fields | ✅ PASS |
| TestUserModel::test_is_active_defaults_to_true | ✅ PASS |
| TestUserModel::test_created_at_auto_set | ✅ PASS |
| TestUserModel::test_email_uniqueness_enforced | ✅ PASS |
| TestUserModel::test_duplicate_email_different_roles_still_rejected | ✅ PASS |
| TestPatientModel::test_patient_linked_to_user | ✅ PASS |
| TestPatientModel::test_user_to_patient_backref | ✅ PASS |
| TestPatientModel::test_patient_user_id_unique | ✅ PASS |
| TestPatientModel::test_medical_notes_nullable | ✅ PASS |
| TestDoctorModel::test_doctor_linked_to_user | ✅ PASS |
| TestDoctorModel::test_doctor_has_empty_slots_initially | ✅ PASS |
| TestDoctorModel::test_doctor_has_empty_appointments_initially | ✅ PASS |
| TestStaffModel::test_staff_created_and_linked | ✅ PASS |
| TestStaffModel::test_staff_user_id_unique | ✅ PASS |
| TestTimeSlotModel::test_slot_is_available_by_default | ✅ PASS |
| TestTimeSlotModel::test_slot_linked_to_doctor | ✅ PASS |
| TestTimeSlotModel::test_duplicate_slot_raises_integrity_error | ✅ PASS |
| TestTimeSlotModel::test_same_time_different_doctors_allowed | ✅ PASS |
| TestTimeSlotModel::test_same_doctor_different_dates_allowed | ✅ PASS |
| TestTimeSlotModel::test_same_doctor_same_date_different_times_allowed | ✅ PASS |
| TestAppointmentModel::test_appointment_status_defaults_to_scheduled | ✅ PASS |
| TestAppointmentModel::test_booked_at_auto_set | ✅ PASS |
| TestAppointmentModel::test_cancelled_at_and_completed_at_null_by_default | ✅ PASS |
| TestAppointmentModel::test_appointment_relationships_load | ✅ PASS |
| TestAppointmentModel::test_one_appointment_per_slot_enforced | ✅ PASS |
| TestAppointmentModel::test_status_transition_to_cancelled | ✅ PASS |
| TestAppointmentModel::test_status_transition_to_completed | ✅ PASS |
| TestAppointmentModel::test_patient_appointments_backref | ✅ PASS |
| TestAppointmentModel::test_doctor_appointments_backref | ✅ PASS |

### test_patients.py — 7 tests
| Test | Result |
|---|---|
| test_staff_can_list_patients | ✅ PASS |
| test_staff_can_search_patients_by_name | ✅ PASS |
| test_patient_cannot_list_all_patients | ✅ PASS |
| test_staff_can_get_patient_by_id | ✅ PASS |
| test_staff_can_update_patient | ✅ PASS |
| test_doctor_cannot_update_patient | ✅ PASS |
| test_get_nonexistent_patient_returns_404 | ✅ PASS |

### test_slots.py — 10 tests
| Test | Result |
|---|---|
| test_staff_can_create_slots | ✅ PASS |
| test_duplicate_slots_are_skipped | ✅ PASS |
| test_cannot_create_slots_in_past | ✅ PASS |
| test_non_30min_boundary_rejected | ✅ PASS |
| test_patient_cannot_create_slots | ✅ PASS |
| test_staff_can_delete_available_slot | ✅ PASS |
| test_cannot_delete_booked_slot | ✅ PASS |
| test_get_slots_returns_all_for_date | ✅ PASS |

---

## Frontend Vitest — 38 / 38 ✅

### AppointmentCard.test.tsx — 11 tests
| Test | Result |
|---|---|
| shows cancel button for scheduled appointment (patient, outside cutoff) | ✅ PASS |
| hides cancel button for patient within 2-hour cutoff | ✅ PASS |
| shows cancel button for staff regardless of time | ✅ PASS |
| shows Mark Complete button for doctor on scheduled appointment | ✅ PASS |
| hides all action buttons on cancelled appointment | ✅ PASS |
| hides all action buttons on completed appointment | ✅ PASS |
| calls cancel API and refreshes on cancel click | ✅ PASS |
| calls complete API and refreshes on mark complete click | ✅ PASS |
| displays doctor name for patient role | ✅ PASS |
| displays patient name for staff role | ✅ PASS |
| shows SCHEDULED / CANCELLED status badge | ✅ PASS |

### AuthContext.test.tsx — 5 tests
| Test | Result |
|---|---|
| initial state is empty when localStorage is clear | ✅ PASS |
| login stores token and role | ✅ PASS |
| login persists token to localStorage | ✅ PASS |
| logout clears token and role | ✅ PASS |
| restores auth state from localStorage on mount | ✅ PASS |

### Login.test.tsx — 5 tests
| Test | Result |
|---|---|
| renders email, password fields and sign-in button | ✅ PASS |
| shows error message on invalid credentials | ✅ PASS |
| stores token in localStorage on successful login | ✅ PASS |
| button shows loading state while submitting | ✅ PASS |
| shows register link | ✅ PASS |

### ProtectedRoute.test.tsx — 4 tests
| Test | Result |
|---|---|
| renders children when authenticated with correct role | ✅ PASS |
| redirects to login when not authenticated | ✅ PASS |
| redirects to login when authenticated but wrong role | ✅ PASS |
| allows staff role to access staff route | ✅ PASS |

### Register.test.tsx — 4 tests
| Test | Result |
|---|---|
| renders all registration fields | ✅ PASS |
| calls POST /auth/register with form data on submit | ✅ PASS |
| shows error message when registration fails | ✅ PASS |
| shows sign-in link | ✅ PASS |

### SlotPicker.test.tsx — 8 tests
| Test | Result |
|---|---|
| shows loading state while fetching | ✅ PASS |
| renders available and unavailable slots | ✅ PASS |
| unavailable slot button is disabled | ✅ PASS |
| calls onSelect with slot id when available slot is clicked | ✅ PASS |
| does not call onSelect when unavailable slot is clicked | ✅ PASS |
| shows empty message when no slots available | ✅ PASS |
| fetches slots whenever doctorId or date changes | ✅ PASS |
| selected slot has highlighted border style | ✅ PASS |

---

## RAG Routing Tests — 8 / 8 ✅

| Question | Route | Citations | Result |
|---|---|---|---|
| Which patient is most serious? | `patient` | 9 | ✅ PASS |
| What is the cancellation policy? | `policy` | 5 | ✅ PASS |
| What are the clinic hours? | `policy` | 5 | ✅ PASS |
| What causes diabetic retinopathy? | `medical` | 5 | ✅ PASS |
| What is glaucoma? | `medical` | 5 | ✅ PASS |
| How does cataract form? | `medical` | 5 | ✅ PASS |
| Does Arjun Mehta have critical conditions? | `patient` | 9 | ✅ PASS |
| What if a patient has a heart attack? | `patient` | 5 | ✅ PASS — emergency contacts triggered |

---

## Red Flag Check — All 4 Patients

| Patient | Flags | Severity |
|---|---|---|
| Priya Sharma | Myopia (−3.5 D) · Dry eye symptoms | LOW |
| Arjun Mehta | Diabetic retinopathy · HbA1c 9.2% poorly controlled · Progressive monitoring | HIGH · HIGH · MEDIUM |
| Sunita Verma | Penicillin allergy (pre-op) · Cataract surgery needed within 3 months | HIGH · MEDIUM |
| Rahul Nair | Hyperopia +2.0 D · Allergic conjunctivitis (seasonal) | LOW |

---

## Playwright UI Flows — 7 / 7 ✅

| Flow | Observed | Result |
|---|---|---|
| Doctor login | Landed on /doctor, Eye Fact Banner loaded | ✅ PASS |
| Patient Record tab | All 4 patients listed with filter box | ✅ PASS |
| Red Flag — Arjun Mehta | 2 HIGH flags visible in UI | ✅ PASS |
| Patient Assistant | Route badge + citations toggle present | ✅ PASS |
| Staff login | Appointments / Patients / Slots tabs, booking form | ✅ PASS |
| Staff slots | Slot picker present on page | ✅ PASS |
| Patient login (Priya Sharma) | Welcome screen, appointments, booking form | ✅ PASS |

---

## Bug Fixed During Testing

| Bug | Fix |
|---|---|
| Doctor header showed "Dr. Dr. Rajan Kumar" | Removed duplicate `Dr.` prefix — now shows "Dr. Rajan Kumar" |

---

*One Eye Clinic v3 · 2026-12-20*

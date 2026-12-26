# One Eye Clinic v6 — Test Report

**Date:** 2026-12-27  
**Branch:** master  
**Result:** ✅ 133 / 133 passed — 0 failed

---

## Summary

| Suite | Tool | Files | Tests | Result |
|---|---|---|---|---|
| Backend | pytest | 6 | 90 | ✅ 90 / 90 |
| Frontend Unit | vitest | 4 | 21 | ✅ 21 / 21 |
| End-to-End | Playwright (Chromium) | 2 | 22 | ✅ 22 / 22 |
| **Total** | | **12** | **133** | **✅ 133 / 133** |

---

## Backend — pytest (90 / 90)

### `tests/test_appointments.py` — 16 tests

| # | Test | Result |
|---|---|---|
| 1 | test_patient_can_book_appointment | ✅ |
| 2 | test_double_booking_prevented | ✅ |
| 3 | test_slot_becomes_unavailable_after_booking | ✅ |
| 4 | test_patient_can_see_own_appointments | ✅ |
| 5 | test_patient_cannot_see_others_appointments | ✅ |
| 6 | test_patient_can_cancel_outside_cutoff | ✅ |
| 7 | test_slot_freed_after_cancellation | ✅ |
| 8 | test_staff_can_book_for_patient | ✅ |
| 9 | test_staff_missing_patient_id_returns_422 | ✅ |
| 10 | test_doctor_can_complete_own_appointment | ✅ |
| 11 | test_cannot_cancel_completed_appointment | ✅ |
| 12 | test_patient_cannot_complete_appointment | ✅ |
| 13 | test_staff_sees_all_appointments | ✅ |
| 14 | test_booking_nonexistent_slot_returns_404 | ✅ |
| 15 | test_rescheduled_status_is_valid | ✅ |
| 16 | test_rescheduled_appointment_visible_in_list | ✅ |

### `tests/test_auth.py` — 11 tests

| # | Test | Result |
|---|---|---|
| 1 | test_patient_self_register | ✅ |
| 2 | test_register_duplicate_email | ✅ |
| 3 | test_register_short_password | ✅ |
| 4 | test_register_invalid_contact_number | ✅ |
| 5 | test_register_future_dob | ✅ |
| 6 | test_login_staff | ✅ |
| 7 | test_login_doctor | ✅ |
| 8 | test_login_invalid_password | ✅ |
| 9 | test_login_unknown_email | ✅ |
| 10 | test_me_returns_current_user | ✅ |
| 11 | test_me_requires_auth | ✅ |

### `tests/test_database.py` — 30 tests

| # | Test | Result |
|---|---|---|
| 1 | TestUserModel · test_user_created_with_correct_fields | ✅ |
| 2 | TestUserModel · test_is_active_defaults_to_true | ✅ |
| 3 | TestUserModel · test_created_at_auto_set | ✅ |
| 4 | TestUserModel · test_email_uniqueness_enforced | ✅ |
| 5 | TestUserModel · test_duplicate_email_different_roles_still_rejected | ✅ |
| 6 | TestPatientModel · test_patient_linked_to_user | ✅ |
| 7 | TestPatientModel · test_user_to_patient_backref | ✅ |
| 8 | TestPatientModel · test_patient_user_id_unique | ✅ |
| 9 | TestPatientModel · test_medical_notes_nullable | ✅ |
| 10 | TestDoctorModel · test_doctor_linked_to_user | ✅ |
| 11 | TestDoctorModel · test_doctor_has_empty_slots_initially | ✅ |
| 12 | TestDoctorModel · test_doctor_has_empty_appointments_initially | ✅ |
| 13 | TestStaffModel · test_staff_created_and_linked | ✅ |
| 14 | TestStaffModel · test_staff_user_id_unique | ✅ |
| 15 | TestTimeSlotModel · test_slot_is_available_by_default | ✅ |
| 16 | TestTimeSlotModel · test_slot_linked_to_doctor | ✅ |
| 17 | TestTimeSlotModel · test_duplicate_slot_raises_integrity_error | ✅ |
| 18 | TestTimeSlotModel · test_same_time_different_doctors_allowed | ✅ |
| 19 | TestTimeSlotModel · test_same_doctor_different_dates_allowed | ✅ |
| 20 | TestTimeSlotModel · test_same_doctor_same_date_different_times_allowed | ✅ |
| 21 | TestAppointmentModel · test_appointment_status_defaults_to_scheduled | ✅ |
| 22 | TestAppointmentModel · test_booked_at_auto_set | ✅ |
| 23 | TestAppointmentModel · test_cancelled_at_and_completed_at_null_by_default | ✅ |
| 24 | TestAppointmentModel · test_appointment_relationships_load | ✅ |
| 25 | TestAppointmentModel · test_one_appointment_per_slot_enforced | ✅ |
| 26 | TestAppointmentModel · test_status_transition_to_cancelled | ✅ |
| 27 | TestAppointmentModel · test_status_transition_to_completed | ✅ |
| 28 | TestAppointmentModel · test_patient_appointments_backref | ✅ |
| 29 | TestAppointmentModel · test_doctor_appointments_backref | ✅ |
| 30 | TestAppointmentModel · test_status_transition_to_rescheduled | ✅ |

### `tests/test_mcp_servers.py` — 18 tests

| # | Test | Result |
|---|---|---|
| 1 | TestOneEyeMCPTools · test_get_available_slots_returns_slots | ✅ |
| 2 | TestOneEyeMCPTools · test_get_available_slots_no_slots | ✅ |
| 3 | TestOneEyeMCPTools · test_book_appointment_success | ✅ |
| 4 | TestOneEyeMCPTools · test_book_appointment_patient_not_found | ✅ |
| 5 | TestOneEyeMCPTools · test_book_appointment_slot_unavailable | ✅ |
| 6 | TestOneEyeMCPTools · test_cancel_appointment_success | ✅ |
| 7 | TestOneEyeMCPTools · test_cancel_appointment_no_active_appointment | ✅ |
| 8 | TestOneEyeMCPTools · test_get_patient_appointments_success | ✅ |
| 9 | TestOneEyeMCPTools · test_get_patient_info_success | ✅ |
| 10 | TestOneEyeMCPTools · test_save_visit_summary_success | ✅ |
| 11 | TestCityCareMCPTools · test_get_test_types_returns_catalogue | ✅ |
| 12 | TestCityCareMCPTools · test_check_lab_availability_known_test | ✅ |
| 13 | TestCityCareMCPTools · test_check_lab_availability_unknown_test | ✅ |
| 14 | TestCityCareMCPTools · test_order_test_success | ✅ |
| 15 | TestCityCareMCPTools · test_order_test_unknown | ✅ |
| 16 | TestCityCareMCPTools · test_get_lab_results_known_patient | ✅ |
| 17 | TestCityCareMCPTools · test_get_lab_results_unknown_patient | ✅ |
| 18 | TestCityCareMCPTools · test_add_visit_report_stored | ✅ |

### `tests/test_patients.py` — 7 tests

| # | Test | Result |
|---|---|---|
| 1 | test_staff_can_list_patients | ✅ |
| 2 | test_staff_can_search_patients_by_name | ✅ |
| 3 | test_patient_cannot_list_all_patients | ✅ |
| 4 | test_staff_can_get_patient_by_id | ✅ |
| 5 | test_staff_can_update_patient | ✅ |
| 6 | test_doctor_cannot_update_patient | ✅ |
| 7 | test_get_nonexistent_patient_returns_404 | ✅ |

### `tests/test_slots.py` — 8 tests

| # | Test | Result |
|---|---|---|
| 1 | test_staff_can_create_slots | ✅ |
| 2 | test_duplicate_slots_are_skipped | ✅ |
| 3 | test_cannot_create_slots_in_past | ✅ |
| 4 | test_non_30min_boundary_rejected | ✅ |
| 5 | test_patient_cannot_create_slots | ✅ |
| 6 | test_staff_can_delete_available_slot | ✅ |
| 7 | test_cannot_delete_booked_slot | ✅ |
| 8 | test_get_slots_returns_all_for_date | ✅ |

---

## Frontend Unit Tests — vitest (21 / 21)

### `src/tests/AuthContext.test.tsx` — 5 tests

| # | Test | Result |
|---|---|---|
| 1 | initial state is empty when localStorage is clear | ✅ |
| 2 | login stores token and role | ✅ |
| 3 | login persists token to localStorage | ✅ |
| 4 | logout clears token and role | ✅ |
| 5 | restores auth state from localStorage on mount | ✅ |

### `src/tests/Login.test.tsx` — 5 tests

| # | Test | Result |
|---|---|---|
| 1 | renders email, password fields and sign-in button | ✅ |
| 2 | shows error message on invalid credentials | ✅ |
| 3 | stores token in localStorage on successful login | ✅ |
| 4 | button shows loading state while submitting | ✅ |
| 5 | shows register link | ✅ |

### `src/tests/MCPAgent.test.tsx` — 7 tests

| # | Test | Result |
|---|---|---|
| 1 | MCP Agent page renders chat header | ✅ |
| 2 | MCP Agent page renders tool trace panel | ✅ |
| 3 | MCP Agent page renders One Eye server label | ✅ |
| 4 | MCP Agent page renders City Care Lab label | ✅ |
| 5 | MCP Agent page renders input field | ✅ |
| 6 | MCP Agent page renders suggestion chips | ✅ |
| 7 | MCP Agent page renders Back button | ✅ |

### `src/tests/ProtectedRoute.test.tsx` — 4 tests

| # | Test | Result |
|---|---|---|
| 1 | renders children when authenticated with correct role | ✅ |
| 2 | redirects to login when not authenticated | ✅ |
| 3 | redirects to login when authenticated but wrong role | ✅ |
| 4 | allows staff role to access staff route | ✅ |

---

## End-to-End Tests — Playwright (22 / 22)

Browser: Chromium · headless · base URL: http://localhost:3001

### `e2e/auth.spec.ts` — 14 tests

| # | Test | Result |
|---|---|---|
| 1 | login page renders email and password fields | ✅ |
| 2 | invalid credentials shows error message | ✅ |
| 3 | login page has link to register | ✅ |
| 4 | staff can log in and see staff dashboard | ✅ |
| 5 | staff dashboard has Open Agent button | ✅ |
| 6 | staff dashboard has View Results button | ✅ |
| 7 | staff dashboard shows MCP Architecture section | ✅ |
| 8 | doctor can log in and see doctor dashboard | ✅ |
| 9 | patient can log in and see patient dashboard | ✅ |
| 10 | patient dashboard shows My Appointments section | ✅ |
| 11 | patient dashboard shows My Appointments heading | ✅ |
| 12 | logout redirects to login page | ✅ |
| 13 | unauthenticated user is redirected from /staff to /login | ✅ |
| 14 | unauthenticated user is redirected from /patient to /login | ✅ |

### `e2e/mcp_agent.spec.ts` — 8 tests

| # | Test | Result |
|---|---|---|
| 1 | staff dashboard shows MCP Agent card | ✅ |
| 2 | staff dashboard shows Lab Results card | ✅ |
| 3 | clicking Open Agent navigates to /mcp-agent | ✅ |
| 4 | MCP Agent page shows chat panel and tool trace panel | ✅ |
| 5 | MCP Agent page shows server status dots | ✅ |
| 6 | MCP Agent back button returns to staff dashboard | ✅ |
| 7 | suggestion chips are visible on MCP Agent page | ✅ |
| 8 | Lab Results page loads correctly | ✅ |

---

*One Eye Clinic v6 · Test run: 2026-12-27 · 133 / 133 passed · 0 failed*

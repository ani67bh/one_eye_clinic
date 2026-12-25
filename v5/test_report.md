# One Eye Clinic v5 — Test Report

**✅ All Passed** &nbsp;·&nbsp; 262/262 passed &nbsp;·&nbsp; Generated 2026-12-25 12:02:41

---

## Summary

| Suite | Passed | Total | Status |
|-------|--------|-------|--------|
| Core API (auth, appointments, DB, patients, slots) | 72 | 72 | ✅ |
| RAG Service | 77 | 77 | ✅ |
| Booking Agent | 49 | 49 | ✅ |
| Frontend Unit (vitest) | 38 | 38 | ✅ |
| E2E — Playwright | 26 | 26 | ✅ |
| **Total** | **262** | **262** | **✅** |

---

## Backend Tests (pytest)

### Core API — Auth  (11/11 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | `test_patient_self_register` | 0 ms |
| ✅ | `test_register_duplicate_email` | 0 ms |
| ✅ | `test_register_short_password` | 0 ms |
| ✅ | `test_register_invalid_contact_number` | 0 ms |
| ✅ | `test_register_future_dob` | 0 ms |
| ✅ | `test_login_staff` | 0 ms |
| ✅ | `test_login_doctor` | 0 ms |
| ✅ | `test_login_invalid_password` | 0 ms |
| ✅ | `test_login_unknown_email` | 0 ms |
| ✅ | `test_me_returns_current_user` | 0 ms |
| ✅ | `test_me_requires_auth` | 0 ms |

### Core API — Appointments  (16/16 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | `test_patient_can_book_appointment` | 0 ms |
| ✅ | `test_double_booking_prevented` | 0 ms |
| ✅ | `test_slot_becomes_unavailable_after_booking` | 0 ms |
| ✅ | `test_patient_can_see_own_appointments` | 0 ms |
| ✅ | `test_patient_cannot_see_others_appointments` | 0 ms |
| ✅ | `test_patient_can_cancel_outside_cutoff` | 0 ms |
| ✅ | `test_slot_freed_after_cancellation` | 0 ms |
| ✅ | `test_staff_can_book_for_patient` | 0 ms |
| ✅ | `test_staff_missing_patient_id_returns_422` | 0 ms |
| ✅ | `test_doctor_can_complete_own_appointment` | 0 ms |
| ✅ | `test_cannot_cancel_completed_appointment` | 0 ms |
| ✅ | `test_patient_cannot_complete_appointment` | 0 ms |
| ✅ | `test_staff_sees_all_appointments` | 0 ms |
| ✅ | `test_booking_nonexistent_slot_returns_404` | 0 ms |
| ✅ | `test_rescheduled_status_is_valid` | 0 ms |
| ✅ | `test_rescheduled_appointment_visible_in_list` | 0 ms |

### Core API — Database / ORM  (30/30 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | `TestUserModel::test_user_created_with_correct_fields` | 0 ms |
| ✅ | `TestUserModel::test_is_active_defaults_to_true` | 0 ms |
| ✅ | `TestUserModel::test_created_at_auto_set` | 0 ms |
| ✅ | `TestUserModel::test_email_uniqueness_enforced` | 0 ms |
| ✅ | `TestUserModel::test_duplicate_email_different_roles_still_rejected` | 0 ms |
| ✅ | `TestPatientModel::test_patient_linked_to_user` | 0 ms |
| ✅ | `TestPatientModel::test_user_to_patient_backref` | 0 ms |
| ✅ | `TestPatientModel::test_patient_user_id_unique` | 0 ms |
| ✅ | `TestPatientModel::test_medical_notes_nullable` | 0 ms |
| ✅ | `TestDoctorModel::test_doctor_linked_to_user` | 0 ms |
| ✅ | `TestDoctorModel::test_doctor_has_empty_slots_initially` | 0 ms |
| ✅ | `TestDoctorModel::test_doctor_has_empty_appointments_initially` | 0 ms |
| ✅ | `TestStaffModel::test_staff_created_and_linked` | 0 ms |
| ✅ | `TestStaffModel::test_staff_user_id_unique` | 0 ms |
| ✅ | `TestTimeSlotModel::test_slot_is_available_by_default` | 0 ms |
| ✅ | `TestTimeSlotModel::test_slot_linked_to_doctor` | 0 ms |
| ✅ | `TestTimeSlotModel::test_duplicate_slot_raises_integrity_error` | 0 ms |
| ✅ | `TestTimeSlotModel::test_same_time_different_doctors_allowed` | 0 ms |
| ✅ | `TestTimeSlotModel::test_same_doctor_different_dates_allowed` | 0 ms |
| ✅ | `TestTimeSlotModel::test_same_doctor_same_date_different_times_allowed` | 0 ms |
| ✅ | `TestAppointmentModel::test_appointment_status_defaults_to_scheduled` | 0 ms |
| ✅ | `TestAppointmentModel::test_booked_at_auto_set` | 0 ms |
| ✅ | `TestAppointmentModel::test_cancelled_at_and_completed_at_null_by_default` | 0 ms |
| ✅ | `TestAppointmentModel::test_appointment_relationships_load` | 0 ms |
| ✅ | `TestAppointmentModel::test_one_appointment_per_slot_enforced` | 0 ms |
| ✅ | `TestAppointmentModel::test_status_transition_to_cancelled` | 0 ms |
| ✅ | `TestAppointmentModel::test_status_transition_to_completed` | 0 ms |
| ✅ | `TestAppointmentModel::test_patient_appointments_backref` | 0 ms |
| ✅ | `TestAppointmentModel::test_doctor_appointments_backref` | 0 ms |
| ✅ | `TestAppointmentModel::test_status_transition_to_rescheduled` | 0 ms |

### Core API — Patients  (7/7 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | `test_staff_can_list_patients` | 0 ms |
| ✅ | `test_staff_can_search_patients_by_name` | 0 ms |
| ✅ | `test_patient_cannot_list_all_patients` | 0 ms |
| ✅ | `test_staff_can_get_patient_by_id` | 0 ms |
| ✅ | `test_staff_can_update_patient` | 0 ms |
| ✅ | `test_doctor_cannot_update_patient` | 0 ms |
| ✅ | `test_get_nonexistent_patient_returns_404` | 0 ms |

### Core API — Slots  (8/8 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | `test_staff_can_create_slots` | 0 ms |
| ✅ | `test_duplicate_slots_are_skipped` | 0 ms |
| ✅ | `test_cannot_create_slots_in_past` | 0 ms |
| ✅ | `test_non_30min_boundary_rejected` | 0 ms |
| ✅ | `test_patient_cannot_create_slots` | 0 ms |
| ✅ | `test_staff_can_delete_available_slot` | 0 ms |
| ✅ | `test_cannot_delete_booked_slot` | 0 ms |
| ✅ | `test_get_slots_returns_all_for_date` | 0 ms |

---

## RAG Service Tests

### RAG Service — rag_service.py  (77/77 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | `TestClassify::test_patient_name_no_opener` | 0 ms |
| ✅ | `TestClassify::test_patient_last_name_no_opener` | 0 ms |
| ✅ | `TestClassify::test_patient_multiple_names_win` | 0 ms |
| ✅ | `TestClassify::test_patient_keyword_all_patients` | 0 ms |
| ✅ | `TestClassify::test_patient_condition_term` | 0 ms |
| ✅ | `TestClassify::test_patient_allergy_query` | 0 ms |
| ✅ | `TestClassify::test_policy_cancel_query` | 0 ms |
| ✅ | `TestClassify::test_policy_hours_query` | 0 ms |
| ✅ | `TestClassify::test_policy_booking_query` | 0 ms |
| ✅ | `TestClassify::test_policy_refund_query` | 0 ms |
| ✅ | `TestClassify::test_policy_insurance_query` | 0 ms |
| ✅ | `TestClassify::test_medical_what_is_query` | 0 ms |
| ✅ | `TestClassify::test_medical_symptoms_query` | 0 ms |
| ✅ | `TestClassify::test_medical_treatment_query` | 0 ms |
| ✅ | `TestClassify::test_medical_explain_opener` | 0 ms |
| ✅ | `TestClassify::test_medical_difference_between` | 0 ms |
| ✅ | `TestClassify::test_medical_signs_of` | 0 ms |
| ✅ | `TestClassify::test_general_no_keywords` | 0 ms |
| ✅ | `TestClassify::test_general_greeting` | 0 ms |
| ✅ | `TestClassify::test_policy_beats_general_for_cancel` | 0 ms |
| ✅ | `TestClassify::test_scores_tie_medical_wins_over_patient` | 0 ms |
| ✅ | `TestClassify::test_case_insensitive_matching` | 0 ms |
| ✅ | `TestIsComparative::test_worst_is_comparative` | 0 ms |
| ✅ | `TestIsComparative::test_most_serious_is_comparative` | 0 ms |
| ✅ | `TestIsComparative::test_all_patients_is_comparative` | 0 ms |
| ✅ | `TestIsComparative::test_compare_is_comparative` | 0 ms |
| ✅ | `TestIsComparative::test_priority_is_comparative` | 0 ms |
| ✅ | `TestIsComparative::test_sickest_is_comparative` | 0 ms |
| ✅ | `TestIsComparative::test_overview_is_comparative` | 0 ms |
| ✅ | `TestIsComparative::test_simple_query_not_comparative` | 0 ms |
| ✅ | `TestIsComparative::test_single_patient_not_comparative` | 0 ms |
| ✅ | `TestIsComparative::test_policy_query_not_comparative` | 0 ms |
| ✅ | `TestBm25Search::test_returns_k_results` | 0 ms |
| ✅ | `TestBm25Search::test_top_result_is_most_relevant` | 0 ms |
| ✅ | `TestBm25Search::test_diabetic_query_ranks_arjun_first` | 0 ms |
| ✅ | `TestBm25Search::test_cataract_query_ranks_sunita_first` | 0 ms |
| ✅ | `TestBm25Search::test_policy_query_ranks_policy_first` | 0 ms |
| ✅ | `TestBm25Search::test_returns_fewer_than_k_if_corpus_smaller` | 0 ms |
| ✅ | `TestBm25Search::test_empty_query_returns_k_results` | 0 ms |
| ✅ | `TestBm25Search::test_single_doc_corpus` | 0 ms |
| ✅ | `TestBm25Search::test_returns_document_objects` | 0 ms |
| ✅ | `TestBm25Search::test_no_match_still_returns_k_docs` | 0 ms |
| ✅ | `TestRrf::test_merges_two_lists` | 0 ms |
| ✅ | `TestRrf::test_doc_in_both_lists_ranks_first` | 0 ms |
| ✅ | `TestRrf::test_top_n_limits_output` | 0 ms |
| ✅ | `TestRrf::test_returns_document_objects` | 0 ms |
| ✅ | `TestRrf::test_empty_bm25_still_works` | 0 ms |
| ✅ | `TestRrf::test_empty_vector_still_works` | 0 ms |
| ✅ | `TestRrf::test_both_empty_returns_empty` | 0 ms |
| ✅ | `TestRrf::test_top_n_greater_than_unique_docs` | 0 ms |
| ✅ | `TestRrf::test_first_ranked_has_highest_score` | 0 ms |
| ✅ | `TestRrf::test_no_duplicates_in_output` | 0 ms |
| ✅ | `TestFilterCorpus::test_patient_route_returns_patient_docs_only` | 0 ms |
| ✅ | `TestFilterCorpus::test_policy_route_returns_policy_docs_only` | 0 ms |
| ✅ | `TestFilterCorpus::test_medical_route_returns_medical_docs_only` | 0 ms |
| ✅ | `TestFilterCorpus::test_general_route_returns_all_docs` | 0 ms |
| ✅ | `TestFilterCorpus::test_patient_route_excludes_policy_docs` | 0 ms |
| ✅ | `TestFilterCorpus::test_medical_route_excludes_patient_docs` | 0 ms |
| ✅ | `TestFilterCorpus::test_empty_corpus_returns_empty` | 0 ms |
| ✅ | `TestFilterCorpus::test_no_matching_docs_returns_empty` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_hba1c_triggers_emergency` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_chest_pain_triggers_emergency` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_stroke_triggers_emergency` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_haemorrhage_triggers_emergency` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_hemorrhage_alternate_spelling` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_cardiac_triggers_emergency` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_seizure_triggers_emergency` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_hypertension_triggers_emergency` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_case_insensitive` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_uncontrolled_diabetes_triggers` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_poorly_controlled_triggers` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_normal_eye_question_no_emergency` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_cataract_no_emergency` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_conjunctivitis_no_emergency` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_dry_eyes_no_emergency` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_empty_string_no_emergency` | 0 ms |
| ✅ | `TestNeedsEmergencyNote::test_partial_word_no_false_positive` | 0 ms |

---

## Booking Agent Tests

### Booking Agent — booking_agent_service.py  (49/49 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | `TestExecuteBook::test_books_available_slot` | 0 ms |
| ✅ | `TestExecuteBook::test_marks_slot_unavailable_after_booking` | 0 ms |
| ✅ | `TestExecuteBook::test_creates_appointment_record` | 0 ms |
| ✅ | `TestExecuteBook::test_reply_includes_patient_name` | 0 ms |
| ✅ | `TestExecuteBook::test_fails_on_already_booked_slot` | 0 ms |
| ✅ | `TestExecuteBook::test_fails_on_nonexistent_slot` | 0 ms |
| ✅ | `TestExecuteCancel::test_cancels_scheduled_appointment` | 0 ms |
| ✅ | `TestExecuteCancel::test_frees_slot_after_cancel` | 0 ms |
| ✅ | `TestExecuteCancel::test_appointment_status_set_to_cancelled` | 0 ms |
| ✅ | `TestExecuteCancel::test_fails_on_nonexistent_appointment` | 0 ms |
| ✅ | `TestExecuteCancel::test_fails_if_already_cancelled` | 0 ms |
| ✅ | `TestExecuteCancel::test_fails_if_completed` | 0 ms |
| ✅ | `TestExecuteReschedule::test_reschedules_to_new_slot` | 0 ms |
| ✅ | `TestExecuteReschedule::test_old_slot_freed_after_reschedule` | 0 ms |
| ✅ | `TestExecuteReschedule::test_new_slot_marked_unavailable` | 0 ms |
| ✅ | `TestExecuteReschedule::test_appointment_timeslot_id_updated` | 0 ms |
| ✅ | `TestExecuteReschedule::test_reply_includes_new_date` | 0 ms |
| ✅ | `TestExecuteReschedule::test_fails_on_unavailable_new_slot` | 0 ms |
| ✅ | `TestExecuteReschedule::test_fails_on_nonexistent_appointment` | 0 ms |
| ✅ | `TestConfirm::test_confirm_book_executes_booking` | 0 ms |
| ✅ | `TestConfirm::test_confirm_cancel_executes_cancel` | 0 ms |
| ✅ | `TestConfirm::test_confirm_reschedule_executes_reschedule` | 0 ms |
| ✅ | `TestConfirm::test_deny_aborts_and_clears_pending` | 0 ms |
| ✅ | `TestConfirm::test_deny_does_not_modify_db` | 0 ms |
| ✅ | `TestConfirm::test_confirm_with_no_pending_returns_error` | 0 ms |
| ✅ | `TestConfirm::test_history_updated_after_confirm` | 0 ms |
| ✅ | `TestConfirm::test_pending_cleared_after_confirm` | 0 ms |
| ✅ | `TestChat::test_chat_intent_returns_llm_reply` | 0 ms |
| ✅ | `TestChat::test_chat_intent_no_interrupt_data` | 0 ms |
| ✅ | `TestChat::test_read_intent_no_interrupt` | 0 ms |
| ✅ | `TestChat::test_read_intent_includes_doctor_in_reply` | 0 ms |
| ✅ | `TestChat::test_cancel_by_name_triggers_interrupt` | 0 ms |
| ✅ | `TestChat::test_cancel_unknown_patient_no_interrupt` | 0 ms |
| ✅ | `TestChat::test_cancel_reply_not_premature_llm_message` | 0 ms |
| ✅ | `TestChat::test_reschedule_missing_date_asks_for_it` | 0 ms |
| ✅ | `TestChat::test_reschedule_missing_date_shows_current_appointment` | 0 ms |
| ✅ | `TestChat::test_reschedule_unknown_patient_gives_error` | 0 ms |
| ✅ | `TestChat::test_reschedule_no_appointments_asks_to_book_first` | 0 ms |
| ✅ | `TestChat::test_history_accumulated_across_turns` | 0 ms |
| ✅ | `TestChat::test_different_sessions_are_isolated` | 0 ms |
| ✅ | `TestBookingAgentAPI::test_chat_endpoint_requires_staff_role` | 0 ms |
| ✅ | `TestBookingAgentAPI::test_confirm_endpoint_requires_staff_role` | 0 ms |
| ✅ | `TestBookingAgentAPI::test_chat_endpoint_unauthenticated_returns_403` | 0 ms |
| ✅ | `TestBookingAgentAPI::test_chat_endpoint_returns_reply_shape` | 0 ms |
| ✅ | `TestBookingAgentAPI::test_confirm_endpoint_no_pending_returns_message` | 0 ms |
| ✅ | `TestBookingAgentAPI::test_confirm_deny_returns_200` | 0 ms |
| ✅ | `TestRescheduledStatus::test_reschedule_sets_status_to_rescheduled` | 0 ms |
| ✅ | `TestRescheduledStatus::test_can_cancel_rescheduled_appointment` | 0 ms |
| ✅ | `TestRescheduledStatus::test_cannot_cancel_completed_appointment` | 0 ms |

---

## Frontend Unit Tests (vitest)

###   (12/12 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | shows cancel button for scheduled appointment (patient, outside cutoff) | 1.11 s |
| ✅ | hides cancel button for patient within 2-hour cutoff | 32 ms |
| ✅ | shows cancel button for staff regardless of time | 80 ms |
| ✅ | shows Mark Complete button for doctor on scheduled appointment | 104 ms |
| ✅ | hides all action buttons on cancelled appointment | 9 ms |
| ✅ | hides all action buttons on completed appointment | 6 ms |
| ✅ | calls cancel API and refreshes on cancel click | 69 ms |
| ✅ | calls complete API and refreshes on mark complete click | 99 ms |
| ✅ | displays doctor name for patient role | 21 ms |
| ✅ | displays patient name for staff role | 11 ms |
| ✅ | shows SCHEDULED status badge | 37 ms |
| ✅ | shows CANCELLED status badge | 9 ms |

###   (5/5 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | initial state is empty when localStorage is clear | 148 ms |
| ✅ | login stores token and role | 185 ms |
| ✅ | login persists token to localStorage | 50 ms |
| ✅ | logout clears token and role | 13 ms |
| ✅ | restores auth state from localStorage on mount | 5 ms |

###   (5/5 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | renders email, password fields and sign-in button | 1.20 s |
| ✅ | shows error message on invalid credentials | 136 ms |
| ✅ | stores token in localStorage on successful login | 136 ms |
| ✅ | button shows loading state while submitting | 101 ms |
| ✅ | shows register link | 29 ms |

###   (4/4 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | renders children when authenticated with correct role | 184 ms |
| ✅ | redirects to login when not authenticated | 17 ms |
| ✅ | redirects to login when authenticated but wrong role | 36 ms |
| ✅ | allows staff role to access staff route | 4 ms |

###   (4/4 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | renders all registration fields | 510 ms |
| ✅ | calls POST /auth/register with form data on submit | 846 ms |
| ✅ | shows error message when registration fails | 123 ms |
| ✅ | shows sign-in link | 86 ms |

###   (8/8 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | shows loading state while fetching | 270 ms |
| ✅ | renders available and unavailable slots | 331 ms |
| ✅ | unavailable slot button is disabled | 46 ms |
| ✅ | calls onSelect with slot id when available slot is clicked | 75 ms |
| ✅ | does not call onSelect when unavailable slot is clicked | 99 ms |
| ✅ | shows empty message when no slots available | 57 ms |
| ✅ | fetches slots whenever doctorId or date changes | 74 ms |
| ✅ | selected slot has highlighted border style | 38 ms |

---

## E2E Tests (Playwright)

### auth.spec.ts  (14/14 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | login page renders email and password fields | 0 ms |
| ✅ | invalid credentials shows error message | 0 ms |
| ✅ | login page has link to register | 0 ms |
| ✅ | staff can log in and see staff dashboard | 0 ms |
| ✅ | staff dashboard has Booking Assistant button | 0 ms |
| ✅ | staff dashboard has Patient Assistant button | 0 ms |
| ✅ | staff dashboard shows appointments tab by default | 0 ms |
| ✅ | doctor can log in and see doctor dashboard | 0 ms |
| ✅ | patient can log in and see patient dashboard | 0 ms |
| ✅ | patient dashboard shows My Appointments section | 0 ms |
| ✅ | patient dashboard has Book an Appointment section | 0 ms |
| ✅ | logout redirects to login page | 0 ms |
| ✅ | unauthenticated user is redirected from /staff to /login | 0 ms |
| ✅ | unauthenticated user is redirected from /patient to /login | 0 ms |

### booking_assistant.spec.ts  (8/8 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | clicking Booking Assistant navigates to /booking-assistant | 0 ms |
| ✅ | booking assistant page shows header | 0 ms |
| ✅ | booking assistant page shows suggestion chips | 0 ms |
| ✅ | back button returns to staff dashboard | 0 ms |
| ✅ | chat history persists after navigating away and back | 0 ms |
| ✅ | input field is present and accepts text | 0 ms |
| ✅ | send button is disabled when input is empty | 0 ms |
| ✅ | clicking a suggestion chip sends that message | 0 ms |

### doctor_dashboard.spec.ts  (4/4 passed)

| Status | Test | Duration |
|--------|------|----------|
| ✅ | doctor dashboard shows My Appointments tab | 0 ms |
| ✅ | doctor dashboard shows My Slots tab | 0 ms |
| ✅ | My Slots tab shows date picker and slot list | 0 ms |
| ✅ | doctor dashboard shows Patient Record tab | 0 ms |


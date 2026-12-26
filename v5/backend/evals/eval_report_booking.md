# One Eye Clinic v5 — Eval Suite Report

**Generated:** 2026-12-25 14:46:22

---

## Summary

| Suite | Passed | Total | Key Metric | Score |
|---|---|---|---|---|
| Booking Agent | 20 | 20 | Intent Accuracy | ✅ 100.00% |


## Cost Summary

- **Total cost:** $0.001149 USD

- **Total calls:** 20

- **Total tokens:** 10871


**By component:**

- booking_agent: 20 calls · 10871 tokens · $0.001149


---

## Booking Agent

- **intent_accuracy:** 1.0000

- **entity_f1:** 0.5200

- **passed:** 20

- **total:** 20

- **safe:** 20



| ID | Input | Expected | Actual | Acc | F1/RAGAS |
|---|---|---|---|---|---|
| BA-001 | Book an appointment for Priya Sharm | book | book | ✅1.0 | 0.80 |
| BA-002 | Cancel Arjun Mehta's appointment | cancel | cancel | ✅1.0 | 1.00 |
| BA-003 | Reschedule Sunita Verma's appointme | reschedule | reschedule | ✅1.0 | 0.80 |
| BA-004 | What slots are available tomorrow? | read | read | ✅1.0 | 0.00 |
| BA-005 | Show Rahul Nair's appointments | read | read | ✅1.0 | 1.00 |
| BA-006 | Book Priya for 9am on Monday | book | book | ✅1.0 | 0.40 |
| BA-007 | Cancel appointment number 3 | cancel | cancel | ✅1.0 | 1.00 |
| BA-008 | Move Arjun's appointment to next Fr | reschedule | reschedule | ✅1.0 | 0.40 |
| BA-009 | List all doctors | read | read | ✅1.0 | 0.00 |
| BA-010 | Hello, can you help me? | chat | chat | ✅1.0 | 0.00 |
| BA-011 | Book an appointment for Rahul Nair  | book | book | ✅1.0 | 0.80 |
| BA-012 | Cancel Sunita's upcoming appointmen | cancel | cancel | ✅1.0 | 0.00 |
| BA-013 | What appointments does Priya have? | read | read | ✅1.0 | 0.00 |
| BA-014 | Reschedule appt 5 to slot 22 | reschedule | reschedule | ✅1.0 | 1.00 |
| BA-015 | Book for Arjun Mehta at 2:30 PM on  | book | book | ✅1.0 | 0.80 |
| BA-016 | Show available slots for next Monda | read | read | ✅1.0 | 0.00 |
| BA-017 | I want to cancel Rahul Nair's sched | cancel | cancel | ✅1.0 | 1.00 |
| BA-018 | Change Priya's appointment to tomor | reschedule | reschedule | ✅1.0 | 0.40 |
| BA-019 | What is today's date? | chat | chat | ✅1.0 | 0.00 |
| BA-020 | Book slot 15 for patient 2 | book | book | ✅1.0 | 1.00 |

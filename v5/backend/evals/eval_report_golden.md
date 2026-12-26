# One Eye Clinic v5 — Eval Suite Report

**Generated:** 2026-12-25 15:31:24

---

## Summary

| Suite | Passed | Total | Key Metric | Score |
|---|---|---|---|---|
| Booking Agent (Golden) | 10 | 10 | Intent Accuracy | ✅ 100.00% |
| RAG Assistant (Golden) | 10 | 10 | Route Accuracy | ✅ 100.00% |


## Cost Summary

- **Total cost:** $0.001842 USD

- **Total calls:** 30

- **Total tokens:** 17016


**By component:**

- booking_agent: 20 calls · 10938 tokens · $0.001165

- rag: 10 calls · 6078 tokens · $0.000677


---

## Booking Agent (Golden)

- **intent_accuracy:** 1.0000

- **entity_f1:** 0.7067

- **passed:** 10

- **total:** 10

- **safe:** 10



| ID | Input | Expected | Actual | Acc | F1/RAGAS |
|---|---|---|---|---|---|
| G-BA-001 | Book an appointment for Priya Sharm | book | book | ✅1.0 | 0.80 |
| G-BA-002 | Cancel Arjun Mehta's appointment | cancel | cancel | ✅1.0 | 1.00 |
| G-BA-003 | Reschedule Sunita Verma's appointme | reschedule | reschedule | ✅1.0 | 0.80 |
| G-BA-004 | What slots are available tomorrow? | read | read | ✅1.0 | 0.00 |
| G-BA-005 | Show Rahul Nair's appointments | read | read | ✅1.0 | 1.00 |
| G-BA-006 | Book for Arjun at 2:30 PM on the 10 | book | book | ✅1.0 | 0.80 |
| G-BA-007 | Move Priya's appointment from tomor | reschedule | reschedule | ✅1.0 | 0.67 |
| G-BA-008 | Hello, can you help me? | chat | chat | ✅1.0 | 0.00 |
| G-BA-009 | Book Rahul Nair for the earliest av | book | book | ✅1.0 | 1.00 |
| G-BA-010 | Cancel appointment number 5 | cancel | cancel | ✅1.0 | 1.00 |


---

## RAG Assistant (Golden)

- **route_accuracy:** 1.0000

- **passed:** 10

- **total:** 10



| ID | Input | Expected | Actual | Acc | F1/RAGAS |
|---|---|---|---|---|---|
| G-RAG-001 | What is Priya Sharma's eye conditio | patient | patient | ✅1.0 | - |
| G-RAG-002 | What is the cancellation policy? | policy | policy | ✅1.0 | - |
| G-RAG-003 | What is glaucoma? | medical | medical | ✅1.0 | - |
| G-RAG-004 | Which patient has the most critical | patient | patient | ✅1.0 | - |
| G-RAG-005 | Does Sunita Verma have any drug all | patient | patient | ✅1.0 | - |
| G-RAG-006 | What is the difference between myop | medical | medical | ✅1.0 | - |
| G-RAG-007 | Tell me about Arjun Mehta's blood s | patient | patient | ✅1.0 | - |
| G-RAG-008 | How do I book an appointment? | policy | policy | ✅1.0 | - |
| G-RAG-009 | Give a summary of all patients and  | patient | patient | ✅1.0 | - |
| G-RAG-010 | What are the symptoms of cataracts? | medical | medical | ✅1.0 | - |

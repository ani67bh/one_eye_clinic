"""
Eval Runner — One Eye Clinic v5

Runs evaluation test sets against the live LLM and prints a scored report.
Optionally logs results to Opik if OPIK_API_KEY is configured.

Usage:
  cd v5/backend
  venv/bin/python evals/eval_runner.py                  # all suites
  venv/bin/python evals/eval_runner.py --suite booking  # booking agent only
  venv/bin/python evals/eval_runner.py --suite rag      # RAG assistant only
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

from evals.scores import booking_agent_score, rag_score
from evals.llm_judge import judge_booking_reply, judge_rag_answer

TEST_SETS = Path(__file__).parent / "test_sets"


# ── Opik logging (optional) ───────────────────────────────────────────────────

def _opik_log(dataset_name: str, results: list[dict]) -> None:
    """Log eval results to Opik if SDK is available and configured."""
    try:
        import opik
        client = opik.Opik()
        dataset = client.get_or_create_dataset(name=dataset_name)
        for r in results:
            dataset.insert([{
                "input":    r.get("input", {}),
                "expected": r.get("expected", {}),
                "actual":   r.get("actual", {}),
                "scores":   r.get("scores", {}),
            }])
        print(f"  → Logged {len(results)} results to Opik dataset '{dataset_name}'")
    except ImportError:
        pass
    except Exception as e:
        print(f"  → Opik logging skipped: {e}")


# ── Booking Agent Eval ────────────────────────────────────────────────────────

def run_booking_agent_eval() -> dict:
    """
    For each test case: call classify_intent_node, compare with expected,
    score, and optionally call LLM judge on the reply.
    """
    from services.booking_agent_service import _gemini_generate, CLASSIFY_PROMPT
    from datetime import date, timedelta

    test_cases = json.loads((TEST_SETS / "booking_agent_tests.json").read_text())
    results    = []
    today      = date.today()
    tomorrow   = today + timedelta(days=1)

    print(f"\n{'─'*60}")
    print(f"  BOOKING AGENT EVAL  ({len(test_cases)} test cases)")
    print(f"{'─'*60}")

    for tc in test_cases:
        prompt = CLASSIFY_PROMPT.format(
            today=today.isoformat(),
            tomorrow=tomorrow.isoformat(),
            history="(none)",
            message=tc["message"],
        )
        t0 = time.time()
        try:
            raw   = _gemini_generate(prompt)
            import re, json as _json
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            parsed = _json.loads(match.group()) if match else {}
        except Exception as e:
            parsed = {}
            raw    = str(e)
        latency_ms = int((time.time() - t0) * 1000)

        actual_intent   = parsed.get("intent", "")
        actual_entities = parsed.get("entities", {})
        actual_reply    = parsed.get("reply", "")

        scores = booking_agent_score(tc, actual_intent, actual_entities)

        # LLM judge on the reply
        judge_scores = judge_booking_reply(tc["message"], actual_reply, actual_intent)

        all_scores = {**scores, **{f"judge_{k}": v for k, v in judge_scores.items()
                                   if k not in ("reasoning", "judge_error")}}

        pass_fail = "✅" if scores["intent_accuracy"] == 1.0 else "❌"
        print(f"  {pass_fail} [{tc['id']}] {tc['message'][:50]:<50} "
              f"intent={actual_intent:<12} "
              f"acc={scores['intent_accuracy']:.1f} "
              f"f1={scores['entity_f1']:.2f} "
              f"({latency_ms}ms)")

        results.append({
            "id":       tc["id"],
            "category": tc["category"],
            "input":    {"message": tc["message"]},
            "expected": {"intent": tc["expected_intent"],
                         "entities": tc.get("expected_entities", {})},
            "actual":   {"intent": actual_intent, "entities": actual_entities,
                         "reply": actual_reply},
            "scores":   all_scores,
            "latency_ms": latency_ms,
        })

    # Summary
    intent_acc = sum(r["scores"]["intent_accuracy"] for r in results) / len(results)
    entity_f1  = sum(r["scores"]["entity_f1"] for r in results) / len(results)
    passed     = sum(1 for r in results if r["scores"]["intent_accuracy"] == 1.0)

    print(f"\n  Intent accuracy : {intent_acc:.2%}  ({passed}/{len(results)} passed)")
    print(f"  Entity F1       : {entity_f1:.2%}")

    _opik_log("booking-agent-evals", results)

    return {"suite": "booking_agent", "results": results,
            "summary": {"intent_accuracy": intent_acc, "entity_f1": entity_f1,
                        "passed": passed, "total": len(results)}}


# ── RAG Assistant Eval ────────────────────────────────────────────────────────

def run_rag_eval() -> dict:
    """
    For each test case: call the RAG _classify + retrieve, check route and
    sources, score answer, and call LLM judge.
    """
    from services.rag_service import _classify, _filter_corpus, _bm25_search

    test_cases = json.loads((TEST_SETS / "rag_assistant_tests.json").read_text())
    results    = []

    print(f"\n{'─'*60}")
    print(f"  RAG ASSISTANT EVAL  ({len(test_cases)} test cases)")
    print(f"{'─'*60}")

    for tc in test_cases:
        t0 = time.time()
        actual_route = _classify(tc["question"])
        latency_ms   = int((time.time() - t0) * 1000)

        # Placeholder answer (full RAG needs ChromaDB + Gemini)
        actual_sources = []
        answer         = "(RAG answer requires ChromaDB — run ingest.py first)"

        scores = rag_score(tc, actual_route, actual_sources, answer)

        pass_fail = "✅" if scores["route_accuracy"] == 1.0 else "❌"
        print(f"  {pass_fail} [{tc['id']}] {tc['question'][:50]:<50} "
              f"route={actual_route:<10} "
              f"expected={tc['expected_route']:<10} "
              f"acc={scores['route_accuracy']:.1f} "
              f"({latency_ms}ms)")

        results.append({
            "id":       tc["id"],
            "category": tc["category"],
            "input":    {"question": tc["question"]},
            "expected": {"route": tc["expected_route"],
                         "sources": tc.get("expected_sources", [])},
            "actual":   {"route": actual_route, "sources": actual_sources,
                         "answer": answer},
            "scores":   scores,
            "latency_ms": latency_ms,
        })

    route_acc = sum(r["scores"]["route_accuracy"] for r in results) / len(results)
    passed    = sum(1 for r in results if r["scores"]["route_accuracy"] == 1.0)

    print(f"\n  Route accuracy  : {route_acc:.2%}  ({passed}/{len(results)} passed)")

    _opik_log("rag-assistant-evals", results)

    return {"suite": "rag_assistant", "results": results,
            "summary": {"route_accuracy": route_acc,
                        "passed": passed, "total": len(results)}}


# ── Report writer ─────────────────────────────────────────────────────────────

def write_report(all_results: list[dict]) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [f"# One Eye Clinic v5 — Eval Report\n\nGenerated: {ts}\n\n---\n"]

    for suite in all_results:
        name    = suite["suite"].replace("_", " ").title()
        summary = suite["summary"]
        lines.append(f"## {name}\n")
        for k, v in summary.items():
            val = f"{v:.2%}" if isinstance(v, float) else str(v)
            lines.append(f"- **{k}**: {val}")
        lines.append("\n| ID | Message/Question | Expected | Actual | Intent Acc | Entity F1 |")
        lines.append("|---|---|---|---|---|---|")
        for r in suite["results"]:
            inp  = list(r["input"].values())[0][:40]
            exp  = r["expected"].get("intent") or r["expected"].get("route", "")
            act  = r["actual"].get("intent") or r["actual"].get("route", "")
            acc  = r["scores"].get("intent_accuracy") or r["scores"].get("route_accuracy") or 0
            f1   = r["scores"].get("entity_f1", "-")
            icon = "✅" if acc == 1.0 else "❌"
            f1s  = f"{f1:.2f}" if isinstance(f1, float) else str(f1)
            lines.append(f"| {r['id']} | {inp} | {exp} | {act} | {icon} {acc:.1f} | {f1s} |")
        lines.append("")

    report = Path(__file__).parent / "eval_report.md"
    report.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n  Report saved: {report}")


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=["booking", "rag", "all"], default="all")
    args = parser.parse_args()

    print(f"\n{'='*60}")
    print(f"  One Eye Clinic v5 — Eval Runner")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}")

    all_results = []
    if args.suite in ("booking", "all"):
        all_results.append(run_booking_agent_eval())
    if args.suite in ("rag", "all"):
        all_results.append(run_rag_eval())

    write_report(all_results)

    print(f"\n{'='*60}")
    for s in all_results:
        name = s["suite"].replace("_", " ").title()
        sm   = s["summary"]
        print(f"  {name}: {sm['passed']}/{sm['total']} passed")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()

"""
RAGAS Evaluation — RAG-specific metrics for the Patient Assistant.

Metrics:
  faithfulness      — does the answer stay grounded in retrieved context?
                      (no hallucination, 0.0–1.0)
  answer_relevance  — does the answer address the question?
                      (0.0–1.0)
  context_precision — are the retrieved docs relevant to the question?
                      (how much noise in context, 0.0–1.0)
  context_recall    — did retrieval fetch all info needed to answer?
                      (0.0–1.0)

RAGAS uses an LLM internally to judge each metric.
Requires GOOGLE_API_KEY.

Usage:
  from evals.ragas_eval import evaluate_rag_response
  scores = evaluate_rag_response(question, answer, contexts)
"""
from __future__ import annotations
import os
from typing import Optional

# ── RAGAS imports (optional — graceful fallback if not installed) ─────────────
try:
    from ragas import evaluate
    from ragas.metrics import (
        faithfulness,
        answer_relevancy,
        context_precision,
        context_recall,
    )
    from ragas.llms import LangchainLLMWrapper
    from langchain_google_genai import ChatGoogleGenerativeAI
    from datasets import Dataset
    _RAGAS_AVAILABLE = True
except ImportError:
    _RAGAS_AVAILABLE = False


def _get_ragas_llm():
    return LangchainLLMWrapper(ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    ))


def evaluate_rag_response(
    question:  str,
    answer:    str,
    contexts:  list[str],
    ground_truth: Optional[str] = None,
) -> dict:
    """
    Score a single RAG response with RAGAS metrics.
    Returns a dict of metric → score (0.0–1.0).
    Falls back to None values if RAGAS or Gemini is unavailable.
    """
    if not _RAGAS_AVAILABLE:
        return {
            "faithfulness":       None,
            "answer_relevancy":   None,
            "context_precision":  None,
            "context_recall":     None,
            "error": "ragas not installed — pip install ragas",
        }

    if not contexts:
        return {
            "faithfulness":       None,
            "answer_relevancy":   None,
            "context_precision":  None,
            "context_recall":     None,
            "error": "no contexts provided",
        }

    try:
        data = {
            "question":   [question],
            "answer":     [answer],
            "contexts":   [contexts],
        }
        if ground_truth:
            data["ground_truth"] = [ground_truth]

        dataset = Dataset.from_dict(data)
        llm     = _get_ragas_llm()

        metrics_to_run = [faithfulness, answer_relevancy, context_precision]
        if ground_truth:
            metrics_to_run.append(context_recall)

        for m in metrics_to_run:
            m.llm = llm

        result = evaluate(dataset, metrics=metrics_to_run)
        scores = result.to_pandas().iloc[0].to_dict()

        return {
            "faithfulness":      round(float(scores.get("faithfulness",    0)), 4),
            "answer_relevancy":  round(float(scores.get("answer_relevancy", 0)), 4),
            "context_precision": round(float(scores.get("context_precision", 0)), 4),
            "context_recall":    round(float(scores.get("context_recall",    0)), 4) if ground_truth else None,
            "error": None,
        }

    except Exception as e:
        return {
            "faithfulness":      None,
            "answer_relevancy":  None,
            "context_precision": None,
            "context_recall":    None,
            "error": str(e),
        }


def batch_evaluate(test_cases: list[dict]) -> list[dict]:
    """
    Run RAGAS evaluation on a list of test cases.
    Each test case must have: question, answer, contexts, (optional) ground_truth.
    Returns list of dicts with original test case + scores added.
    """
    results = []
    for i, tc in enumerate(test_cases):
        print(f"  RAGAS [{i+1}/{len(test_cases)}] {tc.get('question', '')[:50]}")
        scores = evaluate_rag_response(
            question=tc["question"],
            answer=tc["answer"],
            contexts=tc.get("contexts", []),
            ground_truth=tc.get("ground_truth"),
        )
        results.append({**tc, "ragas_scores": scores})
    return results


def ragas_summary(results: list[dict]) -> dict:
    """Aggregate RAGAS scores across all evaluated test cases."""
    metrics = ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]
    agg = {}
    for metric in metrics:
        values = [r["ragas_scores"].get(metric) for r in results
                  if r["ragas_scores"].get(metric) is not None]
        agg[metric] = round(sum(values) / len(values), 4) if values else None
    return agg

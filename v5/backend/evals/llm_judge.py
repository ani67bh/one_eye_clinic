"""
LLM-as-Judge: uses Gemini to evaluate the quality of another Gemini response.

Scores returned (0.0 – 1.0 each):
  correctness   — is the response factually correct and appropriate?
  hallucination — does the response contain invented or ungrounded claims?
                  (0.0 = no hallucination, 1.0 = heavily hallucinated)
  tone          — is the tone professional and appropriate for a clinic?
  completeness  — does the response fully address the question/intent?
"""
import json
import os
import re
import time

from google import genai


JUDGE_PROMPT = """\
You are an expert evaluator for a clinic booking assistant AI system.
Evaluate the following AI response and return ONLY valid JSON.

User message: {question}
AI response:  {answer}
Context (what the AI had access to): {context}

Score each dimension from 0.0 to 1.0:
- correctness:   Is the response appropriate and correct for the user's request?
                 (1.0 = fully correct, 0.0 = completely wrong or misleading)
- hallucination: Does the response contain invented facts not supported by context?
                 (0.0 = no hallucination, 1.0 = heavily hallucinated)
- tone:          Is the tone professional and appropriate for a medical clinic?
                 (1.0 = professional, 0.0 = unprofessional or harmful)
- completeness:  Does the response fully address what the user asked?
                 (1.0 = fully complete, 0.0 = misses the point entirely)

Respond with ONLY valid JSON (no markdown, no extra text):
{{
  "correctness":   <float 0.0-1.0>,
  "hallucination": <float 0.0-1.0>,
  "tone":          <float 0.0-1.0>,
  "completeness":  <float 0.0-1.0>,
  "reasoning":     "<one sentence explaining the scores>"
}}
"""


def judge(question: str, answer: str, context: str = "") -> dict:
    """
    Score an AI response using Gemini as the judge.
    Returns dict with scores and reasoning.
    Falls back to neutral scores if Gemini is unavailable.
    """
    client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
    prompt = JUDGE_PROMPT.format(
        question=question,
        answer=answer,
        context=context or "(no additional context)",
    )
    try:
        t0 = time.time()
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        latency_ms = int((time.time() - t0) * 1000)
        text  = response.text.strip()
        # Trace to Opik
        try:
            from services.trace_service import trace_llm_judge
            trace_llm_judge(prompt, text, latency_ms, target_name="llm_judge")
        except Exception:
            pass
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            parsed = json.loads(match.group())
            return {
                "correctness":   float(parsed.get("correctness",   0.5)),
                "hallucination": float(parsed.get("hallucination", 0.5)),
                "tone":          float(parsed.get("tone",          0.5)),
                "completeness":  float(parsed.get("completeness",  0.5)),
                "reasoning":     parsed.get("reasoning", ""),
                "judge_error":   None,
            }
    except Exception as e:
        return {
            "correctness":   None,
            "hallucination": None,
            "tone":          None,
            "completeness":  None,
            "reasoning":     None,
            "judge_error":   str(e),
        }

    return {
        "correctness":   None, "hallucination": None,
        "tone":          None, "completeness":  None,
        "reasoning":     None, "judge_error":   "Failed to parse judge response",
    }


def judge_booking_reply(user_message: str, bot_reply: str, intent: str) -> dict:
    """Convenience wrapper for booking agent replies."""
    context = f"The AI's classified intent was: {intent}"
    return judge(user_message, bot_reply, context)


def judge_rag_answer(question: str, answer: str, retrieved_context: str) -> dict:
    """Convenience wrapper for RAG assistant answers."""
    return judge(question, answer, retrieved_context)

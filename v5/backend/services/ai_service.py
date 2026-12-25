import json
import os
import re
import time as _time

from google import genai as google_genai
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI


def _trace(name: str, prompt: str, response: str, latency_ms: int) -> None:
    try:
        from services.trace_service import trace_llm_call
        from services import cost_service
        trace_llm_call(name, prompt, response, latency_ms,
                       metadata={"component": "ai_service", "label": name})
        cost_service.record("ai_service", "ai_session", name, prompt, response)
    except Exception:
        pass


def _llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
        temperature=0.7,
    )


def _text(result) -> str:
    """Extract plain string from LangChain response regardless of content format."""
    content = result.content
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [c.get("text", "") if isinstance(c, dict) else str(c) for c in content]
        return "".join(parts).strip()
    return str(content).strip()


def get_eye_fact() -> str:
    eye_fact_prompt = (
        "Share one interesting, clinically accurate eye health fact in 1-2 sentences. "
        "Be specific and educational. No bullet points, no headers, no disclaimers."
    )
    chain = ChatPromptTemplate.from_messages([("human", eye_fact_prompt)]) | _llm()
    t0 = _time.time()
    result = chain.invoke({})
    answer = _text(result)
    _trace("eye_fact", eye_fact_prompt, answer, int((_time.time() - t0) * 1000))
    return answer


def generate_visit_summary(
    patient_name: str,
    doctor_name: str,
    slot_date: str,
    start_time: str,
    medical_notes: str | None,
) -> str:
    notes = medical_notes or "No prior medical notes on file."
    summary_prompt_text = (
        "Write a brief clinical visit summary for an ophthalmology clinic appointment.\n\n"
        f"Patient: {patient_name}\nDoctor: Dr. {doctor_name}\n"
        f"Date: {slot_date}\nTime: {start_time}\nMedical Notes: {notes}\n\n"
        "Write a concise 2-3 paragraph clinical summary suitable for a clinic record. "
        "Cover: visit context, relevant points from the medical notes, and standard "
        "follow-up care recommendations. Keep it professional and factual. No disclaimers."
    )
    chain = ChatPromptTemplate.from_messages([("human", summary_prompt_text)]) | _llm()
    t0     = _time.time()
    result = chain.invoke({})
    answer = _text(result)
    _trace("visit_summary", summary_prompt_text, answer, int((_time.time() - t0) * 1000))
    return answer


def check_red_flags(patient_name: str, medical_notes: str | None) -> list[dict]:
    notes = medical_notes or "No medical notes available."
    client = google_genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
    prompt = (
        f"You are an ophthalmology clinical assistant reviewing patient notes for red flags.\n"
        f"Patient: {patient_name}\nNotes: {notes}\n\n"
        "Flag ANY of the following as red flags:\n"
        "- HIGH: vision-threatening conditions (e.g. diabetic retinopathy, retinal detachment, acute glaucoma, macular oedema)\n"
        "- HIGH: poorly controlled systemic disease affecting the eye (e.g. HbA1c > 8%, uncontrolled diabetes, hypertension)\n"
        "- HIGH: documented drug allergies relevant to treatment or surgery (e.g. penicillin, anaesthetics)\n"
        "- MEDIUM: surgery overdue or urgently recommended (e.g. cataract surgery needed within 3 months)\n"
        "- MEDIUM: progressive conditions requiring close monitoring (e.g. advancing myopia, glaucoma risk)\n"
        "- LOW: chronic conditions needing regular follow-up (e.g. dry eyes, mild refractive errors)\n\n"
        "Be thorough — flag everything clinically relevant, not just life-threatening issues.\n"
        'Return ONLY a JSON array: [{"issue":"...","severity":"low"|"medium"|"high"}]\n'
        "Empty array [] only if there is genuinely nothing to flag. No other text."
    )
    t0       = _time.time()
    response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
    text     = response.text.strip()
    _trace("red_flag_check", prompt, text, int((_time.time() - t0) * 1000))
    match = re.search(r"\[.*?\]", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            return []
    return []

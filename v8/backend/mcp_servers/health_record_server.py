"""
Health Record MCP Server — v8

Exposes health/medical operations as MCP tools:
  - get_test_types           (City Care Lab catalogue)
  - check_lab_availability   (City Care Lab)
  - order_test               (HiTL — returns pending confirmation)
  - get_lab_results          (City Care Lab)
  - red_flag_check           (ported from v2 — Gemini ophthalmology analysis)
  - generate_visit_summary   (ported from v2 — LangChain clinical summary)

order_test uses HiTL: returns a pending confirmation token.
Actual execution happens in mcp_agent_service.confirm().

Run standalone:  python mcp_servers/health_record_server.py
Consumed by:     services/mcp_agent_service.py via stdio transport
"""
import os, sys, json, random, re
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

from mcp.server.fastmcp import FastMCP
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from google import genai as google_genai

mcp = FastMCP("health-record")

_PENDING_PREFIX = "PENDING_CONFIRMATION:"

# ── Persistent storage ────────────────────────────────────────────────────────
_DATA_FILE = Path(__file__).parent.parent / "city_care_lab_data.json"


def _load_results() -> dict:
    if _DATA_FILE.exists():
        try:
            return json.loads(_DATA_FILE.read_text())
        except Exception:
            pass
    return {}


def _save_results(results: dict) -> None:
    _DATA_FILE.write_text(json.dumps(results, indent=2))


# ── Test catalogue ─────────────────────────────────────────────────────────────

TEST_CATALOGUE = {
    "HbA1c": {
        "description": "Glycated haemoglobin — diabetes monitoring",
        "turnaround": "24 hours",
        "cost": "₹450",
        "sample": "Blood",
    },
    "Blood Sugar (Fasting)": {
        "description": "Fasting blood glucose level",
        "turnaround": "2 hours",
        "cost": "₹120",
        "sample": "Blood",
    },
    "Eye Pressure (IOP)": {
        "description": "Intraocular pressure — glaucoma screening",
        "turnaround": "Same day",
        "cost": "₹300",
        "sample": "In-clinic",
    },
    "Visual Acuity": {
        "description": "Detailed visual acuity assessment",
        "turnaround": "Same day",
        "cost": "₹250",
        "sample": "In-clinic",
    },
    "Fundus Photography": {
        "description": "Retinal imaging — diabetic retinopathy screening",
        "turnaround": "Same day",
        "cost": "₹800",
        "sample": "In-clinic",
    },
    "CBC (Complete Blood Count)": {
        "description": "Full blood count panel",
        "turnaround": "4 hours",
        "cost": "₹350",
        "sample": "Blood",
    },
}

_SEED_RESULTS: dict[str, dict] = {
    "Priya Sharma|HbA1c":               {"value": "5.4%",  "status": "Normal", "reference": "<5.7%"},
    "Priya Sharma|Blood Sugar (Fasting)": {"value": "92 mg/dL", "status": "Normal", "reference": "70-99 mg/dL"},
    "Arjun Mehta|HbA1c":                {"value": "9.2%",  "status": "High ⚠️", "reference": "<5.7% (diabetic target <7%)"},
    "Arjun Mehta|Fundus Photography":   {"value": "Grade II diabetic retinopathy", "status": "Abnormal ⚠️", "reference": "No retinopathy"},
    "Sunita Verma|Eye Pressure (IOP)":  {"value": "18 mmHg", "status": "Normal", "reference": "10-21 mmHg"},
    "Rahul Nair|Visual Acuity":         {"value": "6/12 OD, 6/9 OS", "status": "Reduced OD", "reference": "6/6 both eyes"},
}

_RESULTS: dict[str, dict] = {**_SEED_RESULTS, **_load_results()}


# ── LLM helpers (ported from v2) ──────────────────────────────────────────────

def _llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
        temperature=0.7,
    )


def _text(result) -> str:
    content = result.content
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [c.get("text", "") if isinstance(c, dict) else str(c) for c in content]
        return "".join(parts).strip()
    return str(content).strip()


# ── Tool: get_test_types ──────────────────────────────────────────────────────

@mcp.tool()
def get_test_types() -> str:
    """
    List all available lab tests offered by City Care Lab.

    Returns:
        Catalogue of tests with descriptions, turnaround times, and costs.
    """
    lines = ["City Care Lab — Available Tests:\n"]
    for name, info in TEST_CATALOGUE.items():
        lines.append(
            f"  {name}\n"
            f"    Description : {info['description']}\n"
            f"    Sample      : {info['sample']}\n"
            f"    Turnaround  : {info['turnaround']}\n"
            f"    Cost        : {info['cost']}\n"
        )
    return "\n".join(lines)


# ── Tool: check_lab_availability ─────────────────────────────────────────────

@mcp.tool()
def check_lab_availability(test_name: str, preferred_date: str) -> str:
    """
    Check if a specific lab test is available on a given date.

    Args:
        test_name:      Name of the test (e.g. 'HbA1c', 'Eye Pressure (IOP)')
        preferred_date: Date in YYYY-MM-DD format

    Returns:
        Availability status and open time slots.
    """
    matched = next((t for t in TEST_CATALOGUE if test_name.lower() in t.lower()), None)
    if not matched:
        return (f"Test '{test_name}' not found. "
                f"Available tests: {', '.join(TEST_CATALOGUE.keys())}")
    info = TEST_CATALOGUE[matched]
    slots = ["09:00", "10:30", "11:00", "14:00", "15:30"]
    available = sorted(random.sample(slots, k=random.randint(2, 4)))
    return (
        f"✅ {matched} is available on {preferred_date}.\n"
        f"   Sample     : {info['sample']}\n"
        f"   Turnaround : {info['turnaround']}\n"
        f"   Cost       : {info['cost']}\n"
        f"   Open slots : {', '.join(available)}"
    )


# ── Tool: order_test (HiTL) ───────────────────────────────────────────────────

@mcp.tool()
def order_test(patient_name: str, test_name: str, preferred_date: str) -> str:
    """
    Request to order a lab test for a patient. Returns a confirmation request —
    the order is NOT placed until the user confirms.

    Args:
        patient_name:   Patient's full name
        test_name:      Test to order (e.g. 'HbA1c', 'Fundus Photography')
        preferred_date: Preferred date in YYYY-MM-DD format

    Returns:
        Pending confirmation token (order not yet executed).
    """
    matched = next((t for t in TEST_CATALOGUE if test_name.lower() in t.lower()), None)
    if not matched:
        return (f"Test '{test_name}' not in catalogue. "
                f"Available: {', '.join(TEST_CATALOGUE.keys())}")
    info = TEST_CATALOGUE[matched]
    if "Same day" in info["turnaround"] or "hours" in info["turnaround"]:
        results_date = preferred_date
    else:
        results_date = (datetime.strptime(preferred_date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")

    return _PENDING_PREFIX + json.dumps({
        "action":  "order_test",
        "summary": f"Order {matched} for {patient_name} on {preferred_date}. Cost: {info['cost']}. Results by: {results_date}.",
        "details": {
            "patient_name":  patient_name,
            "test_name":     matched,
            "preferred_date": preferred_date,
            "results_date":  results_date,
            "cost":          info["cost"],
        },
    })


# ── Tool: get_lab_results ─────────────────────────────────────────────────────

@mcp.tool()
def get_lab_results(patient_name: str, test_name: str = "") -> str:
    """
    Get lab results for a patient. Optionally filter by test name.

    Args:
        patient_name: Patient's full name
        test_name:    Optional — specific test name to retrieve

    Returns:
        Lab results with values, status, and reference ranges.
    """
    matched_results = {
        k: v for k, v in _RESULTS.items()
        if k.lower().startswith(patient_name.lower().split()[0])
        and (not test_name or test_name.lower() in k.lower())
    }
    if not matched_results:
        return (f"No lab results found for '{patient_name}'"
                + (f" for test '{test_name}'" if test_name else "") + ".")
    lines = [f"Lab Results — {patient_name} (City Care Lab):\n"]
    for key, result in matched_results.items():
        test = key.split("|")[1]
        icon = "⚠️" if any(w in result["status"] for w in ["Abnormal", "High", "Reduced"]) else "✅"
        lines.append(
            f"  {icon} {test}\n"
            f"     Value     : {result['value']}\n"
            f"     Status    : {result['status']}\n"
            f"     Reference : {result['reference']}\n"
        )
    return "\n".join(lines)


# ── Tool: red_flag_check (ported from v2) ─────────────────────────────────────

@mcp.tool()
def red_flag_check(patient_name: str, medical_notes: str) -> str:
    """
    Analyse a patient's medical notes for ophthalmology red flag symptoms.
    Returns a list of flagged issues with severity levels.

    Args:
        patient_name:  Patient's full name
        medical_notes: Patient's medical notes text

    Returns:
        JSON array of red flags: [{"issue": "...", "severity": "low|medium|high"}]
        Returns "No red flags detected." if none found.
    """
    notes = medical_notes or "No medical notes available."
    try:
        client = google_genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
        prompt = (
            f"Ophthalmology assistant. Review patient medical notes and list red flag symptoms.\n"
            f"Patient: {patient_name}\nNotes: {notes}\n\n"
            'Return ONLY a JSON array: [{"issue":"...","severity":"low"|"medium"|"high"}]\n'
            "No red flags = []. No other text."
        )
        response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
        text = response.text.strip()
        match = re.search(r"\[.*?\]", text, re.DOTALL)
        if match:
            flags = json.loads(match.group())
            if not flags:
                return "No red flags detected."
            lines = [f"🚩 Red Flags for {patient_name}:\n"]
            for f in flags:
                icon = "🔴" if f.get("severity") == "high" else ("🟡" if f.get("severity") == "medium" else "🟢")
                lines.append(f"  {icon} {f.get('issue', '')} — severity: {f.get('severity', 'unknown')}")
            return "\n".join(lines)
    except Exception as e:
        return f"Red flag check unavailable: {e}"
    return "No red flags detected."


# ── Tool: generate_visit_summary (ported from v2) ─────────────────────────────

@mcp.tool()
def generate_visit_summary(
    patient_name: str,
    doctor_name: str,
    slot_date: str,
    start_time: str,
    medical_notes: str,
) -> str:
    """
    Generate a clinical visit summary for an appointment.

    Args:
        patient_name:  Patient's full name
        doctor_name:   Doctor's full name
        slot_date:     Appointment date (YYYY-MM-DD)
        start_time:    Appointment time (HH:MM)
        medical_notes: Patient's existing medical notes

    Returns:
        A 2-3 paragraph clinical summary suitable for clinic records.
    """
    notes = medical_notes or "No prior medical notes on file."
    try:
        chain = ChatPromptTemplate.from_messages([
            ("human", (
                "Write a brief clinical visit summary for an ophthalmology clinic appointment.\n\n"
                "Patient: {patient_name}\n"
                "Doctor: Dr. {doctor_name}\n"
                "Date: {slot_date}\n"
                "Time: {start_time}\n"
                "Medical Notes: {notes}\n\n"
                "Write a concise 2-3 paragraph clinical summary suitable for a clinic record. "
                "Cover: visit context, relevant points from the medical notes, and standard "
                "follow-up care recommendations. Keep it professional and factual. No disclaimers."
            ))
        ]) | _llm()
        result = chain.invoke({
            "patient_name": patient_name,
            "doctor_name":  doctor_name,
            "slot_date":    slot_date,
            "start_time":   start_time,
            "notes":        notes,
        })
        return _text(result)
    except Exception as e:
        return f"Visit summary unavailable: {e}"


if __name__ == "__main__":
    mcp.run(transport="stdio")

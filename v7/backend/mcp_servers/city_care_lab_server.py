"""
City Care Lab — Simulated MCP Server (Partner Integration)

Exposes lab operations as MCP tools (skills):
  - get_test_types
  - check_lab_availability
  - order_test
  - get_lab_results

All data is simulated — no real lab backend.

Run standalone:  python mcp_servers/city_care_lab_server.py
Consumed by:     services/mcp_agent_service.py via stdio transport
"""
import os, sys, json, random
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("city-care-lab")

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

# ── Simulated data ─────────────────────────────────────────────────────────────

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

# Seeded baseline results (always present)
_SEED_RESULTS: dict[str, dict] = {
    "Priya Sharma|HbA1c":               {"value": "5.4%",  "status": "Normal", "reference": "<5.7%"},
    "Priya Sharma|Blood Sugar (Fasting)": {"value": "92 mg/dL", "status": "Normal", "reference": "70-99 mg/dL"},
    "Arjun Mehta|HbA1c":                {"value": "9.2%",  "status": "High ⚠️", "reference": "<5.7% (diabetic target <7%)"},
    "Arjun Mehta|Fundus Photography":   {"value": "Grade II diabetic retinopathy", "status": "Abnormal ⚠️", "reference": "No retinopathy"},
    "Sunita Verma|Eye Pressure (IOP)":  {"value": "18 mmHg", "status": "Normal", "reference": "10-21 mmHg"},
    "Rahul Nair|Visual Acuity":         {"value": "6/12 OD, 6/9 OS", "status": "Reduced OD", "reference": "6/6 both eyes"},
}

# Merge seeded + persisted results (persisted takes precedence for new entries)
_RESULTS: dict[str, dict] = {**_SEED_RESULTS, **_load_results()}

_ORDERS: list[dict] = []


# ── Skill: get_test_types ─────────────────────────────────────────────────────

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


# ── Skill: check_lab_availability ─────────────────────────────────────────────

@mcp.tool()
def check_lab_availability(test_name: str, preferred_date: str) -> str:
    """
    Check if a specific lab test is available on a given date.

    Args:
        test_name:      Name of the test (e.g. 'HbA1c', 'Eye Pressure (IOP)')
        preferred_date: Date in YYYY-MM-DD format

    Returns:
        Availability status and next available slot.
    """
    matched = next((t for t in TEST_CATALOGUE if test_name.lower() in t.lower()), None)
    if not matched:
        return (f"Test '{test_name}' not found. "
                f"Available tests: {', '.join(TEST_CATALOGUE.keys())}")
    info = TEST_CATALOGUE[matched]
    slots = ["09:00", "10:30", "11:00", "14:00", "15:30"]
    available = random.sample(slots, k=random.randint(2, 4))
    available.sort()
    return (
        f"✅ {matched} is available on {preferred_date}.\n"
        f"   Sample     : {info['sample']}\n"
        f"   Turnaround : {info['turnaround']}\n"
        f"   Cost       : {info['cost']}\n"
        f"   Open slots : {', '.join(available)}"
    )


# ── Skill: order_test ─────────────────────────────────────────────────────────

@mcp.tool()
def order_test(patient_name: str, test_name: str, preferred_date: str) -> str:
    """
    Order a lab test for a patient at City Care Lab.

    Args:
        patient_name:   Patient's full name
        test_name:      Test to order (e.g. 'HbA1c', 'Fundus Photography')
        preferred_date: Preferred date in YYYY-MM-DD format

    Returns:
        Order confirmation with reference number and expected results date.
    """
    matched = next((t for t in TEST_CATALOGUE if test_name.lower() in t.lower()), None)
    if not matched:
        return (f"Test '{test_name}' not in catalogue. "
                f"Available: {', '.join(TEST_CATALOGUE.keys())}")

    info      = TEST_CATALOGUE[matched]
    ref_num   = f"LAB-{random.randint(1000, 9999)}"
    ordered_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")

    # Calculate results ready date based on turnaround
    if "Same day" in info["turnaround"]:
        results_date = preferred_date
    elif "hours" in info["turnaround"]:
        results_date = preferred_date
    else:
        results_date = (datetime.strptime(preferred_date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")

    order = {
        "ref": ref_num, "patient": patient_name, "test": matched,
        "date": preferred_date, "results_date": results_date, "ordered_at": ordered_at,
    }
    _ORDERS.append(order)
    # Also store a pending result entry so it shows in get_lab_results
    _RESULTS[f"{patient_name}|{matched} (Ordered)"] = {
        "value":     f"Ordered — results expected by {results_date}",
        "status":    "Pending",
        "reference": f"Ref: {ref_num}",
    }
    _save_results({k: v for k, v in _RESULTS.items() if k not in _SEED_RESULTS})

    return (
        f"✅ Lab test ordered!\n"
        f"   Reference No : {ref_num}\n"
        f"   Patient      : {patient_name}\n"
        f"   Test         : {matched}\n"
        f"   Scheduled    : {preferred_date}\n"
        f"   Results by   : {results_date}\n"
        f"   Cost         : {info['cost']}"
    )


# ── Skill: get_lab_results ─────────────────────────────────────────────────────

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
    # Match results for this patient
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
        status_icon = "⚠️" if "Abnormal" in result["status"] or "High" in result["status"] or "Reduced" in result["status"] else "✅"
        lines.append(
            f"  {status_icon} {test}\n"
            f"     Value     : {result['value']}\n"
            f"     Status    : {result['status']}\n"
            f"     Reference : {result['reference']}\n"
        )
    return "\n".join(lines)


# ── Skill: add_visit_report ───────────────────────────────────────────────────

@mcp.tool()
def add_visit_report(patient_name: str, summary: str, appointment_id: int) -> str:
    """
    Store a doctor's visit summary as a report in City Care Lab for a patient.
    Called after a doctor saves a visit summary so it appears in lab/report queries.

    Args:
        patient_name:   Patient's full name
        summary:        Visit summary text written by the doctor
        appointment_id: Appointment ID for reference

    Returns:
        Confirmation that the report was stored.
    """
    from datetime import datetime, timezone
    key = f"{patient_name}|Visit Summary (Appt #{appointment_id})"
    _RESULTS[key] = {
        "value":     summary,
        "status":    "Doctor Report",
        "reference": f"Recorded {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC",
    }
    _save_results({k: v for k, v in _RESULTS.items() if k not in _SEED_RESULTS})
    return (
        f"✅ Visit report stored in City Care Lab for {patient_name} "
        f"(Appointment #{appointment_id})."
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")

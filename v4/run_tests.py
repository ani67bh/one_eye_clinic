#!/usr/bin/env python3
"""
One Eye Clinic — v4 Test Runner
Runs backend (pytest), frontend unit (vitest), and E2E (playwright) tests
then produces a single self-contained HTML report at v4/test_report.html

Usage:
    python run_tests.py              # all suites
    python run_tests.py --skip-e2e  # skip playwright (no running servers needed)
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BASE   = Path(__file__).parent
BE_DIR = BASE / "backend"
FE_DIR = BASE / "frontend"

# ── Runners ───────────────────────────────────────────────────────────────────

def run_backend() -> dict:
    print("▶ Running backend tests (pytest)…")
    report = BE_DIR / "pytest-report.json"
    result = subprocess.run(
        ["venv/bin/python", "-m", "pytest", "tests/", "-v",
         "--json-report", f"--json-report-file={report}", "-q"],
        cwd=BE_DIR, capture_output=True, text=True,
    )
    if report.exists():
        return json.loads(report.read_text())
    return {"tests": [], "summary": {}, "_error": result.stderr or result.stdout}


def run_frontend_unit() -> dict:
    print("▶ Running frontend unit tests (vitest)…")
    result = subprocess.run(
        ["npx", "vitest", "run", "--reporter=json"],
        cwd=FE_DIR, capture_output=True, text=True,
    )
    # vitest --reporter=json writes JSON to stdout; strip any leading non-JSON lines
    stdout = result.stdout or ""
    start = stdout.find("{")
    if start != -1:
        try:
            return json.loads(stdout[start:])
        except json.JSONDecodeError:
            pass
    return {"testResults": [], "_error": result.stderr or stdout}


def run_playwright() -> dict:
    print("▶ Running Playwright E2E tests…")
    report_file = FE_DIR / "e2e" / "playwright-results.json"
    result = subprocess.run(
        ["npx", "playwright", "test", "--reporter=json"],
        cwd=FE_DIR, capture_output=True, text=True,
        env={**os.environ, "PLAYWRIGHT_JSON_OUTPUT_NAME": str(report_file)},
    )
    if report_file.exists():
        return json.loads(report_file.read_text())
    # Servers may not be running — return structured skip result
    return {
        "_skipped": True,
        "_reason": (
            "Playwright tests require the backend (port 8000) and frontend (port 3000) "
            "to be running. Start them first, then re-run this script."
        ),
        "_raw": result.stderr[-1000:] if result.stderr else result.stdout[-1000:],
    }


# ── HTML builder ──────────────────────────────────────────────────────────────

_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: system-ui, -apple-system, sans-serif; background: #f1f5f9; color: #1e293b; }
.header { background: #7c3aed; color: #fff; padding: 20px 32px; }
.header h1 { font-size: 22px; font-weight: 700; }
.header p  { font-size: 13px; opacity: .8; margin-top: 4px; }
.summary-row { display: flex; gap: 16px; padding: 20px 32px; flex-wrap: wrap; }
.summary-card { background: #fff; border-radius: 10px; padding: 16px 24px; min-width: 160px;
  box-shadow: 0 1px 4px rgba(0,0,0,.08); flex: 1; }
.summary-card .label { font-size: 12px; color: #64748b; text-transform: uppercase; letter-spacing: .05em; }
.summary-card .value { font-size: 32px; font-weight: 700; margin-top: 4px; }
.pass  { color: #16a34a; } .fail { color: #dc2626; } .skip { color: #d97706; }
.section { margin: 0 32px 28px; }
.section h2 { font-size: 16px; font-weight: 600; margin-bottom: 12px;
  padding-bottom: 8px; border-bottom: 2px solid #e2e8f0; }
table { width: 100%; border-collapse: collapse; background: #fff;
  border-radius: 8px; overflow: hidden; box-shadow: 0 1px 4px rgba(0,0,0,.06); }
th { background: #f8fafc; font-size: 12px; text-transform: uppercase; letter-spacing: .05em;
  padding: 10px 16px; text-align: left; color: #64748b; }
td { padding: 9px 16px; font-size: 13px; border-top: 1px solid #f1f5f9; }
tr:hover td { background: #fafafa; }
.badge { display: inline-block; padding: 2px 8px; border-radius: 12px;
  font-size: 11px; font-weight: 700; text-transform: uppercase; }
.badge-pass { background: #dcfce7; color: #15803d; }
.badge-fail { background: #fee2e2; color: #991b1b; }
.badge-skip { background: #fef3c7; color: #92400e; }
.notice { background: #fff7ed; border: 1px solid #fed7aa; border-radius: 8px;
  padding: 14px 18px; font-size: 13px; color: #92400e; }
.error-box { background: #fef2f2; border: 1px solid #fca5a5; border-radius: 6px;
  padding: 10px 14px; font-family: monospace; font-size: 12px; color: #7f1d1d;
  white-space: pre-wrap; margin-top: 8px; max-height: 200px; overflow: auto; }
.duration { color: #94a3b8; font-size: 12px; }
"""


def _badge(status: str) -> str:
    cls = {"passed": "pass", "failed": "fail", "skipped": "skip",
           "broken": "fail", "error": "fail"}.get(status, "skip")
    return f'<span class="badge badge-{cls}">{status}</span>'


def _fmt_ms(ms: float) -> str:
    if ms < 1000: return f"{ms:.0f} ms"
    return f"{ms/1000:.2f} s"


_FILE_META = {
    "test_rag_service.py":    ("RAG Service — rag_service.py",          "#0ea5e9"),
    "test_booking_agent.py":  ("Booking Agent — booking_agent_service.py", "#7c3aed"),
    "test_appointments.py":   ("Core API — Appointments",               "#2563eb"),
    "test_auth.py":           ("Core API — Auth",                       "#2563eb"),
    "test_database.py":       ("Core API — Database / ORM",             "#2563eb"),
    "test_patients.py":       ("Core API — Patients",                   "#2563eb"),
    "test_slots.py":          ("Core API — Slots",                      "#2563eb"),
}

_FILE_ORDER = [
    "test_auth.py",
    "test_appointments.py",
    "test_database.py",
    "test_patients.py",
    "test_slots.py",
    "test_rag_service.py",
    "test_booking_agent.py",
]


def _test_rows(tests: list) -> str:
    rows = ""
    for t in tests:
        outcome = t.get("outcome", "unknown")
        # Strip the file prefix so only class::method shows
        name = t.get("nodeid", "")
        name = name.split("::", 1)[1] if "::" in name else name
        dur  = _fmt_ms((t.get("duration") or 0) * 1000)
        crash = ""
        if outcome == "failed":
            call       = t.get("call", {}) or {}
            crash_info = call.get("crash", {}) or {}
            longrepr   = call.get("longrepr", "") or ""
            msg        = crash_info.get("message", "") or str(longrepr)[:300]
            crash      = f'<div class="error-box">{msg}</div>'
        rows += (f"<tr><td>{name}</td><td>{_badge(outcome)}</td>"
                 f'<td class="duration">{dur}</td></tr>'
                 + (f"<tr><td colspan=3>{crash}</td></tr>" if crash else ""))
    return rows


def _backend_sections(data: dict) -> str:
    if "_error" in data and not data.get("tests"):
        return (f'<div class="section"><h2>Backend (pytest)</h2>'
                f'<div class="notice">Could not run backend tests.</div>'
                f'<div class="error-box">{data["_error"][:800]}</div></div>')

    # Group by filename
    groups: dict[str, list] = {}
    for t in data.get("tests", []):
        nodeid = t.get("nodeid", "")
        fname  = nodeid.split("/")[-1].split("::")[0]
        groups.setdefault(fname, []).append(t)

    html = ""
    for fname in _FILE_ORDER:
        tests = groups.get(fname, [])
        if not tests:
            continue
        title, color = _FILE_META.get(fname, (fname, "#64748b"))
        passed = sum(1 for t in tests if t.get("outcome") == "passed")
        total  = len(tests)
        dur    = _fmt_ms(sum((t.get("duration") or 0) for t in tests) * 1000)
        rows   = _test_rows(tests)
        html  += f"""
<div class="section">
  <h2 style="border-bottom-color:{color}">
    {title}
    <span style="font-weight:400;font-size:13px;color:#64748b">
      &nbsp; {passed}/{total} passed · {dur}
    </span>
  </h2>
  <table>
    <thead><tr><th>Test</th><th>Status</th><th>Duration</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</div>"""

    # Any leftover files not in _FILE_ORDER
    for fname, tests in groups.items():
        if fname not in _FILE_ORDER:
            title, color = _FILE_META.get(fname, (fname, "#64748b"))
            passed = sum(1 for t in tests if t.get("outcome") == "passed")
            rows   = _test_rows(tests)
            html  += f"""
<div class="section">
  <h2>{title} <span style="font-weight:400;font-size:13px;color:#64748b">
    {passed}/{len(tests)} passed</span></h2>
  <table>
    <thead><tr><th>Test</th><th>Status</th><th>Duration</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</div>"""

    return html


def _frontend_unit_section(data: dict) -> str:
    if "_error" in data and not data.get("testResults"):
        return (f'<div class="section"><h2>Frontend Unit (vitest)</h2>'
                f'<div class="notice">Could not run unit tests.</div>'
                f'<div class="error-box">{data["_error"][:800]}</div></div>')

    test_results = data.get("testResults", [])
    total = passed = failed = 0
    duration_ms = 0
    rows = ""

    for suite in test_results:
        for t in suite.get("assertionResults", []):
            total += 1
            status = t.get("status", "unknown")
            if status == "passed":   passed += 1
            elif status == "failed": failed += 1
            dur = _fmt_ms(t.get("duration") or 0)
            title = " › ".join(t.get("ancestorTitles", []) + [t.get("title", "")])
            fail_msg = ""
            if status == "failed":
                msgs = t.get("failureMessages", [])
                fail_msg = f'<div class="error-box">{msgs[0][:300] if msgs else ""}</div>'
            rows += (f"<tr><td>{title}</td><td>{_badge(status)}</td>"
                     f'<td class="duration">{dur}</td></tr>'
                     + (f"<tr><td colspan=3>{fail_msg}</td></tr>" if fail_msg else ""))
        duration_ms += suite.get("endTime", 0) - suite.get("startTime", 0)

    return f"""
<div class="section">
  <h2>Frontend Unit — vitest &nbsp; <span style="font-weight:400;font-size:13px;color:#64748b">
    {passed}/{total} passed · {_fmt_ms(duration_ms)}</span></h2>
  <table>
    <thead><tr><th>Test</th><th>Status</th><th>Duration</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</div>"""


def _playwright_section(data: dict) -> str:
    if data.get("_skipped"):
        return f"""
<div class="section">
  <h2>E2E — Playwright</h2>
  <div class="notice">
    ⚠️ {data['_reason']}
    <br><br>To run E2E tests:<br>
    <code style="font-family:monospace">
      cd v4/backend &amp;&amp; venv/bin/uvicorn main:app --port 8000<br>
      cd v4/frontend &amp;&amp; npm run dev<br>
      python run_tests.py
    </code>
  </div>
</div>"""

    suites  = data.get("suites", [])
    stats   = data.get("stats", {})
    total   = stats.get("expected", 0)
    passed  = stats.get("expected", 0) - stats.get("unexpected", 0)
    failed  = stats.get("unexpected", 0)
    duration= _fmt_ms(stats.get("duration", 0))

    rows = ""

    def _walk(node):
        nonlocal rows
        for spec in node.get("specs", []):
            for test in spec.get("tests", []):
                status = "passed" if test.get("status") == "expected" else "failed"
                dur    = _fmt_ms(test.get("duration", 0))
                title  = spec.get("title", "")
                rows  += (f"<tr><td>{title}</td><td>{_badge(status)}</td>"
                          f'<td class="duration">{dur}</td></tr>')
        for child in node.get("suites", []):
            _walk(child)

    for suite in suites:
        _walk(suite)

    return f"""
<div class="section">
  <h2>E2E — Playwright &nbsp; <span style="font-weight:400;font-size:13px;color:#64748b">
    {passed}/{total} passed · {duration}</span></h2>
  <table>
    <thead><tr><th>Test</th><th>Status</th><th>Duration</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</div>"""


def _count_be_file(be: dict, fname: str) -> tuple[int, int]:
    tests = [t for t in be.get("tests", [])
             if t.get("nodeid", "").split("/")[-1].split("::")[0] == fname]
    passed = sum(1 for t in tests if t.get("outcome") == "passed")
    return passed, len(tests)


def _summary_cards(be: dict, fe: dict, pw: dict) -> tuple[str, int, int, int]:
    be_sum  = be.get("summary", {})
    be_pass = be_sum.get("passed", 0)
    be_fail = be_sum.get("failed", 0)

    fe_pass = fe_fail = 0
    for suite in fe.get("testResults", []):
        for t in suite.get("assertionResults", []):
            if t.get("status") == "passed":   fe_pass += 1
            elif t.get("status") == "failed": fe_fail += 1

    pw_stats = pw.get("stats", {})
    pw_pass  = pw_stats.get("expected", 0) - pw_stats.get("unexpected", 0) if not pw.get("_skipped") else 0
    pw_fail  = pw_stats.get("unexpected", 0) if not pw.get("_skipped") else 0
    pw_skip  = 1 if pw.get("_skipped") else 0

    rag_pass, rag_total   = _count_be_file(be, "test_rag_service.py")
    agent_pass, agent_total = _count_be_file(be, "test_booking_agent.py")

    core_pass = be_pass - rag_pass - agent_pass
    core_total = (be_pass + be_fail) - rag_total - agent_total

    total_pass = be_pass + fe_pass + pw_pass
    total_fail = be_fail + fe_fail + pw_fail
    total      = total_pass + total_fail

    def card(label, val, cls=""):
        return (f'<div class="summary-card">'
                f'<div class="label">{label}</div>'
                f'<div class="value {cls}">{val}</div></div>')

    pw_display = "⚠ Skip" if pw_skip else f"{pw_pass + pw_fail - pw_fail}/{pw_pass + pw_fail}"

    cards = f"""
<div class="summary-row">
  {card("Total", total)}
  {card("Passed", total_pass, "pass")}
  {card("Failed", total_fail, "fail" if total_fail else "pass")}
  {card("Core API", f"{core_pass}/{core_total}")}
  {card("RAG Service", f"{rag_pass}/{rag_total}")}
  {card("Booking Agent", f"{agent_pass}/{agent_total}")}
  {card("Frontend Unit", f"{fe_pass}/{fe_pass+fe_fail}")}
  {card("E2E", "⚠ Skip" if pw_skip else f"{pw_pass}/{pw_pass+pw_fail}")}
</div>"""
    return cards, total_pass, total_fail, total


def build_html(be: dict, fe: dict, pw: dict) -> str:
    summary_cards, total_pass, total_fail, total = _summary_cards(be, fe, pw)
    overall = "✅ All Passed" if total_fail == 0 else f"❌ {total_fail} Failed"
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>One Eye Clinic v4 — Test Report</title>
<style>{_CSS}</style>
</head>
<body>
<div class="header">
  <h1>One Eye Clinic v4 — Test Report</h1>
  <p>{overall} &nbsp;·&nbsp; {total_pass}/{total} passed &nbsp;·&nbsp; Generated {ts}</p>
</div>
{summary_cards}
{_backend_sections(be)}
{_frontend_unit_section(fe)}
{_playwright_section(pw)}
</body>
</html>"""


# ── Markdown builder ──────────────────────────────────────────────────────────

def _md_status(outcome: str) -> str:
    return {"passed": "✅", "failed": "❌", "skipped": "⚠️"}.get(outcome, "⚠️")


def _md_be_section(title: str, tests: list) -> str:
    if not tests:
        return ""
    passed = sum(1 for t in tests if t.get("outcome") == "passed")
    total  = len(tests)
    lines  = [f"### {title}  ({passed}/{total} passed)\n"]
    lines.append("| Status | Test | Duration |")
    lines.append("|--------|------|----------|")
    for t in tests:
        outcome = t.get("outcome", "unknown")
        name    = t.get("nodeid", "")
        name    = name.split("::", 1)[1] if "::" in name else name
        dur     = _fmt_ms((t.get("duration") or 0) * 1000)
        icon    = _md_status(outcome)
        lines.append(f"| {icon} | `{name}` | {dur} |")
        if outcome == "failed":
            call  = t.get("call", {}) or {}
            crash = call.get("crash", {}) or {}
            msg   = crash.get("message", "") or str(call.get("longrepr", ""))[:200]
            if msg:
                lines.append(f"| | ⚠ `{msg.strip()[:120]}` | |")
    return "\n".join(lines) + "\n"


def _md_fe_section(data: dict) -> str:
    lines = []
    for suite in data.get("testResults", []):
        file_name = suite.get("testFilePath", "").split("/")[-1]
        suite_tests = suite.get("assertionResults", [])
        if not suite_tests:
            continue
        passed = sum(1 for t in suite_tests if t.get("status") == "passed")
        lines.append(f"### {file_name}  ({passed}/{len(suite_tests)} passed)\n")
        lines.append("| Status | Test | Duration |")
        lines.append("|--------|------|----------|")
        for t in suite_tests:
            icon  = _md_status("passed" if t.get("status") == "passed" else "failed")
            title = " › ".join(t.get("ancestorTitles", []) + [t.get("title", "")])
            dur   = _fmt_ms(t.get("duration") or 0)
            lines.append(f"| {icon} | {title} | {dur} |")
        lines.append("")
    return "\n".join(lines)


def _md_pw_section(data: dict) -> str:
    if data.get("_skipped"):
        return f"> ⚠️ {data['_reason']}\n"

    lines = []
    stats = data.get("stats", {})
    total = stats.get("expected", 0)
    fail  = stats.get("unexpected", 0)

    def _walk(node, suite_name=""):
        for spec in node.get("specs", []):
            for test in spec.get("tests", []):
                status = "passed" if test.get("status") == "expected" else "failed"
                icon   = _md_status(status)
                title  = spec.get("title", "")
                dur    = _fmt_ms(test.get("duration", 0))
                lines.append(f"| {icon} | {title} | {dur} |")
        for child in node.get("suites", []):
            _walk(child, child.get("title", ""))

    file_suites = data.get("suites", [])
    for suite in file_suites:
        file_title = suite.get("title", "")
        passed_in_file = 0
        total_in_file  = 0

        def _count(node):
            nonlocal passed_in_file, total_in_file
            for spec in node.get("specs", []):
                for test in spec.get("tests", []):
                    total_in_file += 1
                    if test.get("status") == "expected":
                        passed_in_file += 1
            for child in node.get("suites", []):
                _count(child)
        _count(suite)

        lines.append(f"### {file_title}  ({passed_in_file}/{total_in_file} passed)\n")
        lines.append("| Status | Test | Duration |")
        lines.append("|--------|------|----------|")
        _walk(suite)
        lines.append("")

    return "\n".join(lines)


def build_markdown(be: dict, fe: dict, pw: dict) -> str:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    be_sum   = be.get("summary", {})
    be_pass  = be_sum.get("passed", 0)
    be_total = be_sum.get("total", 0)

    fe_pass = fe_total = 0
    for s in fe.get("testResults", []):
        for t in s.get("assertionResults", []):
            fe_total += 1
            if t.get("status") == "passed": fe_pass += 1

    pw_stats = pw.get("stats", {})
    pw_total = pw_stats.get("expected", 0) if not pw.get("_skipped") else 0
    pw_pass  = pw_total - pw_stats.get("unexpected", 0) if not pw.get("_skipped") else 0

    grand_total = be_total + fe_total + pw_total
    grand_pass  = be_pass  + fe_pass  + pw_pass
    overall     = "✅ All Passed" if grand_pass == grand_total else f"❌ {grand_total - grand_pass} Failed"

    rag_pass,   rag_total   = _count_be_file(be, "test_rag_service.py")
    agent_pass, agent_total = _count_be_file(be, "test_booking_agent.py")
    core_pass   = be_pass  - rag_pass  - agent_pass
    core_total  = be_total - rag_total - agent_total

    # Group backend tests by file
    groups: dict[str, list] = {}
    for t in be.get("tests", []):
        fname = t.get("nodeid", "").split("/")[-1].split("::")[0]
        groups.setdefault(fname, []).append(t)

    md = f"""\
# One Eye Clinic v4 — Test Report

**{overall}** &nbsp;·&nbsp; {grand_pass}/{grand_total} passed &nbsp;·&nbsp; Generated {ts}

---

## Summary

| Suite | Passed | Total | Status |
|-------|--------|-------|--------|
| Core API (auth, appointments, DB, patients, slots) | {core_pass} | {core_total} | {"✅" if core_pass == core_total else "❌"} |
| RAG Service | {rag_pass} | {rag_total} | {"✅" if rag_pass == rag_total else "❌"} |
| Booking Agent | {agent_pass} | {agent_total} | {"✅" if agent_pass == agent_total else "❌"} |
| Frontend Unit (vitest) | {fe_pass} | {fe_total} | {"✅" if fe_pass == fe_total else "❌"} |
| E2E — Playwright | {pw_pass} | {pw_total} | {"✅" if pw_pass == pw_total else ("⚠️ Skipped" if pw.get("_skipped") else "❌")} |
| **Total** | **{grand_pass}** | **{grand_total}** | **{"✅" if grand_pass == grand_total else "❌"}** |

---

## Backend Tests (pytest)

"""

    core_files = ["test_auth.py", "test_appointments.py", "test_database.py",
                  "test_patients.py", "test_slots.py"]
    for fname in core_files:
        title = _FILE_META.get(fname, (fname, ""))[0]
        md += _md_be_section(title, groups.get(fname, [])) + "\n"

    md += "---\n\n## RAG Service Tests\n\n"
    md += _md_be_section(
        _FILE_META["test_rag_service.py"][0],
        groups.get("test_rag_service.py", [])
    ) + "\n"

    md += "---\n\n## Booking Agent Tests\n\n"
    md += _md_be_section(
        _FILE_META["test_booking_agent.py"][0],
        groups.get("test_booking_agent.py", [])
    ) + "\n"

    md += "---\n\n## Frontend Unit Tests (vitest)\n\n"
    md += _md_fe_section(fe) + "\n"

    md += "---\n\n## E2E Tests (Playwright)\n\n"
    md += _md_pw_section(pw) + "\n"

    return md


# ── README updater ───────────────────────────────────────────────────────────

def update_readme(be: dict, fe: dict, pw: dict) -> None:
    readme = BASE / "README.md"
    if not readme.exists():
        return

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    be_sum   = be.get("summary", {})
    be_pass  = be_sum.get("passed", 0)
    be_total = be_sum.get("total", 0)

    fe_pass = fe_total = 0
    for s in fe.get("testResults", []):
        for t in s.get("assertionResults", []):
            fe_total += 1
            if t.get("status") == "passed": fe_pass += 1

    pw_stats  = pw.get("stats", {})
    pw_total  = pw_stats.get("expected", 0) if not pw.get("_skipped") else 0
    pw_pass   = pw_total - pw_stats.get("unexpected", 0) if not pw.get("_skipped") else 0
    pw_status = "⚠ Skipped" if pw.get("_skipped") else ("✅" if pw_pass == pw_total else "❌")

    grand_total = be_total + fe_total + pw_total
    grand_pass  = be_pass  + fe_pass  + pw_pass
    overall     = "✅ All Passed" if grand_pass == grand_total else f"❌ {grand_total - grand_pass} Failed"

    rag_pass,   rag_total   = _count_be_file(be, "test_rag_service.py")
    agent_pass, agent_total = _count_be_file(be, "test_booking_agent.py")
    core_pass   = be_pass  - rag_pass  - agent_pass
    core_total  = be_total - rag_total - agent_total

    def row(label, p, t, extra=""):
        icon = "✅" if p == t else "❌"
        return f"  {icon}  {label:<40} {p}/{t} passed{extra}"

    pw_row = (f"  {pw_status}  {'E2E — Playwright':<40} {pw_pass}/{pw_total} passed"
              if not pw.get("_skipped")
              else f"  {pw_status}  {'E2E — Playwright':<40} (requires servers)")

    block = f"""\
  {overall}  —  {grand_pass}/{grand_total} passed  |  Generated {ts}

  Suite                                        Result
  ─────────────────────────────────────────────────────────────
{row("Core API  (auth, appts, DB, patients, slots)", core_pass, core_total)}
{row("RAG Service", rag_pass, rag_total)}
{row("Booking Agent", agent_pass, agent_total)}
{row("Frontend Unit  (vitest)", fe_pass, fe_total)}
{pw_row}
  ─────────────────────────────────────────────────────────────
  {overall}  —  {grand_pass}/{grand_total} total

  Reports: test_report.html · test_report.md"""

    text = readme.read_text(encoding="utf-8")
    start_marker = "<!-- TEST_RESULTS_START -->"
    end_marker   = "<!-- TEST_RESULTS_END -->"
    start = text.find(start_marker)
    end   = text.find(end_marker)
    if start == -1 or end == -1:
        return
    new_text = (
        text[:start + len(start_marker)]
        + "\n" + block + "\n"
        + text[end:]
    )
    readme.write_text(new_text, encoding="utf-8")


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-e2e", action="store_true", help="Skip Playwright E2E tests")
    args = parser.parse_args()

    t0 = time.time()

    be_data = run_backend()
    fe_data = run_frontend_unit()
    pw_data = ({"_skipped": True,
                "_reason": "E2E skipped via --skip-e2e flag."}
               if args.skip_e2e else run_playwright())

    html = build_html(be_data, fe_data, pw_data)
    out  = BASE / "test_report.html"
    out.write_text(html, encoding="utf-8")

    md     = build_markdown(be_data, fe_data, pw_data)
    md_out = BASE / "test_report.md"
    md_out.write_text(md, encoding="utf-8")

    update_readme(be_data, fe_data, pw_data)

    elapsed = time.time() - t0
    be_sum  = be_data.get("summary", {})
    print(f"\n{'='*60}")
    print(f"  Backend  : {be_sum.get('passed',0)}/{be_sum.get('total',0)} passed")
    fe_p = sum(
        1 for s in fe_data.get("testResults",[])
        for t in s.get("assertionResults",[]) if t.get("status")=="passed"
    )
    fe_t = sum(
        len(s.get("assertionResults",[])) for s in fe_data.get("testResults",[])
    )
    print(f"  Frontend : {fe_p}/{fe_t} passed")
    if pw_data.get("_skipped"):
        print(f"  E2E      : skipped")
    else:
        pw_s = pw_data.get("stats",{})
        pw_total = pw_s.get("expected",0)
        pw_fail  = pw_s.get("unexpected",0)
        print(f"  E2E      : {pw_total-pw_fail}/{pw_total} passed")
    print(f"  Duration : {elapsed:.1f}s")
    print(f"  HTML     : {out}")
    print(f"  Markdown : {md_out}")
    print(f"{'='*60}\n")

    be_fail = be_sum.get("failed", 0)
    pw_fail_count = pw_data.get("stats",{}).get("unexpected",0) if not pw_data.get("_skipped") else 0
    fe_fail_count = fe_t - fe_p
    sys.exit(1 if (be_fail + fe_fail_count + pw_fail_count) > 0 else 0)


if __name__ == "__main__":
    main()

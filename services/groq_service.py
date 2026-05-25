"""
VB20176 Bot -- Groq LLM Service
Phase 3: Groq LLM enabled for Hinglish natural language understanding.
Fallback: regex parser if Groq unavailable or rate-limited.
"""

import re
import json
import asyncio
from datetime import date, timedelta
from config import GROQ_API_KEY, GROQ_MODEL, ALL_COACHES

# Groq client -- initialized only if key is present
_groq_client = None
if GROQ_API_KEY:
    from groq import AsyncGroq
    _groq_client = AsyncGroq(api_key=GROQ_API_KEY)


# System prompt template (today's date injected at call time)
_SYSTEM_PROMPT = (
    "You are VB20176 maintenance tracking assistant for NCR (North Central Railway) AGC Depot.\n"
    "Trainset: Vande Bharat Rake 42. Staff communicate in Hinglish (Hindi+English mix).\n"
    "\n"
    "TRAINSET LAYOUT (16 coaches):\n"
    "- C1 (DTC), C2 (MC), C3 (TC - has pantograph), C4 (MC), C5 (MC), C6 (TC - has pantograph)\n"
    "- E1 (NDTC), E2 (DTC)\n"
    "- C7 (MC), C8 (MC), C9 (TC - has pantograph), C10 (MC), C11 (MC), C12 (TC - has pantograph)\n"
    "- C13 (MC), C14 (NDTC)\n"
    "- TC = Transformer Coach (VCB, transformer, pantograph)\n"
    "- MC = Motor Coach, DTC = Driver Trailer Coach\n"
    "\n"
    "HINGLISH PHRASES:\n"
    "- ho gaya/ho gayi/kar diya/kiya/complete/done/finish/khatam/mila/mili = status done\n"
    "- baaki hai/nahi hua/pending/reh gaya = status pending\n"
    "- issue/problem/kharab/fault/dikkat/condemn = status issue\n"
    "- partial/kuch/adha/half = status partial\n"
    "- kal = yesterday, parso = 2 days ago, aaj = today (default)\n"
    "- sabhi/sab/all/poora rake/sare = coaches=[all]\n"
    "\n"
    "ACTIVITIES: pantograph/carbon strip, VCB, transformer oil, coolant analysis,\n"
    "brake pressure (MR/BP/BC-AR), wheel profile, coupler, battery, fire alarm,\n"
    "HVAC/AC, toilet/bio-vacuum, door inspection.\n"
    "\n"
    "RANGE LIMITS:\n"
    "- Carbon strip: condemn < 21mm\n"
    "- Coolant pH: 8.5-10.5, TDS < 2000 ppm\n"
    "- Brake MR: 8.0-9.0 kg/cm2\n"
    "\n"
    "Extract ONLY this JSON (no markdown, no explanation):\n"
    '{{\n'
    '  "intent": "update_work|query_status|query_next|request_report|unknown",\n'
    '  "coaches": ["C3","C6"] or ["all"] or [],\n'
    '  "activity_ref": "keyword or null",\n'
    '  "worker_names": ["Name1"],\n'
    '  "status": "done|partial|issue|null",\n'
    '  "work_date": "YYYY-MM-DD",\n'
    '  "measured_values": {{"C3": 18.5}},\n'
    '  "remarks": "note or null"\n'
    '}}\n'
)


# ── Public API ────────────────────────────────────────────────

async def parse_message(text: str, conversation_history: list = None) -> dict:
    """Parse a Hinglish message. Uses Groq LLM if key is set, else regex fallback."""
    if _groq_client:
        return await _groq_parse_with_retry(text, conversation_history)
    return _regex_parse(text)


async def generate_response(intent_data: dict, result: str,
                             language: str = "hinglish") -> str:
    """Generate a Hinglish confirmation message."""
    intent    = intent_data.get("intent")
    coaches   = intent_data.get("coaches", [])
    coach_str = ", ".join(coaches) if coaches != ["all"] else "sabhi coaches"

    if intent == "update_work" and result == "saved":
        return "✅ Save ho gaya! {} ke liye record update ho gaya.".format(coach_str)
    elif intent == "update_work" and result == "duplicate":
        return "⚠️ {} ka yeh kaam aaj pehle se logged hai. Update karna hai?".format(coach_str)
    elif result == "error":
        return "❌ Kuch problem aayi. Dobara try karo ya /help type karo."
    return "✅ Done!"


# ── Groq with retry ───────────────────────────────────────────

async def _groq_parse_with_retry(text: str, history: list = None,
                                  max_retries: int = 3) -> dict:
    """Groq call with exponential backoff on rate-limit (429) errors."""
    for attempt in range(max_retries):
        try:
            return await _groq_parse(text, history)
        except Exception as e:
            err = str(e)
            if "429" in err and attempt < max_retries - 1:
                wait = 2 ** attempt          # 1s, 2s, 4s
                print("Groq 429 -- retrying in {}s (attempt {})".format(wait, attempt + 1))
                await asyncio.sleep(wait)
            else:
                print("Groq error (regex fallback): {}".format(e))
                return _regex_parse(text)
    return _regex_parse(text)


async def _groq_parse(text: str, history: list = None) -> dict:
    """Single Groq API call -- returns parsed dict."""
    today_str = date.today().isoformat()
    system_prompt = _SYSTEM_PROMPT + "TODAY = {}\n".format(today_str)

    messages = [{"role": "system", "content": system_prompt}]
    if history:
        messages.extend(history[-6:])   # last 3 exchanges
    messages.append({"role": "user", "content": text})

    response = await _groq_client.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=0.1,
        max_tokens=300,
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content.strip()
    # Strip markdown fences if model wraps anyway
    raw = re.sub(r"^```(?:json)?\n?", "", raw).strip()
    raw = re.sub(r"\n?```$", "", raw).strip()

    result = json.loads(raw)
    result.setdefault("intent", "unknown")
    result.setdefault("coaches", [])
    result.setdefault("activity_ref", None)
    result.setdefault("worker_names", [])
    result.setdefault("status", None)
    result.setdefault("work_date", today_str)
    result.setdefault("measured_values", {})
    result.setdefault("remarks", None)
    result["_source"] = "groq"
    return result


# ── Regex fallback ─────────────────────────────────────────────

def _regex_parse(text: str) -> dict:
    """Lightweight regex parser -- fallback when Groq unavailable."""
    text_lower = text.lower()
    today      = date.today().isoformat()

    # Intent detection
    intent = "unknown"
    if any(w in text_lower for w in [
        "done", "complete", "ho gaya", "ho gayi", "kar diya", "kiya",
        "finish", "khatam", "check kiya", "liya", "hua", "ho gyi",
        "mila", "mili", "mile", "maap", "measurement", "inspect",
    ]):
        intent = "update_work"
    elif any(w in text_lower for w in [
        "status", "progress", "kitna", "kya hua", "summary", "kitni",
    ]):
        intent = "query_status"
    elif any(w in text_lower for w in [
        "next", "aage", "kya karna", "kaunsa", "agli", "next activity",
    ]):
        intent = "query_next"
    elif any(w in text_lower for w in [
        "report", "excel", "pdf", "bhejo", "download",
    ]):
        intent = "request_report"

    # Coach extraction
    coaches = re.findall(r'\b(C(?:1[0-4]|[1-9])|E[12])\b', text, re.IGNORECASE)
    coaches = list(dict.fromkeys(c.upper() for c in coaches))  # dedupe
    if not coaches and any(w in text_lower for w in ["all", "sabhi", "sab", "poora", "sare"]):
        coaches = ["all"]

    # Worker names (Capitalized words, filter out common non-names)
    skip_words = {
        "All", "Done", "Check", "Coach", "Carbon", "Strip", "VCB",
        "AC", "Ok", "No", "Yes", "Main", "Aaj", "Kal", "Mere",
    }
    name_matches = re.findall(r'\b([A-Z][a-z]{2,}(?:\s[A-Z][a-z]+)?)\b', text)
    worker_names = [n for n in name_matches if n not in skip_words][:3]

    # Status
    status = None
    if intent == "update_work":
        status = "done"
    if any(w in text_lower for w in ["issue", "problem", "kharab", "fault", "dikkat", "condemn"]):
        status = "issue"
    if any(w in text_lower for w in ["partial", "kuch", "half", "adha"]):
        status = "partial"

    # Date
    work_date = today
    if "parso" in text_lower:
        work_date = (date.today() - timedelta(days=2)).isoformat()
    elif "kal" in text_lower or "yesterday" in text_lower:
        work_date = (date.today() - timedelta(days=1)).isoformat()

    # Measurements -- only if unit suffix present (mm, kg, ppm, %, bar)
    meas_vals = {}
    for m in re.finditer(r'(\d+(?:\.\d+)?)\s*(mm|kg|ppm|%|bar)', text_lower):
        val = float(m.group(1))
        if 0 < val < 10000 and coaches:
            meas_vals[coaches[0]] = val   # assign to first coach

    return {
        "intent":          intent,
        "coaches":         coaches,
        "activity_ref":    None,
        "worker_names":    worker_names,
        "status":          status,
        "work_date":       work_date,
        "measured_values": meas_vals,
        "remarks":         None,
        "_source":         "regex",
    }

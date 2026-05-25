"""
VB20176 Bot — Central Configuration
All constants, env vars, and shared data in one place.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

# ── Telegram ──────────────────────────────────────────────────
BOT_TOKEN           = os.environ["TELEGRAM_BOT_TOKEN"]
SUPERVISOR_GROUP_ID = int(os.environ.get("SUPERVISOR_GROUP_ID", "0"))
WEBHOOK_URL         = os.environ.get("WEBHOOK_URL", "")
PORT                = int(os.environ.get("PORT", "8080"))
# If MINIAPP_URL not set, derive it from WEBHOOK_URL (same Railway deployment)
_webhook            = os.environ.get("WEBHOOK_URL", "")
MINIAPP_URL         = os.environ.get("MINIAPP_URL", "") or \
                      (_webhook.rstrip("/") + "/miniapp" if _webhook else "")

# ── Supabase ──────────────────────────────────────────────────
SUPABASE_URL         = os.environ["SUPABASE_URL"]
SUPABASE_ANON_KEY    = os.environ["SUPABASE_ANON_KEY"]
SUPABASE_SERVICE_KEY = os.environ["SUPABASE_SERVICE_KEY"]

# ── Groq ──────────────────────────────────────────────────────
GROQ_API_KEY  = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL    = "llama-3.3-70b-versatile"

# ── Trainset constants ────────────────────────────────────────
TRAINSET     = "VB20176"
RAKE_NO      = "Rake 42"
DEPOT        = "AGC Depot"
RAILWAY      = "North Central Railway"

ALL_COACHES  = ["C1","C2","C3","C4","C5","C6","C7","E1","E2",
                "C8","C9","C10","C11","C12","C13","C14"]

TC_COACHES   = ["C3","C6","C9","C12"]      # Transformer coaches (pantograph)
MC_COACHES   = ["C2","C4","C5","C7","C8","C10","C11","C13"]   # Motor coaches
DTC_COACHES  = ["C1","E2"]                 # Driver Trailer
NDTC_COACHES = ["E1","C14"]               # Non-Driver Trailer

COACH_TYPE = {
    "C1":"DTC","C2":"MC1","C3":"TC","C4":"MC2","C5":"MC1","C6":"TC",
    "C7":"MC2","E1":"NDTC","E2":"DTC","C8":"MC1","C9":"TC","C10":"MC2",
    "C11":"MC1","C12":"TC","C13":"MC2","C14":"NDTC"
}

# ── Conversation states ───────────────────────────────────────
# Registration
REG_NAME        = 1
REG_DESIGNATION = 2

# Work logging (inline flow)
LOG_WORKERS     = 10
LOG_REMARKS     = 11
LOG_COACHES     = 12

# ── Session timeout ───────────────────────────────────────────
SESSION_TIMEOUT_HOURS = 4

# ── Valid designations ────────────────────────────────────────
VALID_DESIGNATIONS = ["SSE", "JE", "Tech", "Technician"]

# ── Emoji shortcuts ───────────────────────────────────────────
E_DONE    = "✅"
E_ISSUE   = "⚠️"
E_FLAG    = "🚨"
E_CHART   = "📊"
E_FORM    = "📋"
E_SKIP    = "⏭️"
E_NEXT    = "➡️"
E_PENDING = "🕐"
E_COACH   = "🚃"
E_WORKER  = "👷"

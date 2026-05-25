"""
VB20176 Bot — Supabase Service Layer
All database read/write operations in one place.
Bot handlers call these functions — never touch Supabase directly.
"""

import asyncio
from datetime import date
from typing import Optional
from supabase import create_client, Client
from config import SUPABASE_URL, SUPABASE_SERVICE_KEY

# Single client instance (sync — wrapped in asyncio.to_thread where needed)
_client: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


def _db() -> Client:
    return _client


# ════════════════════════════════════════════════════════════
# WORKERS
# ════════════════════════════════════════════════════════════

async def get_worker(telegram_id: int) -> Optional[dict]:
    """Fetch worker by Telegram ID. Returns None if not registered."""
    def _call():
        res = _db().table("workers").select("*").eq("telegram_id", telegram_id).execute()
        return res.data[0] if res.data else None
    return await asyncio.to_thread(_call)


async def register_worker(telegram_id: int, name: str, designation: str) -> dict:
    """Register a new worker or update existing."""
    def _call():
        res = _db().table("workers").upsert({
            "telegram_id":  telegram_id,
            "name":         name.strip(),
            "designation":  designation.upper(),
            "is_active":    True,
        }, on_conflict="telegram_id").execute()
        return res.data[0]
    return await asyncio.to_thread(_call)


async def get_all_workers() -> list:
    def _call():
        return _db().table("workers").select("*").eq("is_active", True).execute().data
    return await asyncio.to_thread(_call)


# ════════════════════════════════════════════════════════════
# ACTIVITIES
# ════════════════════════════════════════════════════════════

async def get_activity(activity_id: int) -> Optional[dict]:
    """Fetch single activity by ID."""
    def _call():
        res = _db().table("activities").select("*, schedule_sections(section_name, system_oem)") \
            .eq("activity_id", activity_id).single().execute()
        return res.data
    return await asyncio.to_thread(_call)


async def get_next_pending_activity(coach_no: Optional[str] = None,
                                    schedule_type: Optional[str] = None) -> Optional[dict]:
    """
    Find the next activity that hasn't been logged as 'done' yet.
    Optionally filter by coach or schedule type.
    """
    def _call():
        # Get all done activity IDs for this coach/all coaches
        done_query = _db().table("work_log").select("activity_id").eq("status", "done")
        if coach_no:
            done_query = done_query.eq("coach_no", coach_no)
        done_res = done_query.execute()
        done_ids = [r["activity_id"] for r in (done_res.data or [])]

        # Query activities not in done_ids
        q = _db().table("activities").select(
            "activity_id, schedule_type, item_no, activity_description, "
            "activity_type, value_required, form_title, input_type, unit, "
            "min_value, max_value, eligible_coaches, eligible_coach_types, "
            "schedule_sections(section_name)"
        ).eq("is_active", True)

        if coach_no:
            q = q.contains("eligible_coaches", [coach_no])
        if schedule_type:
            q = q.eq("schedule_type", schedule_type)
        if done_ids:
            q = q.not_.in_("activity_id", done_ids)

        q = q.order("schedule_type").order("sequence_no").limit(1)
        res = q.execute()
        return res.data[0] if res.data else None

    return await asyncio.to_thread(_call)


async def get_pending_activities_for_coach(coach_no: str, limit: int = 10) -> list:
    """List pending activities for a specific coach."""
    def _call():
        done_res = _db().table("work_log").select("activity_id") \
            .eq("coach_no", coach_no).eq("status", "done").execute()
        done_ids = [r["activity_id"] for r in (done_res.data or [])]

        q = _db().table("activities").select(
            "activity_id, schedule_type, item_no, activity_description, "
            "activity_type, value_required, eligible_coaches, "
            "schedule_sections(section_name)"
        ).eq("is_active", True).contains("eligible_coaches", [coach_no])

        if done_ids:
            q = q.not_.in_("activity_id", done_ids)

        return q.order("sequence_no").limit(limit).execute().data

    return await asyncio.to_thread(_call)


async def search_activities(query: str, schedule_type: Optional[str] = None) -> list:
    """Full-text search on activity descriptions."""
    def _call():
        q = _db().table("activities").select(
            "activity_id, schedule_type, item_no, activity_description, "
            "eligible_coaches, value_required, schedule_sections(section_name)"
        ).ilike("activity_description", f"%{query}%").eq("is_active", True)
        if schedule_type:
            q = q.eq("schedule_type", schedule_type)
        return q.limit(5).execute().data
    return await asyncio.to_thread(_call)


async def get_measurement_activities() -> list:
    """All activities where value_required = True."""
    def _call():
        return _db().table("activities").select(
            "activity_id, form_title, unit, min_value, max_value, "
            "input_type, eligible_coaches, measurement_parameters"
        ).eq("value_required", True).eq("is_active", True).execute().data
    return await asyncio.to_thread(_call)


# ════════════════════════════════════════════════════════════
# WORK LOG
# ════════════════════════════════════════════════════════════

async def check_duplicate(activity_id: int, coach_no: str,
                           work_date: str) -> Optional[dict]:
    """Check if this activity was already logged for this coach today."""
    def _call():
        res = _db().table("work_log").select("log_id, status, logged_at") \
            .eq("activity_id", activity_id) \
            .eq("coach_no", coach_no) \
            .eq("work_date", work_date).execute()
        return res.data[0] if res.data else None
    return await asyncio.to_thread(_call)


async def log_work(
    activity_id:      int,
    coach_no:         str,
    worker_id:        int,
    worker_names:     list,
    status:           str,
    work_date:        str,
    measured_value:   Optional[float] = None,
    measurement_data: Optional[list]  = None,
    pass_fail:        Optional[bool]  = None,
    is_flagged:       bool = False,
    flag_reason:      Optional[str]  = None,
    abnormality:      Optional[str]  = None,
    remarks:          Optional[str]  = None,
    session_id:       Optional[int]  = None,
) -> dict:
    """Insert or update a work_log entry."""
    def _call():
        payload = {
            "activity_id":       activity_id,
            "coach_no":          coach_no,
            "worker_ids":        [worker_id],
            "worker_names":      worker_names,
            "status":            status,
            "work_date":         work_date,
            "measured_value":    measured_value,
            "measurement_data":  measurement_data,
            "pass_fail":         pass_fail,
            "is_flagged":        is_flagged,
            "flag_reason":       flag_reason,
            "abnormality_noted": abnormality,
            "remarks":           remarks,
            "session_id":        session_id,
        }
        res = _db().table("work_log").upsert(
            payload, on_conflict="activity_id,coach_no,work_date"
        ).execute()
        return res.data[0]
    return await asyncio.to_thread(_call)


async def batch_log_work(entries: list) -> list:
    """
    Insert multiple work_log entries at once.
    entries = list of dicts with same keys as log_work params.
    """
    def _call():
        res = _db().table("work_log").upsert(
            entries, on_conflict="activity_id,coach_no,work_date"
        ).execute()
        return res.data
    return await asyncio.to_thread(_call)


async def add_photo_to_log(log_id: int, photo_url: str,
                            telegram_file_id: str) -> None:
    """Append photo URL to an existing work_log entry."""
    def _call():
        # Fetch current arrays first
        existing = _db().table("work_log").select(
            "photo_urls, telegram_file_ids"
        ).eq("log_id", log_id).single().execute().data

        urls    = (existing.get("photo_urls") or []) + [photo_url]
        tg_ids  = (existing.get("telegram_file_ids") or []) + [telegram_file_id]

        _db().table("work_log").update({
            "photo_urls":         urls,
            "telegram_file_ids":  tg_ids,
        }).eq("log_id", log_id).execute()

    await asyncio.to_thread(_call)


async def get_flagged_items(limit: int = 20) -> list:
    def _call():
        return _db().table("work_log").select(
            "log_id, coach_no, work_date, measured_value, flag_reason, "
            "abnormality_noted, worker_names, "
            "activities(activity_description, form_title, unit)"
        ).eq("is_flagged", True).order("logged_at", desc=True).limit(limit).execute().data
    return await asyncio.to_thread(_call)


# ════════════════════════════════════════════════════════════
# PROGRESS
# ════════════════════════════════════════════════════════════

async def get_coach_progress(coach_no: str) -> Optional[dict]:
    def _call():
        res = _db().table("coach_progress").select("*") \
            .eq("coach_no", coach_no).single().execute()
        return res.data
    return await asyncio.to_thread(_call)


async def get_all_coach_progress() -> list:
    def _call():
        return _db().table("coach_progress").select(
            "*, coach_master(coach_type)"
        ).order("coach_no").execute().data
    return await asyncio.to_thread(_call)


async def refresh_coach_progress(coach_no: str) -> None:
    """Recalculate and update progress for one coach."""
    def _call():
        _db().rpc("refresh_coach_progress", {"p_coach_no": coach_no}).execute()
    await asyncio.to_thread(_call)


async def get_overall_stats() -> dict:
    """Summary stats across all coaches."""
    def _call():
        prog = _db().table("coach_progress").select(
            "total_activities, completed, flagged"
        ).execute().data

        total     = sum(r["total_activities"] for r in prog)
        completed = sum(r["completed"] for r in prog)
        flagged   = sum(r["flagged"] for r in prog)
        pct       = round((completed / total * 100), 1) if total else 0

        return {
            "total":     total,
            "completed": completed,
            "pending":   total - completed,
            "flagged":   flagged,
            "pct":       pct,
        }
    return await asyncio.to_thread(_call)


async def get_today_stats() -> dict:
    """Activities logged today across all workers."""
    def _call():
        today = date.today().isoformat()
        res = _db().table("work_log").select(
            "log_id, coach_no, status, worker_names, is_flagged"
        ).eq("work_date", today).execute()
        rows = res.data or []
        return {
            "logged_today": len(rows),
            "done_today":   sum(1 for r in rows if r["status"] == "done"),
            "issues_today": sum(1 for r in rows if r["status"] == "issue"),
            "flagged_today": sum(1 for r in rows if r["is_flagged"]),
        }
    return await asyncio.to_thread(_call)


# ════════════════════════════════════════════════════════════
# SUPABASE STORAGE — Photo upload
# ════════════════════════════════════════════════════════════

async def upload_photo(coach_no: str, activity_id: int,
                        filename: str, file_bytes: bytes) -> str:
    """Upload photo to Supabase Storage. Returns public URL."""
    from datetime import datetime
    def _call():
        ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = f"vb20176/{coach_no}/{activity_id}/{ts}_{filename}"
        _db().storage.from_("maintenance-photos").upload(
            path, file_bytes, {"content-type": "image/jpeg"}
        )
        # Get signed URL (valid 1 year)
        url_res = _db().storage.from_("maintenance-photos").create_signed_url(
            path, expires_in=31536000
        )
        return url_res.get("signedURL", path)
    return await asyncio.to_thread(_call)

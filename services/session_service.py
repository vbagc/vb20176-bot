"""
VB20176 Bot — Session Service
Manages per-user conversation state in Supabase work_sessions table.
Session state is a JSON blob that persists across messages.
"""

import asyncio
from typing import Optional
from supabase import create_client, Client
from config import SUPABASE_URL, SUPABASE_SERVICE_KEY

_client: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


def _db() -> Client:
    return _client


async def get_active_session(telegram_id: int) -> Optional[dict]:
    """Get the current active session for this user."""
    def _call():
        res = _db().table("work_sessions").select("*") \
            .eq("telegram_id", telegram_id) \
            .eq("is_active", True) \
            .order("started_at", desc=True) \
            .limit(1).execute()
        return res.data[0] if res.data else None
    return await asyncio.to_thread(_call)


async def create_session(telegram_id: int, worker_id: int) -> dict:
    """Create a new session for this user (closes previous if any)."""
    def _call():
        # Close old sessions
        _db().table("work_sessions").update({"is_active": False}) \
            .eq("telegram_id", telegram_id).eq("is_active", True).execute()
        # Create new
        res = _db().table("work_sessions").insert({
            "telegram_id":   telegram_id,
            "worker_id":     worker_id,
            "session_state": {},
            "is_active":     True,
        }).execute()
        return res.data[0]
    return await asyncio.to_thread(_call)


async def get_state(telegram_id: int) -> dict:
    """Get session_state dict. Returns {} if no active session."""
    session = await get_active_session(telegram_id)
    return session.get("session_state", {}) if session else {}


async def set_state(telegram_id: int, state: dict) -> None:
    """Overwrite session_state for active session."""
    def _call():
        _db().table("work_sessions").update({
            "session_state": state,
            "last_active":   "now()",
        }).eq("telegram_id", telegram_id).eq("is_active", True).execute()
    await asyncio.to_thread(_call)


async def update_state(telegram_id: int, updates: dict) -> None:
    """Merge updates into existing session_state."""
    current = await get_state(telegram_id)
    current.update(updates)
    await set_state(telegram_id, current)


async def clear_state(telegram_id: int) -> None:
    """Reset session_state to empty (keeps session active)."""
    await set_state(telegram_id, {})


async def close_session(telegram_id: int) -> None:
    """Mark session as inactive."""
    def _call():
        _db().table("work_sessions").update({"is_active": False}) \
            .eq("telegram_id", telegram_id).eq("is_active", True).execute()
    await asyncio.to_thread(_call)


async def cleanup_old_sessions() -> None:
    """Close sessions inactive for > 4 hours. Called periodically."""
    def _call():
        _db().rpc("cleanup_old_sessions", {}).execute()
        # Fallback SQL if RPC not set up:
        # UPDATE work_sessions SET is_active=FALSE
        # WHERE is_active=TRUE AND last_active < NOW() - INTERVAL '4 hours'
    await asyncio.to_thread(_call)


async def get_session_id(telegram_id: int) -> Optional[int]:
    """Get session_id for the active session."""
    session = await get_active_session(telegram_id)
    return session["session_id"] if session else None

"""
VB20176 Bot -- Scheduler Service (Phase 5)
APScheduler jobs:
  - Daily 18:00 IST: post progress summary to supervisor group
  - Every hour:      cleanup timed-out sessions
"""

import pytz
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

IST = pytz.timezone("Asia/Kolkata")

_scheduler = AsyncIOScheduler(timezone=IST)


def start_scheduler(app) -> None:
    """
    Start all scheduled jobs.
    Call this from main.py AFTER build_application() and BEFORE run_webhook/run_polling.

    Args:
        app: The telegram.ext.Application instance (gives us app.bot)
    """
    # Daily summary at 18:00 IST
    _scheduler.add_job(
        func=_daily_summary_job,
        trigger=CronTrigger(hour=18, minute=0, timezone=IST),
        args=[app],
        id="daily_summary",
        replace_existing=True,
        misfire_grace_time=300,   # 5 min grace if bot was briefly down
    )

    # Hourly session cleanup
    _scheduler.add_job(
        func=_cleanup_sessions_job,
        trigger=CronTrigger(minute=0, timezone=IST),
        id="cleanup_sessions",
        replace_existing=True,
        misfire_grace_time=60,
    )

    _scheduler.start()
    print("[Scheduler] Started -- daily summary at 18:00 IST, cleanup every hour")


# ── Job: Daily 18:00 IST progress summary ─────────────────────

async def _daily_summary_job(app) -> None:
    """Post daily progress summary to supervisor group."""
    from config import SUPERVISOR_GROUP_ID
    from services import supabase_service as db
    from services.report_service import format_overall_report
    from datetime import date

    if not SUPERVISOR_GROUP_ID:
        print("[Scheduler] daily_summary: SUPERVISOR_GROUP_ID not set, skipping")
        return

    try:
        stats      = await db.get_overall_stats()
        today_stat = await db.get_today_stats()
        all_prog   = await db.get_all_coach_progress()

        header = (
            "*VB20176 -- Daily Progress Update*\n"
            "_{date}_\n\n"
        ).format(date=date.today().strftime("%d %b %Y"))

        body = format_overall_report(stats, today_stat, all_prog)

        await app.bot.send_message(
            chat_id=SUPERVISOR_GROUP_ID,
            text=header + body,
            parse_mode="Markdown",
        )
        print("[Scheduler] daily_summary sent to group {}".format(SUPERVISOR_GROUP_ID))

    except Exception as e:
        print("[Scheduler] daily_summary ERROR: {}".format(e))


# ── Job: Hourly session cleanup ────────────────────────────────

async def _cleanup_sessions_job() -> None:
    """Mark timed-out sessions (>4 hours inactive) as inactive."""
    from services import session_service as sess

    try:
        await sess.cleanup_old_sessions()
        print("[Scheduler] cleanup_sessions: done")
    except Exception as e:
        print("[Scheduler] cleanup_sessions ERROR: {}".format(e))

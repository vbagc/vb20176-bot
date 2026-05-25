"""
VB20176 Bot — Callback Handler
Handles all inline button presses.

Callback data format:
  don:{aid}           — Done (ask coaches)
  pss:{aid}           — Pass (pass/fail activity)
  fal:{aid}           — Fail (pass/fail activity)
  iss:{aid}           — Issue found
  skp:{aid}           — Skip
  cch:{aid}:all       — Coach choice: all coaches
  cch:{aid}:sel       — Coach choice: select specific
  cch:{aid}:{coach}   — Single coach selected
  wrk:{aid}:{coaches} — Workers confirmed, ask names
  nxt                 — Show next activity
"""

from datetime import date
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from config import (ALL_COACHES, SUPERVISOR_GROUP_ID, MINIAPP_URL,
                    E_DONE, E_ISSUE, E_NEXT, E_COACH)
import services.supabase_service as db
import services.session_service  as sess
import services.report_service   as rpt


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data   = query.data
    tg_id  = update.effective_user.id
    worker = await db.get_worker(tg_id)

    if not worker:
        await query.message.reply_text("Pehle /register karo.")
        return

    parts = data.split(":")

    # ── Done button ───────────────────────────────────────────
    if parts[0] == "don":
        aid = int(parts[1])
        await _ask_coach_selection(query, aid, "done")

    # ── Pass / Fail buttons ───────────────────────────────────
    elif parts[0] in ("pss", "fal"):
        aid       = int(parts[1])
        pass_fail = parts[0] == "pss"
        await _ask_coach_selection(query, aid, "pass_fail", pass_fail=pass_fail)

    # ── Issue button ──────────────────────────────────────────
    elif parts[0] == "iss":
        aid = int(parts[1])
        await _ask_coach_selection(query, aid, "issue")

    # ── Skip button ───────────────────────────────────────────
    elif parts[0] == "skp":
        await query.message.edit_text("⏭️ Skip ho gaya. Agli activity:")
        await _send_next_activity(query.message, tg_id)

    # ── Coach selection ───────────────────────────────────────
    elif parts[0] == "cch":
        aid    = int(parts[1])
        choice = parts[2]
        state  = await sess.get_state(tg_id)
        status = state.get("pending_status", "done")

        if choice == "all":
            # Mark done for all eligible coaches
            activity = await db.get_activity(aid)
            coaches  = activity.get("eligible_coaches", ALL_COACHES)
            await sess.update_state(tg_id, {
                "pending_activity_id": aid,
                "selected_coaches":    coaches,
                "pending_status":      status,
                "flow":                "ask_workers",
            })
            await query.message.edit_text(
                f"✅ *Sabhi {len(coaches)} coaches* select ho gaye.\n\n"
                f"*Kaunse workers ne yeh kaam kiya?*\n"
                f"(naam type karo, comma se alag karo — ya /skip)",
                parse_mode=ParseMode.MARKDOWN
            )

        elif choice == "sel":
            # Show individual coach buttons
            activity = await db.get_activity(aid)
            coaches  = activity.get("eligible_coaches", ALL_COACHES)
            buttons  = []
            row      = []
            for i, c in enumerate(coaches):
                row.append(InlineKeyboardButton(c, callback_data=f"cch:{aid}:{c}"))
                if len(row) == 4:
                    buttons.append(row)
                    row = []
            if row:
                buttons.append(row)
            buttons.append([InlineKeyboardButton("✅ Select All", callback_data=f"cch:{aid}:all")])

            await query.message.edit_text(
                "Kaunsa coach? Select karo:",
                reply_markup=InlineKeyboardMarkup(buttons)
            )

        else:
            # Single coach selected
            coach_no = choice
            await sess.update_state(tg_id, {
                "pending_activity_id": aid,
                "selected_coaches":    [coach_no],
                "pending_status":      status,
                "flow":                "ask_workers",
            })
            await query.message.edit_text(
                f"*Coach {coach_no}* select ho gaya.\n\n"
                f"*Kaunse workers ne yeh kaam kiya?*\n"
                f"(naam type karo — ya /skip)",
                parse_mode=ParseMode.MARKDOWN
            )

    # ── Next activity shortcut ────────────────────────────────
    elif parts[0] == "nxt":
        await _send_next_activity(query.message, tg_id)


# ── Helpers ───────────────────────────────────────────────────

async def _ask_coach_selection(query, aid: int, status: str,
                                pass_fail: bool = None):
    """After Done/Issue pressed, ask which coaches."""
    activity = await db.get_activity(aid)
    coaches  = activity.get("eligible_coaches", [])
    tg_id    = query.from_user.id

    await sess.update_state(tg_id, {
        "pending_activity_id": aid,
        "pending_status":      status,
        "pending_pass_fail":   pass_fail,
        "flow":                "ask_coaches",
    })

    keyboard = [
        [InlineKeyboardButton(f"🚃 Sabhi {len(coaches)} Coaches",
                              callback_data=f"cch:{aid}:all")],
        [InlineKeyboardButton("Specific Coach Select Karo",
                              callback_data=f"cch:{aid}:sel")],
    ]
    icon = "✅" if status == "done" else ("⚠️" if status == "issue" else "")
    await query.message.edit_text(
        f"{icon} *{status.upper()}* — Kis coach mein kaam hua?",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def _send_next_activity(message, tg_id: int):
    """Fetch and display the next pending activity."""
    from handlers.command_handler import _build_activity_keyboard
    import services.report_service as rpt

    activity = await db.get_next_pending_activity()
    if not activity:
        await message.reply_text(
            "🎉 *Sab kuch complete ho gaya!*",
            parse_mode=ParseMode.MARKDOWN
        )
        return

    await sess.update_state(tg_id, {
        "current_activity_id": activity["activity_id"],
        "current_coaches":     activity.get("eligible_coaches", []),
        "flow":                "activity_shown",
    })

    msg, _ = rpt.format_activity_message(activity)
    kb     = _build_activity_keyboard(activity)
    await message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(kb)
    )


async def save_work_from_state(tg_id: int, worker: dict,
                                worker_names: list, remarks: str = None,
                                bot=None) -> int:
    """
    Called after worker names are collected.
    Saves work_log for all selected coaches.
    Returns count of entries saved.

    Args:
        bot: context.bot instance (optional) -- used to post to supervisor group
    """
    state    = await sess.get_state(tg_id)
    aid      = state.get("pending_activity_id")
    coaches  = state.get("selected_coaches", [])
    status   = state.get("pending_status", "done")
    pf       = state.get("pending_pass_fail")
    today    = date.today().isoformat()
    sid      = await sess.get_session_id(tg_id)

    if not aid or not coaches:
        return 0

    activity = await db.get_activity(aid)
    entries  = []
    for coach in coaches:
        entries.append({
            "activity_id":  aid,
            "coach_no":     coach,
            "worker_ids":   [worker["worker_id"]],
            "worker_names": worker_names,
            "status":       status,
            "work_date":    today,
            "pass_fail":    pf,
            "remarks":      remarks,
            "session_id":   sid,
        })

    await db.batch_log_work(entries)

    # Refresh progress for each affected coach
    for coach in coaches:
        await db.refresh_coach_progress(coach)

    # Post update to supervisor group (uses context.bot passed from handler)
    if bot and SUPERVISOR_GROUP_ID:
        try:
            summary = rpt.format_batch_summary(entries, activity, worker_names)
            await bot.send_message(
                SUPERVISOR_GROUP_ID, summary, parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            print("Supervisor group post failed: {}".format(e))

    await sess.update_state(tg_id, {"flow": "idle"})
    return len(entries)

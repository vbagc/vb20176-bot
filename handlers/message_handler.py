"""
VB20176 Bot — Message Handler
Handles all free-text messages and Mini App data submissions.
Phase 2: session state machine + basic regex parsing.
Phase 3: Groq LLM replaces regex for natural language understanding.
Phase 4: handle_web_app_data receives Mini App form submissions.
"""

import json
from datetime import date
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

import services.supabase_service as db
import services.session_service  as sess
import services.groq_service     as groq
from handlers.callback_handler   import save_work_from_state, _send_next_activity
from config import ALL_COACHES, SUPERVISOR_GROUP_ID


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Main entry point for all text messages."""
    text  = update.message.text.strip()
    tg_id = update.effective_user.id

    # Ignore /skip shortcut text
    if text.lower() in ("/skip", "skip"):
        await sess.update_state(tg_id, {"flow": "idle"})
        await _send_next_activity(update.message, tg_id)
        return

    worker = await db.get_worker(tg_id)
    if not worker:
        await update.message.reply_text(
            "Pehle /register karo phir baat karte hain! 😊"
        )
        return

    state = await sess.get_state(tg_id)
    flow  = state.get("flow", "idle")

    # ── State machine — handle conversation flows ─────────────
    if flow == "ask_workers":
        await _handle_worker_names(update, context, worker, state, text)
        return

    if flow == "ask_remarks":
        await _handle_remarks(update, context, worker, state, text)
        return

    # ── No active flow — parse as natural language ────────────
    await _handle_natural_language(update, context, worker, text)


async def _handle_worker_names(update, context, worker, state, text):
    """User is providing worker names after selecting coaches."""
    tg_id = update.effective_user.id

    # Parse comma-separated names
    names = [n.strip() for n in text.replace("aur", ",").split(",") if n.strip()]
    # Always include the worker themselves if not mentioned
    if worker["name"] not in names:
        names.insert(0, worker["name"])

    await sess.update_state(tg_id, {
        "worker_names": names,
        "flow":         "ask_remarks",
    })

    coaches = state.get("selected_coaches", [])
    await update.message.reply_text(
        f"👷 *Workers:* {', '.join(names)}\n"
        f"🚃 *Coaches:* {', '.join(coaches)}\n\n"
        f"Koi remarks ya abnormality? "
        f"(Type karo ya 'no' likho aur Enter dabao)",
        parse_mode=ParseMode.MARKDOWN
    )


async def _handle_remarks(update, context, worker, state, text):
    """User is providing remarks — final step before saving."""
    tg_id   = update.effective_user.id
    remarks = None if text.lower() in ("no", "nahi", "n", "none", "-") else text

    worker_names = state.get("worker_names", [worker["name"]])
    count        = await save_work_from_state(
        tg_id, worker, worker_names, remarks, bot=context.bot
    )
    coaches      = state.get("selected_coaches", [])
    status       = state.get("pending_status", "done")

    icon = "✅" if status == "done" else "⚠️"
    await update.message.reply_text(
        f"{icon} *Save ho gaya!*\n"
        f"{count} entries logged for: {', '.join(coaches)}\n\n"
        f"Agli activity dikhao?",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("➡️ Agli Activity", callback_data="nxt"),
        ]])
    )


async def _handle_natural_language(update, context, worker, text):
    """
    Parse free-form Hinglish message with Groq (Phase 3) or regex (Phase 2).
    """
    tg_id = update.effective_user.id

    # ── Phase 3: Retrieve conversation history for Groq context ──
    state   = await sess.get_state(tg_id)
    history = state.get("chat_history", [])   # list of {role, content} dicts

    # Parse with Groq (or regex fallback)
    parsed = await groq.parse_message(text, conversation_history=history)
    intent = parsed.get("intent", "unknown")

    # Save this message to history (keep last 6 messages = 3 exchanges)
    history.append({"role": "user", "content": text})
    history = history[-6:]
    await sess.update_state(tg_id, {"chat_history": history})

    # ── update_work intent ────────────────────────────────────
    if intent == "update_work":
        coaches     = parsed.get("coaches", [])
        status      = parsed.get("status", "done")
        act_ref     = parsed.get("activity_ref")
        work_names  = parsed.get("worker_names", [worker["name"]])
        work_date   = parsed.get("work_date", date.today().isoformat())

        # Expand "all"
        if "all" in coaches:
            coaches = ALL_COACHES

        # Find activity
        activity = None
        if act_ref:
            results = await db.search_activities(act_ref)
            if results:
                activity = results[0]

        if not activity:
            state = await sess.get_state(tg_id)
            aid   = state.get("current_activity_id")
            if aid:
                activity = await db.get_activity(aid)

        if not activity:
            await update.message.reply_text(
                "Kaunsi activity ki baat kar rahe ho? "
                "/next se activity select karo phir Done dabao.",
            )
            return

        if not coaches:
            # Ask which coaches
            await sess.update_state(tg_id, {
                "pending_activity_id": activity["activity_id"],
                "pending_status":      status,
                "worker_names":        work_names,
                "flow":                "ask_coaches",
            })
            eligible = activity.get("eligible_coaches", ALL_COACHES)
            keyboard = [[
                InlineKeyboardButton(
                    f"Sabhi {len(eligible)} Coaches",
                    callback_data=f"cch:{activity['activity_id']}:all"
                ),
                InlineKeyboardButton(
                    "Select Karo",
                    callback_data=f"cch:{activity['activity_id']}:sel"
                ),
            ]]
            await update.message.reply_text(
                f"*{activity['activity_description'][:60]}...*\n\n"
                f"Kis coach mein kaam hua?",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return

        # Save directly if we have all info
        today = date.today().isoformat()
        entries = [{
            "activity_id":  activity["activity_id"],
            "coach_no":     c,
            "worker_ids":   [worker["worker_id"]],
            "worker_names": work_names if work_names else [worker["name"]],
            "status":       status,
            "work_date":    work_date,
        } for c in coaches if c in (activity.get("eligible_coaches") or ALL_COACHES)]

        if entries:
            await db.batch_log_work(entries)
            for c in coaches:
                await db.refresh_coach_progress(c)

            icon = "✅" if status == "done" else "⚠️"
            await update.message.reply_text(
                f"{icon} *{len(entries)} entries save ho gayi!*\n"
                f"Coaches: {', '.join(coaches)}\n",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("➡️ Agli Activity", callback_data="nxt")
                ]])
            )
        else:
            await update.message.reply_text(
                "⚠️ Yeh coaches is activity k liye eligible nahi hain."
            )

    # ── Status queries ────────────────────────────────────────
    elif intent == "query_status":
        from handlers.command_handler import status_command
        await status_command(update, context)

    elif intent == "query_next":
        from handlers.command_handler import next_command
        await next_command(update, context)

    elif intent == "request_report":
        from handlers.command_handler import report_command
        await report_command(update, context)

    # ── Unknown ───────────────────────────────────────────────
    else:
        await update.message.reply_text(
            "Samajh nahi aaya. 😅\n\n"
            "Try karo:\n"
            "• /next — Agli activity\n"
            "• /status — Progress dekho\n"
            "• /help — Saare commands",
        )


# ════════════════════════════════════════════════════════════
# Phase 4 — Mini App data handler
# ════════════════════════════════════════════════════════════

async def handle_web_app_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Receives JSON from Mini App after user submits the form.
    Data format:
      {
        "activity_id": "E-27",
        "readings": {
          "C3": {"pH": 8.9, "TDS": 1400, "Glycol": 32},
          "C6": {"pH": 9.1, "TDS": 1200, "Glycol": 35}
        }
      }
    """
    tg_id = update.effective_user.id

    # Parse the JSON payload from Mini App
    try:
        raw  = update.effective_message.web_app_data.data
        data = json.loads(raw)
    except Exception as e:
        await update.message.reply_text("❌ Form data parse nahi ho saka. Dobara try karo.")
        return

    activity_id = data.get("activity_id")
    readings    = data.get("readings", {})   # {coach: {param: value}}

    if not activity_id or not readings:
        await update.message.reply_text("❌ Invalid form data received.")
        return

    worker = await db.get_worker(tg_id)
    if not worker:
        await update.message.reply_text("Pehle /register karo.")
        return

    # Fetch activity details for range checking
    activity = await db.get_activity(activity_id)

    # Build work_log entries
    entries = []
    flags   = []

    for coach_no, values in readings.items():
        entry = {
            "activity_id":      activity_id,
            "coach_no":         coach_no,
            "worker_ids":       [worker["worker_id"]],
            "worker_names":     [worker["name"]],
            "status":           "done",
            "measurement_data": values,   # stored as JSONB in DB
            "work_date":        date.today().isoformat(),
        }
        entries.append(entry)

        # Range checking — single-param activities
        if activity:
            min_v = activity.get("min_value")
            max_v = activity.get("max_value")
            for param, val in values.items():
                try:
                    v = float(val)
                    if (min_v is not None and v < min_v) or (max_v is not None and v > max_v):
                        flags.append(
                            "⚠️ {coach} {param}: {val} "
                            "(limit {mn}–{mx})".format(
                                coach=coach_no, param=param, val=val,
                                mn=min_v if min_v is not None else "—",
                                mx=max_v if max_v is not None else "—"
                            )
                        )
                except (TypeError, ValueError):
                    pass

    # Save to DB
    count = 0
    if entries:
        try:
            result = await db.batch_log_work(entries)
            count  = len(result) if result else len(entries)
            # Refresh progress for each coach
            for coach_no in readings:
                await db.refresh_coach_progress(coach_no)
        except Exception as e:
            await update.message.reply_text(
                "❌ DB save mein error aaya: {}".format(str(e)[:100])
            )
            return

    # ── Confirmation message ──────────────────────────────────
    act_name = (activity.get("form_title") or activity.get("activity_description") or activity_id) \
               if activity else activity_id

    msg = "✅ *{name}* — {count} coaches ka data save ho gaya!\n".format(
        name=act_name[:50], count=count
    )
    if flags:
        msg += "\n*Out-of-range readings:*\n" + "\n".join(flags)

    await update.message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("➡️ Agli Activity", callback_data="nxt")
        ]])
    )

    # ── Alert supervisor group if any flags ───────────────────
    if flags and SUPERVISOR_GROUP_ID:
        alert = (
            "🚨 *Out-of-Range Alert — {trainset}*\n"
            "Activity: {name}\n"
            "By: {worker}\n\n"
            "{flags}"
        ).format(
            trainset="VB20176",
            name=act_name[:50],
            worker=worker["name"],
            flags="\n".join(flags)
        )
        try:
            await context.bot.send_message(
                SUPERVISOR_GROUP_ID, alert, parse_mode=ParseMode.MARKDOWN
            )
        except Exception:
            pass  # Don't fail if group message fails

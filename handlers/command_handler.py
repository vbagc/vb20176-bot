"""
VB20176 Bot — Command Handlers
/start /register /status /coach /next /pending /report /help
"""

from datetime import date
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from telegram.ext import ContextTypes, ConversationHandler
from telegram.constants import ParseMode

from config import (REG_NAME, REG_DESIGNATION, VALID_DESIGNATIONS,
                    ALL_COACHES, TRAINSET, RAKE_NO, DEPOT, MINIAPP_URL,
                    E_DONE, E_ISSUE, E_FORM, E_SKIP, E_CHART, E_COACH)
import services.supabase_service as db
import services.session_service  as sess
import services.report_service   as rpt


# ════════════════════════════════════════════════════════════
# GUARD — check registration
# ════════════════════════════════════════════════════════════

async def _require_registration(update: Update) -> bool:
    """Returns True if user is registered, False otherwise (sends prompt)."""
    worker = await db.get_worker(update.effective_user.id)
    if not worker:
        await update.message.reply_text(
            "Pehle register karo! /register type karo.",
            parse_mode=ParseMode.MARKDOWN
        )
        return False
    return True


# ════════════════════════════════════════════════════════════
# /start
# ════════════════════════════════════════════════════════════

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    worker = await db.get_worker(user.id)

    if worker:
        await update.message.reply_text(
            f"👋 Welcome back, *{worker['name']}*!\n\n"
            f"🚂 *{TRAINSET} ({RAKE_NO})* — 9M Maintenance\n"
            f"_{DEPOT}_\n\n"
            f"Kya karna hai?\n"
            f"/next — Agli pending activity\n"
            f"/status — Aaj ka progress\n"
            f"/help — Saare commands",
            parse_mode=ParseMode.MARKDOWN
        )
    else:
        await update.message.reply_text(
            f"🚂 *VB20176 9M Maintenance Bot*\n"
            f"_{DEPOT}_\n\n"
            f"Register karo pehle:\n"
            f"/register",
            parse_mode=ParseMode.MARKDOWN
        )


# ════════════════════════════════════════════════════════════
# /register — ConversationHandler flow
# ════════════════════════════════════════════════════════════

async def register_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    worker = await db.get_worker(update.effective_user.id)
    if worker:
        await update.message.reply_text(
            f"Tum already registered ho, *{worker['name']}* ({worker['designation']}).\n"
            f"Update karna hai? Apna naam type karo:",
            parse_mode=ParseMode.MARKDOWN
        )
    else:
        await update.message.reply_text(
            "Registration shuru karte hain!\n\n"
            "Aapka *poora naam* kya hai? (jaise: Ramesh Kumar)"
            , parse_mode=ParseMode.MARKDOWN
        )
    return REG_NAME


async def register_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.strip()
    if len(name) < 2:
        await update.message.reply_text("Sahi naam daalo please.")
        return REG_NAME

    context.user_data["reg_name"] = name
    await update.message.reply_text(
        f"*{name}* — theek hai!\n\n"
        f"Designation kya hai?\n"
        f"Reply karo: *SSE* ya *JE* ya *Tech*",
        parse_mode=ParseMode.MARKDOWN
    )
    return REG_DESIGNATION


async def register_designation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    desig = update.message.text.strip().upper()
    if desig not in ["SSE", "JE", "TECH", "TECHNICIAN"]:
        await update.message.reply_text(
            "SSE, JE, ya Tech mein se ek type karo."
        )
        return REG_DESIGNATION

    name  = context.user_data.get("reg_name", "")
    desig = "Tech" if desig == "TECHNICIAN" else desig

    worker = await db.register_worker(update.effective_user.id, name, desig)

    # Create session
    await sess.create_session(update.effective_user.id, worker["worker_id"])

    await update.message.reply_text(
        f"✅ *Registration complete!*\n\n"
        f"Naam: {worker['name']}\n"
        f"Designation: {worker['designation']}\n\n"
        f"Ab kaam shuru karo:\n"
        f"/next — Pehli activity dekho\n"
        f"/status — Aaj ka status",
        parse_mode=ParseMode.MARKDOWN
    )
    return ConversationHandler.END


async def register_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Registration cancel ho gayi. /register se dobara shuru karo.")
    return ConversationHandler.END


# ════════════════════════════════════════════════════════════
# /status — Overall progress summary
# ════════════════════════════════════════════════════════════

async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _require_registration(update):
        return

    await update.message.reply_text("⏳ Progress check ho raha hai...")

    stats       = await db.get_overall_stats()
    today_stats = await db.get_today_stats()
    all_prog    = await db.get_all_coach_progress()

    msg = rpt.format_overall_report(stats, today_stats, all_prog)
    await update.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN)


# ════════════════════════════════════════════════════════════
# /coach <C3> — Single coach progress
# ════════════════════════════════════════════════════════════

async def coach_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _require_registration(update):
        return

    args = context.args
    if not args:
        await update.message.reply_text(
            "Coach number daalo. Example: `/coach C3`",
            parse_mode=ParseMode.MARKDOWN
        )
        return

    coach_no = args[0].upper()
    if coach_no not in ALL_COACHES:
        await update.message.reply_text(
            f"❌ `{coach_no}` valid nahi hai.\n"
            f"Valid: C1–C14, E1, E2",
            parse_mode=ParseMode.MARKDOWN
        )
        return

    progress = await db.get_coach_progress(coach_no)
    pending  = await db.get_pending_activities_for_coach(coach_no, limit=15)

    msg = rpt.format_coach_report(coach_no, progress, pending)
    await update.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN)


# ════════════════════════════════════════════════════════════
# /next — Suggest next pending activity
# ════════════════════════════════════════════════════════════

async def next_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _require_registration(update):
        return

    worker = await db.get_worker(update.effective_user.id)

    # Optional coach filter from args
    args     = context.args
    coach_no = args[0].upper() if args and args[0].upper() in ALL_COACHES else None

    activity = await db.get_next_pending_activity(coach_no=coach_no)

    if not activity:
        await update.message.reply_text(
            "🎉 *Sab kuch complete ho gaya!* Koi pending activity nahi hai.",
            parse_mode=ParseMode.MARKDOWN
        )
        return

    msg, a_type = rpt.format_activity_message(activity)
    keyboard    = _build_activity_keyboard(activity)

    # Save current activity in session
    await sess.update_state(update.effective_user.id, {
        "current_activity_id": activity["activity_id"],
        "current_coaches":     activity.get("eligible_coaches", []),
        "flow":                "activity_shown",
    })

    await update.message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


def _build_activity_keyboard(activity: dict) -> list:
    """Build inline keyboard based on activity type."""
    aid    = activity["activity_id"]
    vr     = activity.get("value_required", False)
    a_type = activity.get("activity_type", "boolean")

    if vr and a_type == "measurement" and MINIAPP_URL:
        coaches = ",".join(activity.get("eligible_coaches", []))
        form_url = f"{MINIAPP_URL}?activity_id={aid}&coaches={coaches}"
        return [
            [InlineKeyboardButton(f"{E_FORM} Measurements Enter Karo",
                                  web_app=WebAppInfo(url=form_url))],
            [InlineKeyboardButton(f"{E_ISSUE} Issue Found", callback_data=f"iss:{aid}"),
             InlineKeyboardButton(f"{E_SKIP} Skip", callback_data=f"skp:{aid}")],
        ]
    elif a_type == "pass_fail":
        return [
            [InlineKeyboardButton("✅ Pass", callback_data=f"pss:{aid}"),
             InlineKeyboardButton("❌ Fail", callback_data=f"fal:{aid}")],
            [InlineKeyboardButton(f"{E_SKIP} Skip", callback_data=f"skp:{aid}")],
        ]
    else:
        return [
            [InlineKeyboardButton(f"{E_DONE} Done", callback_data=f"don:{aid}"),
             InlineKeyboardButton(f"{E_ISSUE} Issue Found", callback_data=f"iss:{aid}")],
            [InlineKeyboardButton(f"{E_SKIP} Skip", callback_data=f"skp:{aid}")],
        ]


# ════════════════════════════════════════════════════════════
# /pending — List pending activities
# ════════════════════════════════════════════════════════════

async def pending_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _require_registration(update):
        return

    args     = context.args
    coach_no = args[0].upper() if args and args[0].upper() in ALL_COACHES else None

    pending = await db.get_pending_activities_for_coach(
        coach_no or ALL_COACHES[0], limit=20
    )

    if not pending:
        await update.message.reply_text("✅ Koi pending activity nahi hai!")
        return

    lines = [f"🕐 *Pending Activities*"
             + (f" — Coach {coach_no}" if coach_no else ""), ""]
    for i, act in enumerate(pending[:15], 1):
        sched = act.get("schedule_type", "").upper()[:3]
        desc  = act.get("activity_description", "")[:55]
        vr    = "📋" if act.get("value_required") else ""
        lines.append(f"`{i:2}.` [{sched}] {desc}... {vr}")

    if len(pending) > 15:
        lines.append(f"\n_...aur {len(pending)-15} baaki hain_")

    await update.message.reply_text(
        "\n".join(lines), parse_mode=ParseMode.MARKDOWN
    )


# ════════════════════════════════════════════════════════════
# /report — Generate and send Excel report
# ════════════════════════════════════════════════════════════

async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _require_registration(update):
        return

    await update.message.reply_text("📊 Report ban rahi hai, thoda wait karo...")

    all_prog = await db.get_all_coach_progress()
    flagged  = await db.get_flagged_items(limit=50)

    excel_bytes = rpt.generate_excel_report(all_prog, flagged)
    today = date.today().strftime("%Y%m%d")
    fname = f"VB20176_Progress_{today}.xlsx"

    await update.message.reply_document(
        document=excel_bytes,
        filename=fname,
        caption=f"📊 *{TRAINSET} Progress Report* — {date.today().strftime('%d %b %Y')}",
        parse_mode=ParseMode.MARKDOWN
    )


# ════════════════════════════════════════════════════════════
# /help
# ════════════════════════════════════════════════════════════

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"🤖 *VB20176 Bot — Commands*\n\n"
        f"`/start`      — Welcome message\n"
        f"`/register`   — Register / update your name\n"
        f"`/next`       — Agli pending activity\n"
        f"`/next C3`    — C3 coach ki next activity\n"
        f"`/status`     — Overall progress summary\n"
        f"`/coach C4`   — Specific coach ki progress\n"
        f"`/pending`    — Pending activities list\n"
        f"`/report`     — Excel report download karo\n"
        f"`/help`       — Yeh message\n\n"
        f"*Natural language bhi kaam karta hai:*\n"
        f"`C3 ki pantograph check ho gayi`\n"
        f"`Ramesh ne C3 C6 ki activities 1-5 ki`",
        parse_mode=ParseMode.MARKDOWN
    )

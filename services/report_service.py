"""
VB20176 Bot — Report Service
Generates text summaries (for Telegram) and Excel reports (as documents).
"""

import io
from datetime import date
from typing import Optional
import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from config import TRAINSET, RAKE_NO, DEPOT, ALL_COACHES, COACH_TYPE


def _progress_bar(pct: float, width: int = 10) -> str:
    """Generate a simple text progress bar."""
    filled = round(pct / 100 * width)
    return "█" * filled + "░" * (width - filled)


def format_overall_report(stats: dict, today_stats: dict,
                           all_progress: list) -> str:
    """
    Format overall progress as Telegram message text.
    stats        = get_overall_stats() result
    today_stats  = get_today_stats() result
    all_progress = get_all_coach_progress() result
    """
    today = date.today().strftime("%d %b %Y")
    lines = [
        f"📊 *{TRAINSET} ({RAKE_NO}) — Progress Report*",
        f"_{DEPOT} | {today}_",
        "",
        f"*Overall:* {stats['completed']}/{stats['total']} activities "
        f"({stats['pct']}%)",
        f"{_progress_bar(stats['pct'], 20)}",
        "",
        f"*Aaj logged:* {today_stats['done_today']} done | "
        f"{today_stats['issues_today']} issues | "
        f"{today_stats['flagged_today']} flagged ⚠️",
        "",
        "*Coach-wise Progress:*",
    ]

    # Coach rows
    for row in all_progress:
        coach   = row["coach_no"]
        c_type  = COACH_TYPE.get(coach, "")
        pct     = float(row.get("completion_pct", 0))
        done    = row.get("completed", 0)
        total   = row.get("total_activities", 0)
        bar     = _progress_bar(pct, 8)
        flagged = "⚠️" if row.get("flagged", 0) > 0 else ""
        lines.append(
            f"`{coach:3}` ({c_type:4}) {bar} {pct:5.1f}% "
            f"({done}/{total}) {flagged}"
        )

    if stats["flagged"] > 0:
        lines += ["", f"🚨 *{stats['flagged']} items flagged* — /pending dekho"]

    return "\n".join(lines)


def format_coach_report(coach_no: str, progress: dict,
                         pending: list) -> str:
    """Detailed report for a single coach."""
    pct   = float(progress.get("completion_pct", 0))
    done  = progress.get("completed", 0)
    total = progress.get("total_activities", 0)
    c_type = COACH_TYPE.get(coach_no, "")

    lines = [
        f"🚃 *Coach {coach_no}* ({c_type})",
        f"Progress: {done}/{total} ({pct:.1f}%)",
        f"{_progress_bar(pct, 15)}",
        "",
    ]

    if pending:
        lines.append(f"*Pending ({len(pending)} shown):*")
        for i, act in enumerate(pending[:10], 1):
            sched = act.get("schedule_type", "").upper()[:3]
            desc  = act.get("activity_description", "")[:60]
            vr    = "📋" if act.get("value_required") else ""
            lines.append(f"{i}. [{sched}] {desc}... {vr}")
        if len(pending) > 10:
            lines.append(f"_...aur {len(pending)-10} activities baaki hain_")
    else:
        lines.append("✅ *Sabhi activities complete!*")

    return "\n".join(lines)


def format_activity_message(activity: dict) -> tuple[str, str]:
    """
    Format activity for display in bot.
    Returns (message_text, activity_type)
    """
    desc   = activity.get("activity_description", "")
    sched  = activity.get("schedule_type", "").upper()
    sec    = ""
    if activity.get("schedule_sections"):
        sec = activity["schedule_sections"].get("section_name", "")

    coaches = ", ".join(activity.get("eligible_coaches", []))
    vr      = activity.get("value_required", False)
    a_type  = activity.get("activity_type", "boolean")
    unit    = activity.get("unit") or ""
    mn      = activity.get("min_value")
    mx      = activity.get("max_value")
    title   = activity.get("form_title") or ""

    lines = [
        f"📋 *Activity — {sched}*",
        f"_{sec}_" if sec else "",
        "",
        desc,
        "",
        f"🚃 *Coaches:* `{coaches}`",
    ]

    if vr:
        lines += ["", f"📏 *Measurement required:* {title}"]
        if unit:
            limit_str = ""
            if mn and mx:
                limit_str = f"  Limit: {mn}–{mx} {unit}"
            elif mn:
                limit_str = f"  Min: {mn} {unit}"
            elif mx:
                limit_str = f"  Max: {mx} {unit}"
            lines.append(limit_str)

    return "\n".join(l for l in lines if l is not None), a_type


def format_batch_summary(entries: list, activity: dict,
                          worker_names: list = None) -> str:
    """
    Called after every batch save -- posted to supervisor group.
    entries      = list of work_log dicts
    activity     = activity row from DB
    worker_names = list of worker name strings
    """
    from datetime import datetime
    coaches  = [e["coach_no"] for e in entries]
    status   = entries[0].get("status", "done") if entries else "done"
    icon     = "✅" if status == "done" else ("⚠️" if status == "issue" else "⏭")
    desc     = (activity.get("form_title") or
                activity.get("activity_description") or "Activity")[:60]
    workers  = ", ".join(worker_names) if worker_names else "—"
    now_time = datetime.now(tz=None).strftime("%H:%M")

    return (
        "{icon} *Activity Update -- VB20176*\n"
        "_{desc}_\n\n"
        "Coaches: `{coaches}`\n"
        "Status: *{status}*\n"
        "Workers: {workers}\n"
        "Time: {time} IST"
    ).format(
        icon=icon,
        desc=desc,
        coaches=", ".join(coaches),
        status=status.upper(),
        workers=workers,
        time=now_time,
    )


def format_flagged_alert(log: dict) -> str:
    """Format out-of-range alert for supervisor group."""
    coach    = log.get("coach_no", "")
    value    = log.get("measured_value", "")
    reason   = log.get("flag_reason", "")
    workers  = ", ".join(log.get("worker_names", []))
    activity = (log.get("activities") or {})
    title    = activity.get("form_title") or activity.get("activity_description", "")[:50]
    unit     = activity.get("unit") or ""
    today    = date.today().strftime("%d %b %Y")

    return (
        f"⚠️ *FLAG — {TRAINSET} | {today}*\n"
        f"Activity: {title}\n"
        f"Coach: {coach} | Value: {value} {unit}\n"
        f"Reason: {reason}\n"
        f"Reported by: {workers}"
    )


# ════════════════════════════════════════════════════════════
# EXCEL REPORT
# ════════════════════════════════════════════════════════════

def generate_excel_report(all_progress: list, flagged_items: list) -> bytes:
    """
    Generate an Excel progress report.
    Returns bytes — send as document via bot.send_document().
    """
    wb = openpyxl.Workbook()

    # ── Sheet 1: Overall Progress ─────────────────────────────
    ws1 = wb.active
    ws1.title = "Overall Progress"

    THIN  = Side(style="thin", color="AAAAAA")
    BDR   = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
    HDR_F = Font(bold=True, color="FFFFFF", name="Calibri", size=10)
    HDR_B = PatternFill("solid", fgColor="2E4057")
    HDR_A = Alignment(horizontal="center", vertical="center")

    headers = ["Coach", "Type", "Total", "Done", "Pending",
               "Flagged", "% Complete", "Progress Bar"]
    widths  = [8, 8, 8, 8, 8, 8, 12, 20]

    for col, (h, w) in enumerate(zip(headers, widths), 1):
        c = ws1.cell(1, col, h)
        c.font = HDR_F; c.fill = HDR_B; c.alignment = HDR_A; c.border = BDR
        ws1.column_dimensions[get_column_letter(col)].width = w

    ws1.row_dimensions[1].height = 20

    GREEN = PatternFill("solid", fgColor="C6EFCE")
    RED   = PatternFill("solid", fgColor="FFCCCC")
    AMBER = PatternFill("solid", fgColor="FFEB9C")

    for row_idx, row in enumerate(all_progress, 2):
        coach  = row["coach_no"]
        c_type = COACH_TYPE.get(coach, "")
        total  = row.get("total_activities", 0)
        done   = row.get("completed", 0)
        pend   = row.get("pending", 0)
        flag   = row.get("flagged", 0)
        pct    = float(row.get("completion_pct", 0))
        bar    = _progress_bar(pct, 15)

        vals = [coach, c_type, total, done, pend, flag, f"{pct:.1f}%", bar]
        fill = GREEN if pct >= 80 else (RED if pct < 30 else AMBER)

        for col, v in enumerate(vals, 1):
            c = ws1.cell(row_idx, col, v)
            c.border = BDR
            c.alignment = Alignment(horizontal="center")
            if col == 7:
                c.fill = fill

    # ── Sheet 2: Flagged Items ────────────────────────────────
    ws2 = wb.create_sheet("Flagged Items")
    h2  = ["Coach", "Activity", "Value", "Unit", "Flag Reason",
           "Workers", "Date"]
    w2  = [8, 40, 10, 8, 30, 20, 12]

    for col, (h, w) in enumerate(zip(h2, w2), 1):
        c = ws2.cell(1, col, h)
        c.font = HDR_F; c.fill = HDR_B; c.alignment = HDR_A; c.border = BDR
        ws2.column_dimensions[get_column_letter(col)].width = w

    for row_idx, item in enumerate(flagged_items, 2):
        act      = item.get("activities") or {}
        title    = act.get("form_title") or (item.get("activity_description", "")[:40])
        workers  = ", ".join(item.get("worker_names") or [])
        vals = [
            item.get("coach_no", ""),
            title,
            item.get("measured_value", ""),
            act.get("unit", ""),
            item.get("flag_reason", ""),
            workers,
            str(item.get("work_date", "")),
        ]
        for col, v in enumerate(vals, 1):
            c = ws2.cell(row_idx, col, v)
            c.border = BDR
            c.alignment = Alignment(wrap_text=True)
            if col == 1:
                c.fill = PatternFill("solid", fgColor="FFCCCC")

    # Save to bytes
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()

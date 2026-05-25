"""
VB20176 Bot — Photo Handler
SSE can send photos anytime during a work session.
Bot saves to Supabase Storage and links to the current/last work_log entry.
"""

import io
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

import services.supabase_service as db
import services.session_service  as sess


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle incoming photos — save to Supabase Storage."""
    tg_id  = update.effective_user.id
    worker = await db.get_worker(tg_id)

    if not worker:
        await update.message.reply_text("Pehle /register karo.")
        return

    # Get the largest photo version
    photo  = update.message.photo[-1]
    tg_fid = photo.file_id

    # Download from Telegram
    await update.message.reply_text("📸 Photo upload ho rahi hai...")
    file_obj   = await context.bot.get_file(tg_fid)
    file_bytes = await file_obj.download_as_bytearray()

    # Determine coach and activity from session state
    state     = await sess.get_state(tg_id)
    aid       = state.get("current_activity_id") or state.get("pending_activity_id")
    coaches   = state.get("selected_coaches") or state.get("current_coaches") or ["UNK"]
    coach_no  = coaches[0] if coaches else "UNK"

    if not aid:
        await update.message.reply_text(
            "⚠️ Photo save nahi ho saki — koi activity active nahi hai.\n"
            "/next se activity select karo phir photo bhejo."
        )
        return

    # Upload to Supabase Storage
    try:
        photo_url = await db.upload_photo(
            coach_no   = coach_no,
            activity_id= aid,
            filename   = f"{tg_fid[-8:]}.jpg",
            file_bytes = bytes(file_bytes),
        )
    except Exception as e:
        print(f"Photo upload error: {e}")
        await update.message.reply_text(
            "❌ Upload fail ho gaya. Dobara try karo."
        )
        return

    # Find the most recent work_log entry for this activity + coach
    # and append photo URL (best effort — if no log yet, store in session)
    try:
        from datetime import date
        from supabase import create_client
        from config import SUPABASE_URL, SUPABASE_SERVICE_KEY
        _cl = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
        res = _cl.table("work_log").select("log_id") \
            .eq("activity_id", aid) \
            .eq("coach_no", coach_no) \
            .order("logged_at", desc=True).limit(1).execute()

        if res.data:
            log_id = res.data[0]["log_id"]
            await db.add_photo_to_log(log_id, photo_url, tg_fid)
            await update.message.reply_text(
                f"✅ *Photo save ho gayi!*\n"
                f"Coach {coach_no} ke work log se linked.",
                parse_mode=ParseMode.MARKDOWN
            )
        else:
            # Store in session for later linking
            photos = state.get("pending_photos", [])
            photos.append({"url": photo_url, "tg_id": tg_fid})
            await sess.update_state(tg_id, {"pending_photos": photos})
            await update.message.reply_text(
                "✅ *Photo save ho gayi!*\n"
                "Jab activity log hogi toh isse link kar denge.",
                parse_mode=ParseMode.MARKDOWN
            )

    except Exception as e:
        print(f"Photo log link error: {e}")
        await update.message.reply_text(
            f"✅ Photo upload hua, par log se link nahi ho saka.\n"
            f"URL: `{photo_url}`",
            parse_mode=ParseMode.MARKDOWN
        )

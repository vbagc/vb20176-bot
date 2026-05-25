"""
VB20176 - 9M Maintenance Telegram Bot
Local dev:   python main.py  (polling mode)
Production:  Railway runs via Procfile (webhook + aiohttp static server)
"""

import asyncio
import logging
from pathlib import Path

from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ConversationHandler,
    filters
)

from config import BOT_TOKEN, WEBHOOK_URL, PORT, REG_NAME, REG_DESIGNATION
from services.scheduler_service import start_scheduler

from handlers.command_handler import (
    start_command, register_start, register_name,
    register_designation, register_cancel,
    status_command, coach_command, next_command,
    pending_command, report_command, help_command,
)
from handlers.callback_handler import handle_callback
from handlers.message_handler  import handle_message, handle_web_app_data
from handlers.photo_handler    import handle_photo

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

MINIAPP_DIR = Path(__file__).parent / "miniapp"


def build_application() -> Application:
    app = Application.builder().token(BOT_TOKEN).build()

    reg_handler = ConversationHandler(
        entry_points=[CommandHandler("register", register_start)],
        states={
            REG_NAME:        [MessageHandler(filters.TEXT & ~filters.COMMAND, register_name)],
            REG_DESIGNATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, register_designation)],
        },
        fallbacks=[CommandHandler("cancel", register_cancel)],
        allow_reentry=True,
    )

    app.add_handler(reg_handler)
    app.add_handler(CommandHandler("start",   start_command))
    app.add_handler(CommandHandler("status",  status_command))
    app.add_handler(CommandHandler("coach",   coach_command))
    app.add_handler(CommandHandler("next",    next_command))
    app.add_handler(CommandHandler("pending", pending_command))
    app.add_handler(CommandHandler("report",  report_command))
    app.add_handler(CommandHandler("help",    help_command))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.StatusUpdate.WEB_APP_DATA, handle_web_app_data))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    async def error_handler(update: object, context):
        logger.error("Unhandled exception:", exc_info=context.error)
        if isinstance(update, Update) and update.message:
            await update.message.reply_text(
                "Kuch gadbad ho gayi. Dobara try karo ya /help type karo."
            )
    app.add_error_handler(error_handler)
    return app


async def run_production(app: Application) -> None:
    """
    Production mode: single aiohttp server on PORT handles:
      POST /webhook       -> Telegram updates
      GET  /miniapp/      -> Mini App static files (no Vercel needed!)
      GET  /health        -> Railway health check
    """
    from aiohttp import web

    async def telegram_webhook(request: web.Request) -> web.Response:
        try:
            data   = await request.json()
            update = Update.de_json(data, app.bot)
            await app.process_update(update)
        except Exception as e:
            logger.error("Webhook processing error: %s", e)
        return web.Response(text="ok")

    async def health_check(request: web.Request) -> web.Response:
        return web.Response(text="VB20176 Bot OK")

    async def serve_miniapp(request: web.Request) -> web.Response:
        filename = request.match_info.get("filename", "index.html") or "index.html"
        if filename not in ("index.html", "app.js"):
            raise web.HTTPNotFound()
        filepath = MINIAPP_DIR / filename
        if not filepath.exists():
            raise web.HTTPNotFound()
        ctype = "text/html" if filename.endswith(".html") else "application/javascript"
        return web.FileResponse(filepath, headers={"Content-Type": ctype})

    web_app = web.Application()
    web_app.router.add_post("/webhook",           telegram_webhook)
    web_app.router.add_get("/health",             health_check)
    web_app.router.add_get("/miniapp",            serve_miniapp)
    web_app.router.add_get("/miniapp/",           serve_miniapp)
    web_app.router.add_get("/miniapp/{filename}", serve_miniapp)

    webhook_target = WEBHOOK_URL.rstrip("/") + "/webhook"
    await app.bot.set_webhook(
        url=webhook_target,
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
    )
    logger.info("Webhook set: %s", webhook_target)

    await app.initialize()
    await app.start()

    runner = web.AppRunner(web_app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logger.info("Server on port %s | Miniapp: %s/miniapp", PORT, WEBHOOK_URL.rstrip("/"))

    try:
        await asyncio.Event().wait()
    finally:
        await app.stop()
        await runner.cleanup()


def main() -> None:
    app = build_application()
    start_scheduler(app)

    if WEBHOOK_URL:
        logger.info("Production mode (webhook + miniapp) on port %s", PORT)
        asyncio.run(run_production(app))
    else:
        logger.info("Local dev mode (polling)")
        app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()

import asyncio
import logging

from telegram.ext import (
    AIORateLimiter,
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from . import handlers
from .config import (
    ALERT_INTERVAL,
    DB_PATH,
    PORT,
    REFRESH_INTERVAL,
    TELEGRAM_API_KEY,
    WEBHOOK_SECRET,
    WEBHOOK_URL,
)
from .price_module import PriceClient
from .storage import AlertStore


def build_app(token: str) -> Application:
    builder = Application.builder().token(token).concurrent_updates(True)
    app = builder.rate_limiter(AIORateLimiter(max_retries=2)).build()
    app.bot_data.update(prices=PriceClient(), alerts=AlertStore(DB_PATH))

    app.add_handler(CommandHandler("start", handlers.start))
    app.add_handler(CommandHandler("alerts", handlers.list_alerts))
    app.add_handler(CallbackQueryHandler(handlers.on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.on_text))
    app.add_error_handler(handlers.on_error)
    app.job_queue.run_repeating(handlers.refresh_prices, interval=REFRESH_INTERVAL, first=0)
    app.job_queue.run_repeating(handlers.check_alerts, interval=ALERT_INTERVAL, first=15)
    return app


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # httpx logs full URLs, which contain the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if not TELEGRAM_API_KEY:
        raise SystemExit("Set TELEGRAM_API_KEY in .env")
    asyncio.set_event_loop(asyncio.new_event_loop())  # required on Python 3.14
    app = build_app(TELEGRAM_API_KEY)
    if not WEBHOOK_URL:
        app.run_polling()
        return
    if not WEBHOOK_SECRET:
        raise SystemExit("WEBHOOK_SECRET is required with WEBHOOK_URL")
    app.run_webhook(listen="0.0.0.0", port=PORT, webhook_url=WEBHOOK_URL, secret_token=WEBHOOK_SECRET)


if __name__ == "__main__":
    main()

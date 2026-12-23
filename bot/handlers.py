import asyncio
import logging
import time

from telegram import ReplyKeyboardRemove, Update
from telegram.error import BadRequest, Forbidden, TelegramError
from telegram.ext import ContextTypes

from .keyboards import CATEGORIES, alerts_menu, items_menu, main_menu, price_menu
from .price_module import PriceError, format_price, to_number

logger = logging.getLogger(__name__)
MAX_ALERTS = 10
MENU_TEXT = "یک دسته انتخاب کنید:"
UNAVAILABLE = "❌ دریافت قیمت ممکن نیست. کمی بعد دوباره تلاش کنید."


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("pending", None)
    # Removes the reply keyboard left by older versions; inline and remove cannot share a message.
    await update.message.reply_text("👋 خوش آمدید", reply_markup=ReplyKeyboardRemove())
    await update.message.reply_text(MENU_TEXT, reply_markup=main_menu())


def toast(data: str) -> str:
    """Short notice shown at the top of the chat after a button press."""
    action = data.partition(":")[0]
    if action == "cat":
        return f"✅ {CATEGORIES.get(data.partition(':')[2], '')}"
    return {
        "item": "✅ قیمت نمایش داده شد",
        "new": "🔔 قیمت هدف را بفرستید",
        "alerts": "✅ هشدارهای شما",
        "del": "🗑 هشدار حذف شد",
    }.get(action, "🏠 منوی اصلی")


def alerts_view(context, chat_id: int):
    rows = context.bot_data["alerts"].list(chat_id)
    text = "\n".join(f"{n} {'≥' if above else '≤'} {t:,.10g}" for _, _, n, t, above in rows)
    return text or "هشداری ندارید.", alerts_menu(rows)


async def list_alerts(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text, markup = alerts_view(context, update.effective_chat.id)
    await update.message.reply_text(text, reply_markup=markup)


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    now = time.monotonic()
    if now - context.user_data.get("last_click", float("-inf")) < 0.4:  # flood protection
        await query.answer("⏳ کمی آرام‌تر")
        return
    context.user_data["last_click"] = now
    await query.answer(toast(query.data))
    context.user_data.pop("pending", None)
    action, _, rest = query.data.partition(":")
    chat_id, prices = update.effective_chat.id, context.bot_data["prices"]
    try:
        if action == "cat":
            items = (await prices.data()).get(rest, [])
            title = CATEGORIES[rest] if items else UNAVAILABLE
            text, markup = title, items_menu(rest, items)
        elif action in ("item", "new"):
            category, code = rest.split(":")
            item = await prices.find(category, code)
            if not item:
                text, markup = UNAVAILABLE, main_menu()
            elif action == "item":
                text, markup = format_price(item), price_menu(category, code)
            else:
                context.user_data["pending"] = (category, code)
                text = f"{format_price(item)}\n\nقیمت هدف را به تومان بفرستید:"
                markup = price_menu(category, code)
        elif action == "alerts":
            text, markup = alerts_view(context, chat_id)
        elif action == "del":
            context.bot_data["alerts"].delete(int(rest), chat_id)
            text, markup = alerts_view(context, chat_id)
        else:
            text, markup = MENU_TEXT, main_menu()
    except PriceError:
        text, markup = UNAVAILABLE, main_menu()
    try:
        await query.edit_message_text(text, reply_markup=markup)
    except BadRequest as error:
        if "not modified" not in str(error).lower():
            raise


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    pending = context.user_data.get("pending")
    if not pending:
        await update.message.reply_text(MENU_TEXT, reply_markup=main_menu())
        return
    try:
        target = to_number(update.message.text)
        if not 0 < target < float("inf"):
            raise ValueError
    except ValueError:
        await update.message.reply_text("فقط یک عدد مثبت بفرستید.")
        return
    store, chat_id = context.bot_data["alerts"], update.effective_chat.id
    if len(store.list(chat_id)) >= MAX_ALERTS:
        await update.message.reply_text(f"حداکثر {MAX_ALERTS} هشدار مجاز است.", reply_markup=main_menu())
        return
    try:
        item = await context.bot_data["prices"].find(*pending)
    except PriceError:
        item = None
    if not item:
        await update.message.reply_text(UNAVAILABLE)
        return
    above = target > item["price"]
    store.add(chat_id, item["name"], target, above)
    context.user_data.pop("pending")
    direction = "بالاتر" if above else "پایین‌تر"
    await update.message.reply_text(
        f"✅ وقتی {item['name']} به {target:,.10g} یا {direction} برسد خبر می‌دهم.", reply_markup=main_menu()
    )


async def refresh_prices(context: ContextTypes.DEFAULT_TYPE) -> None:
    await context.bot_data["prices"].refresh()


async def check_alerts(context: ContextTypes.DEFAULT_TYPE) -> None:
    store, prices = context.bot_data["alerts"], context.bot_data["prices"]
    try:
        data = await prices.data()
    except PriceError:
        return

    async def notify(alert_id: int, chat_id: int, text: str) -> None:
        try:
            await context.bot.send_message(chat_id, text)
        except Forbidden:  # the user blocked the bot
            await asyncio.to_thread(store.delete_chat, chat_id)
        except TelegramError:
            logger.warning("Could not send alert %s", alert_id)
        else:
            await asyncio.to_thread(store.delete, alert_id, chat_id)

    for item in (i for items in data.values() for i in items):
        rows = await asyncio.to_thread(store.triggered, item["name"], item["price"])
        text = "🔔 هشدار قیمت\n" + format_price(item)
        await asyncio.gather(*(notify(alert_id, chat_id, text) for alert_id, chat_id in rows))


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Unhandled error", exc_info=context.error)

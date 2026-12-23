from telegram import InlineKeyboardButton as Button
from telegram import InlineKeyboardMarkup as Markup

CATEGORIES = {"currency": "💰 ارز", "gold": "🥇 طلا و سکه", "cryptocurrency": "💻 رمزارز"}
HOME = Button("🏠 منوی اصلی", callback_data="menu")


def main_menu() -> Markup:
    rows = [[Button(label, callback_data=f"cat:{key}")] for key, label in CATEGORIES.items()]
    return Markup([*rows, [Button("🔔 هشدارهای من", callback_data="alerts")]])


def items_menu(category: str, items: list[dict]) -> Markup:
    buttons = [Button(i["name"], callback_data=f"item:{category}:{i['code']}") for i in items]
    return Markup([*(buttons[n : n + 2] for n in range(0, len(buttons), 2)), [HOME]])


def price_menu(category: str, code: str) -> Markup:
    return Markup([
        [Button("🔄 به‌روزرسانی", callback_data=f"item:{category}:{code}"),
         Button("🔔 هشدار", callback_data=f"new:{category}:{code}")],
        [Button("🔙 بازگشت", callback_data=f"cat:{category}"), HOME],
    ])


def alerts_menu(rows: list[tuple]) -> Markup:
    deletes = [[Button(f"🗑 حذف {name} ({target:,.10g})", callback_data=f"del:{alert_id}")]
               for alert_id, _, name, target, _ in rows]
    return Markup([*deletes, [HOME]])

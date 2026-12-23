"""Price sources and an in-memory cache that is refreshed in the background."""

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone

import httpx

from .config import MAX_AGE, NERKHSANJ_HISTORY_URL, NERKHSANJ_URL, NOBITEX_URL

logger = logging.getLogger(__name__)
TEHRAN = timezone(timedelta(hours=3, minutes=30))

# code -> Persian label
FIAT = {
    "dollar": "دلار", "euro": "یورو", "pound": "پوند", "aed": "درهم امارات", "lira": "لیر ترکیه",
    "yuan": "یوان چین", "cad": "دلار کانادا", "aud": "دلار استرالیا", "chf": "فرانک سوئیس",
}
GOLD = {
    "gold": "طلای ۱۸ عیار", "gold24": "طلای ۲۴ عیار", "mesghal": "مثقال طلا", "coin": "سکه امامی",
    "bahar": "سکه بهار آزادی", "half": "نیم سکه", "quarter": "ربع سکه", "silver": "نقره",
}
CRYPTO = {
    "btc": "بیت‌کوین", "eth": "اتریوم", "usdt": "تتر", "bnb": "بی‌ان‌بی", "sol": "سولانا",
    "xrp": "ریپل", "doge": "دوج‌کوین", "ada": "کاردانو", "trx": "ترون", "ton": "تون‌کوین",
    "ltc": "لایت‌کوین", "shib": "شیبا",
}


class PriceError(Exception):
    """Price data is unavailable."""


def to_number(value) -> float:
    """Parse API or user numbers, including Persian digits and separators."""
    return float(str(value).replace(",", "").replace("٬", "").strip())


def _item(code, name, price, source, stamp, change=None) -> dict:
    return {"code": code, "name": name, "price": to_number(price), "source": source,
            "time": stamp, "change": None if change is None else to_number(change)}


def add_change(data: dict, history: dict, today: str) -> None:
    """Fill a missing change from the latest earlier close that differs from the current price."""
    for item in (i for items in data.values() for i in items):
        if item["change"]:
            continue
        for day, close in reversed(history.get(item["code"], [])):
            if day < today and close and close != item["price"]:
                item["change"], item["since"] = (item["price"] / close - 1) * 100, day
                break


def parse_nerkhsanj(payload: dict) -> dict:
    rates, changes = payload["rates"], payload.get("change", {})
    stamp = f"{payload.get('date', '')} {payload.get('time', '')}".strip()
    data = {
        category: [
            _item(code, name, rates[code], "نرخ‌سنج", stamp, changes.get(code))
            for code, name in labels.items()
            if rates.get(code)
        ]
        for category, labels in (("currency", FIAT), ("gold", GOLD))
    }
    backup = [
        _item(code, CRYPTO[code], rates[key], "نرخ‌سنج", stamp, changes.get(key))
        for code, key in (("btc", "bitcoin"), ("usdt", "tether"))
        if rates.get(key)
    ]
    if backup:
        data["cryptocurrency"] = backup
    return data


def parse_nobitex(payload: dict) -> dict:
    stamp = datetime.now(TEHRAN).strftime("%H:%M")
    tether = to_number(payload["stats"].get("usdt-rls", {}).get("latest") or 0) / 10
    items = []
    for code, name in CRYPTO.items():
        stats = payload["stats"].get(f"{code}-rls", {})
        if stats.get("latest") and not stats.get("isClosed"):
            price = to_number(stats["latest"]) / 10  # rial -> toman
            item = _item(code, name, price, "نوبیتکس", stamp, stats.get("dayChange"))
            if tether and code != "usdt":
                item["usdt"] = price / tether
            items.append(item)
    return {"cryptocurrency": items}


class PriceClient:
    def __init__(self, transport=None):
        self.sources = {
            "nerkhsanj": (NERKHSANJ_URL, {}, parse_nerkhsanj),
            "nobitex": (NOBITEX_URL, {"dstCurrency": "rls"}, parse_nobitex),
        }
        self.cache: dict[str, tuple[float, dict]] = {}
        self.http = httpx.AsyncClient(timeout=8, transport=transport)
        self._lock = asyncio.Lock()
        self._last_try = float("-inf")
        self.history: dict[str, list] = {}
        self._history_at = float("-inf")

    async def _update_history(self) -> None:
        if time.monotonic() - self._history_at < 3600:
            return
        self._history_at = time.monotonic()
        try:
            response = await self.http.get(NERKHSANJ_HISTORY_URL)
            response.raise_for_status()
            self.history = {s["key"]: s["days"] for s in response.json()["series"]}
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            self._history_at -= 3300  # retry in 5 minutes, not in an hour
            logger.warning("history failed: %s", type(error).__name__)

    async def _update(self, source: str) -> None:
        url, params, parse = self.sources[source]
        try:
            response = await self.http.get(url, params=params)
            response.raise_for_status()
            payload = response.json()
            data = parse(payload)
            if source == "nerkhsanj":
                await self._update_history()
                fiat = {k: v for k, v in data.items() if k != "cryptocurrency"}
                add_change(fiat, self.history, payload.get("date", ""))
            if not any(data.values()):
                raise ValueError("no prices")
            self.cache[source] = (time.monotonic(), data)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as error:
            response = getattr(error, "response", None)  # public APIs: safe to log the reply
            detail = f"{response.status_code} {response.text[:200]}" if response is not None else ""
            logger.warning("%s failed: %s %s", source, type(error).__name__, detail)

    async def refresh(self) -> None:
        self._last_try = time.monotonic()
        await asyncio.gather(*(self._update(source) for source in self.sources))

    def _merged(self, max_age: float = MAX_AGE) -> dict:
        now, merged = time.monotonic(), {}
        for source in self.sources:  # later sources override earlier ones
            updated, data = self.cache.get(source, (float("-inf"), {}))
            if now - updated <= max_age:
                merged.update(data)
        return merged

    def fresh(self, max_age: float) -> dict:
        """Cached prices no older than max_age seconds (may be empty)."""
        return self._merged(max_age)

    async def data(self) -> dict:
        """Return cached prices at once; fetch only when there is nothing to show."""
        if not self._merged():
            async with self._lock:
                # After a failure wait before retrying, so clicks do not hammer the sources.
                if not self._merged() and time.monotonic() - self._last_try > 10:
                    await self.refresh()
        if not (merged := self._merged()):
            raise PriceError("price services unavailable")
        return merged

    async def find(self, category: str, code: str) -> dict | None:
        return next((i for i in (await self.data()).get(category, []) if i["code"] == code), None)

    async def find_by_name(self, name: str) -> tuple[str, dict] | None:
        for category, items in (await self.data()).items():
            for item in items:
                if item["name"] == name:
                    return category, item
        return None


def format_usdt(value: float) -> str:
    """Two decimals for large prices, more for tiny ones, never scientific notation."""
    return f"{value:,.2f}" if value >= 1 else f"{value:.8f}".rstrip("0")


def format_price(item: dict) -> str:
    usdt = f"\n💲 {format_usdt(item['usdt'])} تتر" if item.get("usdt") else ""
    change = item.get("change")
    since = f" (نسبت به {item['since']})" if item.get("since") else ""
    trend = "" if not change else f"\n{'📈' if change >= 0 else '📉'} تغییر: {change:+.2f}٪{since}"
    return (
        f"📌 {item['name']}\n💵 {item['price']:,.10g} تومان{usdt}{trend}\n"
        f"🕒 {item['time']}\n🔗 منبع: {item['source']}"
    )

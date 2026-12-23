import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx

from bot.handlers import check_alerts, on_button, on_text
from bot.price_module import PriceClient
from bot.storage import AlertStore

FIAT = {"date": "1405/10/02", "time": "10:00", "rates": {"dollar": 100}}
CRYPTO = {"stats": {"btc-rls": {"latest": "5000", "dayChange": "1.5"}, "usdt-rls": {"latest": "50"}}}


def client(nobitex_status=200):
    def handler(request):
        if "nobitex" in request.url.host:
            return httpx.Response(nobitex_status, json=CRYPTO)
        if request.url.path.endswith("rates.json"):
            days = [["1405/09/30", 80], ["1405/10/01", 100]]
            return httpx.Response(200, json={"series": [{"key": "dollar", "days": days}]})
        return httpx.Response(200, json=FIAT)

    return PriceClient(transport=httpx.MockTransport(handler))


def test_merges_sources_and_converts_rial():
    data = asyncio.run(client().data())
    assert data["currency"][0]["price"] == 100
    assert data["cryptocurrency"][0]["price"] == 500
    assert data["cryptocurrency"][0]["usdt"] == 100


def test_change_from_history():
    item = asyncio.run(client().find("currency", "dollar"))
    assert item["change"] == 25 and item["since"] == "1405/09/30"


def test_one_source_can_fail():
    data = asyncio.run(client(500).data())
    assert "currency" in data and "cryptocurrency" not in data


def test_alert_flow(tmp_path):
    store, prices = AlertStore(str(tmp_path / "a.db")), client()
    context = SimpleNamespace(user_data={}, bot=AsyncMock(), bot_data={"alerts": store, "prices": prices})
    chat = SimpleNamespace(id=1)
    query = AsyncMock(data="new:currency:dollar")

    async def run():
        await on_button(SimpleNamespace(callback_query=query, effective_chat=chat), context)
        message = AsyncMock(text="90")
        await on_text(SimpleNamespace(message=message, effective_chat=chat), context)
        await check_alerts(context)  # still 100: not reached
        assert len(store.list()) == 1
        prices.cache["nerkhsanj"][1]["currency"][0]["price"] = 80
        await check_alerts(context)

    asyncio.run(run())
    context.bot.send_message.assert_awaited_once()
    assert query.answer.await_args.args[0]  # the toast has text
    assert store.list() == []


def test_alert_limit_and_stale_data(tmp_path):
    store, prices = AlertStore(str(tmp_path / "a.db")), client()
    assert store.add(1, "دلار", 90, True, limit=1)
    assert not store.add(1, "دلار", 95, True, limit=1)
    asyncio.run(prices.data())
    prices.cache = {k: (t - 1000, d) for k, (t, d) in prices.cache.items()}
    context = SimpleNamespace(bot=AsyncMock(), bot_data={"alerts": store, "prices": prices})
    asyncio.run(check_alerts(context))
    context.bot.send_message.assert_not_awaited()

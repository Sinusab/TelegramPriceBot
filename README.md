# MarketPulse IR

<p align="center">
  <a href="https://github.com/Sinusab/TelegramPriceBot/actions/workflows/ci.yml">
    <img src="https://github.com/Sinusab/TelegramPriceBot/actions/workflows/ci.yml/badge.svg" alt="CI Status">
  </a>
</p>

An asynchronous Telegram bot with a Persian interface for tracking currency, gold, coin, and cryptocurrency prices in Iranian toman.

Price data is collected from [Nerkhsanj](https://nerkh.jahankhahan.shop/) and [Nobitex](https://nobitex.ir), with price charts and configurable price alerts.

## Demo

https://github.com/user-attachments/assets/eab28796-5913-4f67-9422-2f7d31bf1558

### Live bot

<p align="center">
  <img src="./docs/demo.gif" alt="MarketPulse IR running in Telegram" width="360">
</p>

## Features

* Inline-button interface
* Currency, gold, coin and crypto prices; crypto also shown in USDT
* Price charts with a toman/USDT toggle
* Two sources, refreshed in the background every 60 seconds; one can fail without stopping the other
* Price alerts in indexed SQLite; alerts of users who blocked the bot are removed
* Telegram rate limiting, click flood protection and optional webhook mode
* No price API key needed
* Tests, linting, CI and Docker

## Commands

| Command   | Description    |
| --------- | -------------- |
| `/start`  | Browse prices  |
| `/alerts` | List my alerts |
| `/help`   | Show help      |

To create an alert, open an item, tap **🔔 هشدار** and send the target price in toman.

## Architecture

```mermaid
flowchart LR
  U[Telegram user] <--> H[handlers]
  H --> P[PriceClient + cache] --> A[Nerkhsanj + Nobitex]
  H <--> D[(SQLite)]
  J[JobQueue] --> H
```

## Run

Requires Python 3.10+ and a bot token from [@BotFather](https://t.me/BotFather).

```bash
cp .env.example .env   # add your bot token
pip install -r requirements.txt
python -m bot.main
```

Docker:

```bash
docker build -t marketpulse-ir .
docker run -d --env-file .env -v price-data:/app/data marketpulse-ir
```

## Development

```bash
pip install -r requirements-dev.txt
ruff check . && pytest
```

## Roadmap

* PostgreSQL and Redis for running several instances
* Load testing and monitoring

## Disclaimer

Prices come from third-party sources and may be delayed or inaccurate. Not financial advice.

## License

MIT

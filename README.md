# Telegram Price Bot

![CI](https://github.com/Sinusab/TelegramPriceBot/actions/workflows/ci.yml/badge.svg)

An async Telegram bot (Persian UI) for currency, gold and cryptocurrency prices in toman from [Nerkhsanj](https://nerkh.jahankhahan.shop/) and [Nobitex](https://nobitex.ir), with price alerts.

## Features
- Inline-button interface
- Two sources, refreshed in the background every 60 seconds; one can fail without stopping the other
- Price alerts in indexed SQLite; alerts of users who blocked the bot are removed
- Telegram rate limiting, click flood protection and optional webhook mode
- No price API key needed
- Tests, linting, CI and Docker

## Commands
| Command | Description |
|---|---|
| `/start` | Browse prices |
| `/alerts` | List my alerts |

## Architecture
```mermaid
flowchart LR
  U[Telegram user] <--> H[handlers]
  H --> P[PriceClient + cache] --> A[Nerkhsanj + Nobitex]
  H <--> D[(SQLite)]
  J[JobQueue] --> H
```

## Run
```bash
cp .env.example .env   # add your bot token
pip install -r requirements.txt
python -m bot.main
```
Docker:
```bash
docker build -t price-bot .
docker run -d --env-file .env -v price-data:/app/data price-bot
```

## Development
```bash
pip install -r requirements-dev.txt
ruff check . && pytest
```

## Roadmap
- PostgreSQL and Redis for running several instances
- Price history and charts
- Load testing and monitoring

## License
MIT

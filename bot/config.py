import os

from dotenv import load_dotenv

load_dotenv()

TELEGRAM_API_KEY = os.getenv("TELEGRAM_API_KEY", "")
NERKHSANJ_URL = "https://nerkh.jahankhahan.shop/data/live.json"
NERKHSANJ_HISTORY_URL = "https://nerkh.jahankhahan.shop/data/rates.json"
NOBITEX_URL = "https://apiv2.nobitex.ir/market/stats"
DB_PATH = os.getenv("DB_PATH", "alerts.db")
REFRESH_INTERVAL = 60  # seconds
MAX_AGE = 600  # drop a source's data after this many seconds without an update
ALERT_INTERVAL = 120
ALERT_MAX_AGE = 180  # alerts never fire on data fetched longer ago than this
# Set WEBHOOK_URL (public https address) in production; empty means polling.
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")
PORT = int(os.getenv("PORT", "8080"))

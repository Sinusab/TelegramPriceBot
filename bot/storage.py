"""SQLite storage for price alerts."""

from __future__ import annotations

import sqlite3
from contextlib import closing


class AlertStore:
    def __init__(self, path: str):
        self.path = path
        self._run(
            "CREATE TABLE IF NOT EXISTS alerts (id INTEGER PRIMARY KEY, chat_id INTEGER,"
            " name TEXT, target REAL, above INTEGER)"
        )
        self._run("PRAGMA journal_mode=WAL")
        self._run("CREATE INDEX IF NOT EXISTS alerts_by_chat ON alerts (chat_id)")
        self._run("CREATE INDEX IF NOT EXISTS alerts_by_target ON alerts (name, above, target)")

    def _run(self, sql: str, args: tuple = ()):
        with closing(sqlite3.connect(self.path)) as db, db:
            cursor = db.execute(sql, args)
            return cursor.fetchall(), cursor.rowcount

    def add(self, chat_id: int, name: str, target: float, above: bool, limit: int) -> bool:
        """Insert unless the chat is at its limit; one statement, so it cannot race."""
        return self._run(
            "INSERT INTO alerts (chat_id, name, target, above) SELECT ?, ?, ?, ?"
            " WHERE (SELECT COUNT(*) FROM alerts WHERE chat_id = ?) < ?",
            (chat_id, name, target, int(above), chat_id, limit),
        )[1] > 0

    def list(self, chat_id: int | None = None) -> list[tuple]:
        sql = "SELECT id, chat_id, name, target, above FROM alerts"
        if chat_id is None:
            return self._run(sql)[0]
        return self._run(sql + " WHERE chat_id = ?", (chat_id,))[0]

    def delete(self, alert_id: int, chat_id: int) -> bool:
        return self._run("DELETE FROM alerts WHERE id = ? AND chat_id = ?", (alert_id, chat_id))[1] > 0

    def triggered(self, name: str, price: float, limit: int = 500) -> list[tuple]:
        """Alerts for one item whose target has been reached (uses the index)."""
        return self._run(
            "SELECT id, chat_id FROM alerts WHERE name = ? AND above = 1 AND target <= ?"
            " UNION ALL SELECT id, chat_id FROM alerts WHERE name = ? AND above = 0 AND target >= ?"
            " LIMIT ?",
            (name, price, name, price, limit),
        )[0]

    def delete_chat(self, chat_id: int) -> None:
        self._run("DELETE FROM alerts WHERE chat_id = ?", (chat_id,))

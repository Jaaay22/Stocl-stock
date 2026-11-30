"""Private settings, watchlist, and durable alert state."""

from contextlib import contextmanager
from pathlib import Path
import json
import os
import sqlite3
from tempfile import NamedTemporaryFile
import threading

from cryptography.fernet import Fernet, InvalidToken


class Store:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.database = self.directory / "stocl.sqlite3"
        descriptor = os.open(self.database, os.O_CREAT | os.O_WRONLY, 0o600)
        os.close(descriptor)
        self.lock = threading.RLock()
        self._cipher = self._load_cipher()
        with self.connection() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ai_config (
                    provider TEXT PRIMARY KEY, model TEXT NOT NULL,
                    region TEXT NOT NULL, secret BLOB
                );
                CREATE TABLE IF NOT EXISTS watchlist (
                    symbol TEXT PRIMARY KEY, name TEXT NOT NULL, createdAt TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL REFERENCES watchlist(symbol) ON DELETE CASCADE,
                    mode TEXT NOT NULL, kind TEXT NOT NULL, threshold REAL NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1, lastMatch INTEGER,
                    lastTriggeredAt TEXT, lastQuoteTime TEXT
                );
                CREATE TABLE IF NOT EXISTS alert_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, alert_id INTEGER NOT NULL,
                    symbol TEXT NOT NULL, mode TEXT NOT NULL, kind TEXT NOT NULL,
                    threshold REAL NOT NULL, price REAL NOT NULL, at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS signal_observations (
                    mode TEXT NOT NULL, symbol TEXT NOT NULL, signal_date TEXT NOT NULL,
                    rule_version TEXT NOT NULL, snapshot TEXT NOT NULL, outcome TEXT,
                    PRIMARY KEY (mode, symbol, signal_date, rule_version)
                );
            """)

    def _load_cipher(self):
        path = self.directory / "credentials.key"
        try:
            with path.open("rb") as file:
                key = file.read()
        except FileNotFoundError:
            key = Fernet.generate_key()
            with NamedTemporaryFile(dir=self.directory) as temporary:
                temporary.write(key)
                temporary.flush()
                try:
                    os.link(temporary.name, path)
                except FileExistsError:
                    key = path.read_bytes()
        return Fernet(key)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.database)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    def remove_legacy_demo(self):
        """Remove retired data without changing real alerts, stocks or provider settings."""
        with self.connection() as db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("DELETE FROM alert_events WHERE mode='demo'")
            db.execute("DELETE FROM alerts WHERE mode='demo'")
            db.execute("DELETE FROM signal_observations WHERE mode='demo'")
            db.execute("DELETE FROM settings WHERE key IN ('mode', 'demo_time', 'watchlist_initialized')")

    def settings(self):
        with self.connection() as db:
            return dict(db.execute("SELECT key, value FROM settings"))

    def get_ai_configs(self):
        with self.lock, self.connection() as db:
            rows = db.execute("SELECT provider, model, region, secret FROM ai_config").fetchall()
            return {
                row["provider"]: {
                    "provider": row["provider"],
                    "model": row["model"],
                    "region": row["region"],
                    "hasKey": row["secret"] is not None,
                }
                for row in rows
            }

    def get_secret(self, provider):
        with self.lock, self.connection() as db:
            row = db.execute(
                "SELECT secret FROM ai_config WHERE provider = ?", (provider,)
            ).fetchone()
            if not row or row["secret"] is None:
                return ""
            try:
                return self._cipher.decrypt(row["secret"]).decode("utf-8")
            except InvalidToken:
                return ""

    def update_settings(self, ai=None, clear=False):
        with self.lock:
            with self.connection() as db:
                if ai is not None:
                    provider, model, region, key = (
                        ai["provider"], ai["model"], ai["region"], ai["key"]
                    )
                    db.execute("INSERT OR REPLACE INTO settings VALUES ('provider', ?)", (provider,))
                    db.execute("""
                        INSERT INTO ai_config (provider, model, region) VALUES (?, ?, ?)
                        ON CONFLICT(provider) DO UPDATE SET model=excluded.model, region=excluded.region
                    """, (provider, model, region))
                    if clear:
                        db.execute("UPDATE ai_config SET secret=NULL WHERE provider=?", (provider,))
                    elif key:
                        db.execute("UPDATE ai_config SET secret=? WHERE provider=?", (
                            self._cipher.encrypt(key.encode("utf-8")), provider,
                        ))

    def watchlist(self):
        with self.connection() as db:
            items = db.execute("SELECT * FROM watchlist ORDER BY createdAt, symbol").fetchall()
            alerts = db.execute("SELECT * FROM alerts WHERE mode='live' ORDER BY id DESC").fetchall()
            events = db.execute(
                "SELECT * FROM alert_events WHERE mode='live' ORDER BY id DESC LIMIT 100"
            ).fetchall()
            return [dict(row) for row in items], [dict(row) for row in alerts], [dict(row) for row in events]

    def add_watch(self, stock, now):
        with self.connection() as db:
            db.execute("""
                INSERT INTO watchlist VALUES (?, ?, ?)
                ON CONFLICT(symbol) DO UPDATE SET name=excluded.name
            """, (
                stock["symbol"], stock["name"], now,
            ))

    def remove_watch(self, symbol):
        with self.connection() as db:
            db.execute("DELETE FROM watchlist WHERE symbol=?", (symbol,))

    def add_alert(self, symbol, kind, threshold):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("""
                SELECT id FROM alerts
                WHERE symbol=? AND mode='live' AND kind=? AND threshold=? AND enabled=1
                ORDER BY id DESC LIMIT 1
            """, (symbol, kind, threshold)).fetchone()
            if existing:
                return existing["id"]
            result = db.execute(
                "INSERT INTO alerts (symbol, mode, kind, threshold) VALUES (?, 'live', ?, ?)",
                (symbol, kind, threshold),
            )
            return result.lastrowid

    def set_alert(self, alert_id, enabled):
        with self.connection() as db:
            return db.execute("""
                UPDATE alerts SET enabled=?, lastMatch=NULL, lastQuoteTime=NULL
                WHERE id=? AND mode='live'
            """, (enabled, alert_id)).rowcount

    def remove_alert(self, alert_id):
        with self.connection() as db:
            return db.execute("DELETE FROM alerts WHERE id=? AND mode='live'", (alert_id,)).rowcount

    def observe(self, alert_id, matched, quote_time, price, now):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            alert = db.execute("SELECT * FROM alerts WHERE id=? AND enabled=1", (alert_id,)).fetchone()
            if alert is None or (alert["lastQuoteTime"] and quote_time <= alert["lastQuoteTime"]):
                return
            triggered = alert["lastMatch"] == 0 and matched
            db.execute("""
                UPDATE alerts SET lastMatch=?, lastQuoteTime=?,
                lastTriggeredAt=COALESCE(?, lastTriggeredAt) WHERE id=?
            """, (matched, quote_time, now if triggered else None, alert_id))
            if triggered:
                db.execute("""
                    INSERT INTO alert_events (alert_id, symbol, mode, kind, threshold, price, at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (alert_id, alert["symbol"], alert["mode"], alert["kind"], alert["threshold"], price, now))

    def record_signals(self, signals):
        with self.connection() as db:
            db.executemany("""
                INSERT OR IGNORE INTO signal_observations
                    (mode, symbol, signal_date, rule_version, snapshot)
                VALUES ('live', ?, ?, ?, ?)
            """, [
                (row["symbol"], row["signalDate"], row["ruleVersion"],
                 json.dumps(row, ensure_ascii=False, allow_nan=False))
                for row in signals
            ])

    def signals(self):
        with self.connection() as db:
            rows = db.execute("""
                SELECT snapshot, outcome FROM signal_observations WHERE mode='live'
                ORDER BY signal_date DESC, symbol LIMIT 250
            """).fetchall()
        return [
            {**json.loads(row["snapshot"]), **(json.loads(row["outcome"]) if row["outcome"] else {})}
            for row in rows
        ]

    def save_outcomes(self, resolutions):
        fields = ("status", "entryDate", "entryPrice", "exitDate", "exitPrice", "returnPct", "benchmarkReturnPct")
        with self.connection() as db:
            db.executemany("""
                UPDATE signal_observations SET outcome=?
                WHERE mode='live' AND symbol=? AND signal_date=? AND rule_version=?
                AND (outcome IS NULL OR
                    json_extract(outcome, '$.status') NOT IN ('completed', 'unfilled'))
            """, [
                (json.dumps({key: row.get(key) for key in fields}),
                 row["symbol"], row["signalDate"], row["ruleVersion"])
                for row in resolutions if row["status"] != "pending"
            ])

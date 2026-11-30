from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from monitor import CHINA, Monitor
from storage import Store


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.store = Store(self.directory)
        self.now = datetime(2026, 11, 23, 10, 30, tzinfo=CHINA)
        self.symbol = "600001"
        self.store.add_watch({"symbol": self.symbol, "name": "测试"}, self.now.isoformat())

    def test_replayed_alert_rearms_and_ignores_stale_quotes(self):
        self.store.add_alert(self.symbol, "above", 10)
        monitor = Monitor(self.store)

        def update(minute, price, stale=False):
            quoted = self.now.replace(minute=minute)
            quote = {"price": price, "quoteTime": quoted.isoformat(), "stale": stale}
            with patch("market.quotes", return_value={self.symbol: quote}):
                monitor.check(force=True, now=quoted + timedelta(seconds=15))

        update(0, 9)
        update(1, 11, stale=True)
        self.assertEqual(len(monitor.state()["events"]), 0)
        update(2, 11)
        update(3, 11)
        update(1, 8)
        update(4, 11)
        self.assertEqual(len(monitor.state()["events"]), 1)
        update(5, 9)
        update(6, 10)
        self.assertEqual(len(monitor.state()["events"]), 2)

    def test_closed_session_displays_quotes_without_triggering(self):
        self.store.add_alert(self.symbol, "above", 10)
        monitor = Monitor(self.store)
        with patch("market.quotes", return_value={
            self.symbol: {"price": 11.0, "quoteTime": self.now.isoformat(), "stale": False},
        }):
            monitor.check(force=True, now=self.now.replace(hour=19))
        self.assertEqual(monitor.state()["quotes"][self.symbol]["price"], 11.0)
        self.assertEqual(monitor.state()["events"], [])

    def test_mode_cleanup_preserves_real_records(self):
        rule = self.store.add_alert(self.symbol, "above", 10)
        self.assertEqual(rule, self.store.add_alert(self.symbol, "above", 10))
        self.store.update_settings(ai={
            "provider": "qwen", "region": "cn", "model": "fixture", "key": "fixture-api-key",
        })
        self.store.record_signals([{
            "symbol": self.symbol, "ruleVersion": "fixture-v1", "signalDate": "2026-11-20",
            "status": "pending",
        }])
        with self.store.connection() as db:
            db.execute("INSERT INTO settings VALUES ('mode', 'demo')")
            db.execute("INSERT INTO settings VALUES ('demo_time', 'retired')")
            db.execute("INSERT INTO alerts (symbol, mode, kind, threshold) VALUES (?, 'demo', 'below', 9)",
                       (self.symbol,))
            db.execute("""
                INSERT INTO signal_observations (mode, symbol, signal_date, rule_version, snapshot)
                VALUES ('demo', ?, '2026-11-20', 'fixture-v1', '{}')
            """, (self.symbol,))
            for mode in ("live", "demo"):
                db.execute("""
                    INSERT INTO alert_events (alert_id, symbol, mode, kind, threshold, price, at)
                    VALUES (?, ?, ?, 'above', 10, 11, '2026-11-20')
                """, (rule, self.symbol, mode))
        self.store.remove_legacy_demo()
        self.store.remove_legacy_demo()
        self.assertEqual(self.store.settings(), {"provider": "qwen"})
        self.assertEqual(self.store.get_secret("qwen"), "fixture-api-key")
        self.assertEqual([alert["id"] for alert in self.store.watchlist()[1]], [rule])
        self.assertEqual(len(self.store.signals()), 1)
        self.assertEqual(len(self.store.watchlist()[0]), 1)
        with self.store.connection() as db:
            for table in ("alerts", "alert_events", "signal_observations"):
                self.assertEqual([row[0] for row in db.execute(f"SELECT DISTINCT mode FROM {table}")], ["live"])

    def test_credentials_are_encrypted_persistent_and_provider_specific(self):
        key = "sample-provider-key-for-unit-test"
        qwen = {"provider": "qwen", "model": "model-test", "key": key, "region": "intl"}
        self.store.update_settings(ai=qwen)
        reopened = Store(self.directory)
        self.assertEqual(reopened.get_secret("qwen"), key)
        self.assertEqual(reopened.get_secret("deepseek"), "")
        self.assertTrue(reopened.get_ai_configs()["qwen"]["hasKey"])
        self.assertNotIn(key.encode(), reopened.database.read_bytes())
        self.assertEqual((self.directory / "credentials.key").stat().st_mode & 0o777, 0o600)
        self.store.update_settings(ai={**qwen, "key": ""}, clear=True)
        self.assertEqual(reopened.get_secret("qwen"), "")

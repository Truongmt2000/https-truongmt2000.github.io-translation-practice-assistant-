"""Unit tests for GVRD strong-quake alert helpers."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from quake_alert.config import AlertConfig
from quake_alert.models import QuakeEvent
from quake_alert.notify import redact_secrets
from quake_alert.state import SeenEventStore
from quake_alert.usgs import build_query_url


SAMPLE_FEATURE = {
    "type": "Feature",
    "id": "test123",
    "properties": {
        "mag": 5.2,
        "place": "10 km W of Vancouver, Canada",
        "time": 1_700_000_000_000,
        "url": "https://earthquake.usgs.gov/earthquakes/eventpage/test123",
        "title": "M 5.2 - 10 km W of Vancouver, Canada",
        "ids": ",alt456,test123,",
    },
    "geometry": {"type": "Point", "coordinates": [-123.25, 49.25, 12.0]},
}


class QuakeAlertTests(unittest.TestCase):
    def test_from_feature(self) -> None:
        event = QuakeEvent.from_feature(SAMPLE_FEATURE)
        self.assertEqual(event.event_id, "test123")
        self.assertEqual(event.magnitude, 5.2)
        self.assertIn("Vancouver", event.place)
        self.assertIn("STRONG QUAKE ALERT", event.alert_text())
        self.assertEqual(event.related_ids, frozenset({"test123", "alt456"}))
        self.assertTrue(event.is_seen({"alt456"}))
        self.assertFalse(event.is_seen({"other"}))

    def test_empty_initialized_store_is_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "seen.json"
            store = SeenEventStore(path)
            self.assertFalse(store.exists())
            store.save(set(), meta={"initialized": True, "mode": "bootstrap"})
            self.assertTrue(store.exists())
            self.assertEqual(store.load(), set())

    def test_query_url_includes_gvrd_bbox_filters(self) -> None:
        config = AlertConfig()
        from datetime import datetime, timezone

        url = build_query_url(
            config,
            start=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        self.assertIn("minmagnitude=5.0", url)
        self.assertIn("minlatitude=48.9852605", url)
        self.assertIn("maxlatitude=49.5865675", url)
        self.assertIn("minlongitude=-123.4574895", url)
        self.assertIn("maxlongitude=-122.382414", url)
        self.assertNotIn("maxradiuskm", url)
        self.assertNotIn("latitude=49.25", url)

    def test_gvrd_bbox_excludes_nearby_outside_points(self) -> None:
        config = AlertConfig()
        # Downtown Vancouver — inside
        self.assertTrue(config.contains(49.28, -123.12))
        # Deming, WA (~48.85) and Salt Spring Island (~48.80) — outside local GVRD
        self.assertFalse(config.contains(48.845, -122.1605))
        self.assertFalse(config.contains(48.80, -123.356))

    def test_seen_store_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "seen.json"
            store = SeenEventStore(path)
            store.save({"a", "b"}, meta={"mode": "test"})
            loaded = store.load()
            self.assertEqual(loaded, {"a", "b"})
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["meta"]["mode"], "test")

    def test_redact_secrets_strips_webhook_urls(self) -> None:
        secret = "https://hooks.slack.com/services/T00/B00/xxxx"
        message = f"failed opening {secret} with trailing space"
        redacted = redact_secrets(message, secret)
        self.assertNotIn(secret, redacted)
        self.assertIn("[REDACTED_WEBHOOK]", redacted)

    def test_config_from_env(self) -> None:
        with patch.dict(
            "os.environ",
            {
                "QUAKE_MIN_MAGNITUDE": "5.5",
                "QUAKE_MAX_LATITUDE": "49.5",
                "QUAKE_CREATE_GITHUB_ISSUES": "true",
            },
            clear=False,
        ):
            config = AlertConfig.from_env()
            self.assertEqual(config.min_magnitude, 5.5)
            self.assertEqual(config.max_latitude, 49.5)
            self.assertTrue(config.create_github_issues)


if __name__ == "__main__":
    unittest.main()

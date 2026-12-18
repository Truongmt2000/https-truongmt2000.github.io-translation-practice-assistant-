"""Alert configuration for GVRD / Greater Vancouver strong quakes."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AlertConfig:
    """Public USGS FDSN filter for Metro Vancouver (GVRD) M5.0+."""

    # Approximate Metro Vancouver / GVRD centroid
    latitude: float = 49.25
    longitude: float = -123.12
    # Covers Metro Vancouver municipalities plus a modest near-region buffer
    max_radius_km: float = 100.0
    min_magnitude: float = 5.0
    # Look-back window for each poll (hours). Cron can run more often.
    lookback_hours: int = 48
    fdsn_query_url: str = "https://earthquake.usgs.gov/fdsnws/event/1/query"
    user_agent: str = "bc-usgs-strong-quake-alerts/1.0 (+https://github.com/Truongmt2000)"
    state_path: str = "data/seen_events.json"
    # Optional Slack Incoming Webhook (repo secret SLACK_WEBHOOK_URL)
    slack_webhook_url: str | None = None
    # When true and running in GitHub Actions, open one issue per new event
    create_github_issues: bool = False

    @classmethod
    def from_env(cls) -> AlertConfig:
        def _float(name: str, default: float) -> float:
            raw = os.environ.get(name)
            return float(raw) if raw not in (None, "") else default

        def _int(name: str, default: int) -> int:
            raw = os.environ.get(name)
            return int(raw) if raw not in (None, "") else default

        def _bool(name: str, default: bool) -> bool:
            raw = os.environ.get(name)
            if raw in (None, ""):
                return default
            return raw.strip().lower() in {"1", "true", "yes", "on"}

        return cls(
            latitude=_float("QUAKE_LATITUDE", cls.latitude),
            longitude=_float("QUAKE_LONGITUDE", cls.longitude),
            max_radius_km=_float("QUAKE_RADIUS_KM", cls.max_radius_km),
            min_magnitude=_float("QUAKE_MIN_MAGNITUDE", cls.min_magnitude),
            lookback_hours=_int("QUAKE_LOOKBACK_HOURS", cls.lookback_hours),
            state_path=os.environ.get("QUAKE_STATE_PATH", cls.state_path),
            slack_webhook_url=(
                (os.environ.get("SLACK_WEBHOOK_URL") or "").strip() or None
            ),
            create_github_issues=_bool("QUAKE_CREATE_GITHUB_ISSUES", False),
            user_agent=os.environ.get("QUAKE_USER_AGENT", cls.user_agent),
        )

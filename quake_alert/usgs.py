"""Public USGS Earthquake FDSN client (no authentication)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from quake_alert.config import AlertConfig
from quake_alert.models import QuakeEvent


class UsgsFetchError(RuntimeError):
    """Raised when the public USGS endpoint cannot be queried."""


def build_query_url(config: AlertConfig, *, start: datetime, end: datetime | None = None) -> str:
    params = {
        "format": "geojson",
        "minmagnitude": str(config.min_magnitude),
        "minlatitude": str(config.min_latitude),
        "maxlatitude": str(config.max_latitude),
        "minlongitude": str(config.min_longitude),
        "maxlongitude": str(config.max_longitude),
        "orderby": "time",
        "starttime": start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
    }
    if end is not None:
        params["endtime"] = end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    return f"{config.fdsn_query_url}?{urllib.parse.urlencode(params)}"


def fetch_events(config: AlertConfig, *, start: datetime | None = None) -> list[QuakeEvent]:
    """Query USGS FDSN for M≥threshold inside the local GVRD bounding box."""
    if start is None:
        start = datetime.now(tz=timezone.utc) - timedelta(hours=config.lookback_hours)
    url = build_query_url(config, start=start)
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": config.user_agent,
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 204:
            return []
        body = exc.read().decode("utf-8", errors="replace")
        raise UsgsFetchError(f"USGS HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise UsgsFetchError(f"USGS request failed: {exc}") from exc

    features = payload.get("features") or []
    events: list[QuakeEvent] = []
    for feature in features:
        try:
            event = QuakeEvent.from_feature(feature)
        except (TypeError, ValueError, KeyError):
            continue
        # Defense in depth: drop anything outside the local GVRD bbox.
        if config.contains(event.latitude, event.longitude):
            events.append(event)
    return events

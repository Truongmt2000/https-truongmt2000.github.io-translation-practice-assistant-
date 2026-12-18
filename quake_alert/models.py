"""Earthquake event models."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def _parse_related_ids(primary: str, ids_field: Any) -> frozenset[str]:
    """Collect USGS preferred id plus every id listed in properties.ids."""
    related = {primary}
    if isinstance(ids_field, str):
        for part in ids_field.split(","):
            token = part.strip()
            if token:
                related.add(token)
    elif isinstance(ids_field, list):
        for part in ids_field:
            token = str(part).strip()
            if token:
                related.add(token)
    return frozenset(related)


@dataclass(frozen=True)
class QuakeEvent:
    event_id: str
    magnitude: float
    place: str
    time_ms: int
    url: str
    longitude: float
    latitude: float
    depth_km: float | None
    title: str
    related_ids: frozenset[str] = field(default_factory=frozenset)

    @property
    def time_utc(self) -> datetime:
        return datetime.fromtimestamp(self.time_ms / 1000.0, tz=timezone.utc)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["time_utc"] = self.time_utc.isoformat()
        data["related_ids"] = sorted(self.related_ids)
        return data

    def is_seen(self, seen: set[str]) -> bool:
        return bool(self.related_ids & seen)

    @classmethod
    def from_feature(cls, feature: dict[str, Any]) -> QuakeEvent:
        props = feature.get("properties") or {}
        geometry = feature.get("geometry") or {}
        coords = geometry.get("coordinates") or [None, None, None]
        event_id = str(feature.get("id") or props.get("code") or "")
        if not event_id:
            raise ValueError("Feature missing event id")
        mag = props.get("mag")
        if mag is None:
            raise ValueError(f"Feature {event_id} missing magnitude")
        lon, lat = float(coords[0]), float(coords[1])
        depth = float(coords[2]) if coords[2] is not None else None
        related_ids = _parse_related_ids(event_id, props.get("ids"))
        return cls(
            event_id=event_id,
            magnitude=float(mag),
            place=str(props.get("place") or "Unknown location"),
            time_ms=int(props.get("time") or 0),
            url=str(props.get("url") or ""),
            longitude=lon,
            latitude=lat,
            depth_km=depth,
            title=str(props.get("title") or f"M {mag}"),
            related_ids=related_ids,
        )

    def alert_text(self) -> str:
        depth = f"{self.depth_km:.1f} km" if self.depth_km is not None else "unknown"
        return (
            f"STRONG QUAKE ALERT (GVRD filter)\n"
            f"{self.title}\n"
            f"Magnitude: {self.magnitude}\n"
            f"Place: {self.place}\n"
            f"Time (UTC): {self.time_utc.isoformat()}\n"
            f"Depth: {depth}\n"
            f"Coords: {self.latitude:.4f}, {self.longitude:.4f}\n"
            f"USGS: {self.url}\n"
            f"Event ID: {self.event_id}"
        )

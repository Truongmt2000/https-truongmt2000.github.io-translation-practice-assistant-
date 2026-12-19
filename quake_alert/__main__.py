"""CLI entrypoint: python -m quake_alert [bootstrap|check|dry-run]."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

from quake_alert.config import AlertConfig
from quake_alert.notify import deliver_alerts, write_github_step_summary
from quake_alert.state import SeenEventStore
from quake_alert.usgs import UsgsFetchError, fetch_events


def _collect_ids(events) -> set[str]:
    ids: set[str] = set()
    for event in events:
        ids |= set(event.related_ids)
    return ids


def run_bootstrap(config: AlertConfig) -> int:
    """Record currently matching events as seen without sending alerts."""
    store = SeenEventStore(config.state_path)
    events = fetch_events(config)
    ids = store.load() | _collect_ids(events)
    store.save(
        ids,
        meta={
            "bootstrapped_at": datetime.now(tz=timezone.utc).isoformat(),
            "count": len(ids),
            "mode": "bootstrap",
            "initialized": True,
        },
    )
    print(
        f"Bootstrapped {len(events)} event(s) in lookback window; "
        f"{len(ids)} total id(s) stored at {config.state_path}."
    )
    write_github_step_summary([])
    return 0


def run_check(config: AlertConfig, *, dry_run: bool) -> int:
    store = SeenEventStore(config.state_path)
    # Empty event_ids is valid after a quiet bootstrap; require the file itself.
    if not dry_run and not store.exists():
        print(
            "No seen-event state found. Run `python3 -m quake_alert bootstrap` once "
            "before `check` to avoid alerting on historical matches.",
            file=sys.stderr,
        )
        return 2

    seen = store.load()
    events = fetch_events(config)
    new_events = [event for event in events if not event.is_seen(seen)]
    new_events.sort(key=lambda event: event.time_ms)

    if dry_run:
        print(f"Dry run: {len(events)} match(es) in window, {len(new_events)} new.")
        for event in new_events:
            print(event.alert_text())
            print("-" * 60)
        write_github_step_summary(new_events)
        return 0

    if new_events:
        errors = deliver_alerts(new_events, config)
        # Persist after console delivery so optional-channel failures do not re-alert.
        seen |= _collect_ids(new_events)
        store.save(
            seen,
            meta={
                "updated_at": datetime.now(tz=timezone.utc).isoformat(),
                "last_alert_count": len(new_events),
                "mode": "check",
                "initialized": True,
                # Never persist delivery exception text — it can contain secrets.
                "optional_delivery_error_count": len(errors),
            },
        )
        print(f"Delivered {len(new_events)} new alert(s).")
        if errors:
            # Optional channels already soft-failed; keep exit 0 so CI can
            # still commit seen-event state. Surface warnings in logs/summary.
            for message in errors:
                print(f"WARNING: {message}", file=sys.stderr)
            print(
                f"WARNING: {len(errors)} optional delivery failure(s); "
                "seen-event state was still updated.",
                file=sys.stderr,
            )
    else:
        write_github_step_summary([])
        print("No new M≥5.0 events near GVRD in this poll.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Poll public USGS Earthquake FDSN for M≥5.0 events inside "
            "the local Greater Vancouver (GVRD) bounding box and notify "
            "on new matches."
        )
    )
    parser.add_argument(
        "command",
        choices=("bootstrap", "check", "dry-run"),
        help="bootstrap = seed state without alerts; check = alert on new; dry-run = print only",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = AlertConfig.from_env()
    try:
        if args.command == "bootstrap":
            return run_bootstrap(config)
        if args.command == "dry-run":
            return run_check(config, dry_run=True)
        return run_check(config, dry_run=False)
    except UsgsFetchError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

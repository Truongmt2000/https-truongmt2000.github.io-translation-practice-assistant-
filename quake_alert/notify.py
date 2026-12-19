"""Alert delivery channels (console, optional Slack webhook, optional GitHub Issue)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

from quake_alert.config import AlertConfig
from quake_alert.models import QuakeEvent

# Slack Incoming Webhooks and similar secrets must never land in committed state.
_SECRET_URL_RE = re.compile(
    r"https?://hooks\.slack\.com/\S+|https?://\S*webhook\S*",
    re.IGNORECASE,
)


def redact_secrets(text: str, *extra_secrets: str | None) -> str:
    """Remove webhook URLs and known secret substrings from error text."""
    redacted = _SECRET_URL_RE.sub("[REDACTED_WEBHOOK]", text)
    for secret in extra_secrets:
        if secret:
            redacted = redacted.replace(secret, "[REDACTED_WEBHOOK]")
            stripped = secret.strip()
            if stripped and stripped != secret:
                redacted = redacted.replace(stripped, "[REDACTED_WEBHOOK]")
    return redacted


def write_github_step_summary(events: list[QuakeEvent]) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    lines = ["## Strong quake alerts (GVRD M5.0+)", ""]
    if not events:
        lines.append("No new qualifying earthquakes in this poll.")
    else:
        for event in events:
            lines.extend(
                [
                    f"### {event.title}",
                    f"- Place: {event.place}",
                    f"- Time (UTC): {event.time_utc.isoformat()}",
                    f"- USGS: {event.url}",
                    f"- Event ID: `{event.event_id}`",
                    "",
                ]
            )
    Path(summary_path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def notify_console(event: QuakeEvent) -> None:
    print(event.alert_text())
    print("-" * 60)


def notify_slack(event: QuakeEvent, webhook_url: str, *, user_agent: str) -> None:
    url = webhook_url.strip()
    if not url.startswith(("http://", "https://")):
        # Do not include the raw value — it may be a mis-set secret.
        raise RuntimeError("Slack webhook failed: invalid webhook URL scheme")
    body = json.dumps(
        {
            "text": event.alert_text(),
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "User-Agent": user_agent,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            response.read()
    except (urllib.error.URLError, ValueError, OSError) as exc:
        # Never embed the webhook URL or raw exception text that may contain it.
        raise RuntimeError(
            f"Slack webhook failed: {type(exc).__name__}"
        ) from None


def notify_github_issue(event: QuakeEvent) -> None:
    """Create a GitHub Issue via `gh` when running with Actions permissions."""
    title = f"[Quake alert] {event.title}"
    body = (
        f"{event.alert_text()}\n\n"
        f"_Automated alert from public USGS FDSN (GVRD filter, M≥5.0)._"
    )
    result = subprocess.run(
        [
            "gh",
            "issue",
            "create",
            "--title",
            title,
            "--body",
            body,
            "--label",
            "quake-alert",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        # Label may be missing; retry without labels.
        result = subprocess.run(
            ["gh", "issue", "create", "--title", title, "--body", body],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError("gh issue create failed")
    print(f"GitHub issue created: {result.stdout.strip()}")


def deliver_alerts(events: list[QuakeEvent], config: AlertConfig) -> list[str]:
    """
    Deliver alerts for each event.

    Console (and job summary) always run. Optional Slack/Issues failures are
    collected as sanitized messages for logs only — never write them into
    git-tracked state files.
    """
    write_github_step_summary(events)
    errors: list[str] = []
    webhook = config.slack_webhook_url
    for event in events:
        notify_console(event)
        if webhook:
            try:
                notify_slack(
                    event,
                    webhook,
                    user_agent=config.user_agent,
                )
            except Exception as exc:  # noqa: BLE001 - soft-fail optional channel
                errors.append(
                    redact_secrets(
                        f"{event.event_id} slack: {exc}",
                        webhook,
                    )
                )
        if config.create_github_issues:
            try:
                notify_github_issue(event)
            except Exception as exc:  # noqa: BLE001 - soft-fail optional channel
                errors.append(
                    redact_secrets(f"{event.event_id} github-issue: {exc}")
                )
    return errors

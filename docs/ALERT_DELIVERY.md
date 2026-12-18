# How strong-quake alerts are delivered

## What triggers an alert

A poll queries the **public USGS Earthquake FDSN API** (no API key) for:

| Filter | Value |
| --- | --- |
| Magnitude | **M ≥ 5.0** |
| Geography | Circle around **Greater Vancouver (GVRD)** — lat `49.25`, lon `-123.12`, radius **100 km** |
| Time window | Last **48 hours** (each poll) |

Only events with **no overlap** between USGS preferred/`properties.ids` and `data/seen_events.json` produce an alert. Optional Slack/Issues failures are logged as **redacted** warnings (webhook URLs never printed or committed). The check exits successfully and the workflow persists `data/seen_events.json` after a completed check (`if: success() || failure()`). State meta stores only an error **count**, never exception text.

## Delivery channels

On each new matching event, the tool always:

1. **Prints** a structured alert to stdout (visible in GitHub Actions logs).
2. Writes a **GitHub Actions Job Summary** when `GITHUB_STEP_SUMMARY` is set.

Optional channels (enable as needed):

| Channel | How to enable | What happens |
| --- | --- | --- |
| **Slack** | Repo secret `SLACK_WEBHOOK_URL` (Incoming Webhook) | POST of the alert text to Slack |
| **GitHub Issues** | Repo variable `QUAKE_CREATE_GITHUB_ISSUES=true` | Creates one issue per new event via `gh` |

There is **no** USGS login, ScienceBase token, or required paid connector.

## Schedule

GitHub Actions workflow `.github/workflows/quake-alert.yml`:

- Runs every **15 minutes** (`cron`)
- Can be run manually (`workflow_dispatch`)
- On first run with empty state: **bootstrap** seeds historical matches without notifying, then later polls only alert on **new** ids
- Commits updates to `data/seen_events.json` so alerts are not repeated

## Local usage

```bash
# Seed state (no notifications)
python3 -m quake_alert bootstrap

# Print new matches without notifying / updating state
python3 -m quake_alert dry-run

# Alert on new matches (console + optional Slack/Issues)
python3 -m quake_alert check
```

Environment overrides: `QUAKE_LATITUDE`, `QUAKE_LONGITUDE`, `QUAKE_RADIUS_KM`, `QUAKE_MIN_MAGNITUDE`, `QUAKE_LOOKBACK_HOURS`, `QUAKE_STATE_PATH`, `SLACK_WEBHOOK_URL`, `QUAKE_CREATE_GITHUB_ISSUES`.

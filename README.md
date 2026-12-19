# Strong quake alerts — GVRD / Greater Vancouver

Polls **public USGS Earthquake** data (FDSN GeoJSON, no authentication) for **M ≥ 5.0** earthquakes **inside the local Metro Vancouver / GVRD bounding box** and notifies when a **new** event appears.

## Quick start

```bash
python3 -m quake_alert bootstrap   # seed seen IDs (no alerts)
python3 -m quake_alert dry-run     # show what would alert
python3 -m quake_alert check       # deliver alerts for new events
python3 -m unittest discover -s tests -v
```

## How alerts are delivered

See **[docs/ALERT_DELIVERY.md](docs/ALERT_DELIVERY.md)**.

Summary:

- **Always:** stdout + GitHub Actions job summary
- **Optional Slack:** set secret `SLACK_WEBHOOK_URL`
- **Optional GitHub Issues:** set variable `QUAKE_CREATE_GITHUB_ISSUES=true`
- **Schedule:** `.github/workflows/quake-alert.yml` every 15 minutes

## Defaults

| Setting | Value |
| --- | --- |
| Geography | Local GVRD bbox: south `48.9852605`, north `49.5865675`, west `-123.4574895`, east `-122.382414` |
| Min magnitude | 5.0 |
| USGS endpoint | `https://earthquake.usgs.gov/fdsnws/event/1/query` |

## Project layout

```text
quake_alert/          # Python package (stdlib only)
docs/ALERT_DELIVERY.md
data/seen_events.json # dedupe store (updated by CI)
.github/workflows/quake-alert.yml
```

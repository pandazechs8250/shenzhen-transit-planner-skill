# Data Sources

Use authorized sources only. Keep raw source files outside `SKILL.md`; import them into `assets/data/shenzhen_transit.sqlite`.

## Preferred Formats

- GTFS static data is preferred for stops, routes, trips, stop times, transfers, and service calendars.
- Provider CSV files are acceptable when they can be mapped into the same SQLite schema.
- Live APIs are acceptable for refreshing static data or checking route existence, subject to API terms, quotas, and credentials.

## Shenzhen Data Notes

- Government open-data exports can provide baseline station, line, route, or stop information, but individual datasets may be stale.
- Map-provider transit APIs can provide fresher bus route details, but they require API keys and must be used under their terms.
- Store the source label, import time, and source data date in the `metadata` table.

## Minimum Import Requirements

The route planner needs:

- `stops`: stop id, stop name, latitude, longitude
- `routes`: route id, route name, mode
- `trips`: trip id, route id, direction
- `stop_times`: trip id, stop id, stop sequence, arrival/departure time
- `edges`: precomputed adjacent-stop travel edges
- `transfers`: walking transfer edges

## Refresh Policy

For daily-use route planning, refresh bus data at least monthly and metro data whenever a new line, station, or timetable change is announced. For time-critical trips, verify with a live transit app.

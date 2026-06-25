---
name: shenzhen-transit-planner
description: Plan Shenzhen public-transit routes with local metro and bus data. Use when the user asks about Shenzhen metro, bus, multimodal transfers, fastest route, fewest transfers, walking-to-station choices, route comparisons, or departure-aware planning with local transit data.
---

# Shenzhen Transit Planner

## Overview

Plan Shenzhen metro and bus trips from local data instead of answering from memory. Prefer the bundled SQLite database and scripts for route calculations, and state data freshness when it affects confidence.

This skill is for Shenzhen only. Do not guess station order, bus routes, or operating hours from memory.

## Quick Start

Use `scripts/route_plan.py` for route calculations:

```bash
python3 scripts/route_plan.py --origin "福田站" --destination "深圳湾公园" --depart "08:30"
```

If the database is missing or empty, explain that the skill is installed but Shenzhen transit data has not been imported yet. Use `scripts/import_gtfs.py` to import GTFS-format static data into `assets/data/shenzhen_transit.sqlite`.

## Workflow

1. Parse origin, destination, date, time, and preference such as fastest, fewest transfers, least walking, or metro-only.
2. Use the local database first. Do not invent line names, station order, bus stops, or operating hours from memory.
3. If origin or destination is a landmark rather than a stop name, ask for a clearer location unless a local geocoder or explicit coordinates are available.
4. If the stop name is ambiguous, return the best matching stops and ask the user to choose.
5. Generate route candidates with metro, bus, and walking transfers.
6. Rank options by total estimated time, transfer count, walking distance, and reliability.
7. Return 2-4 practical options with the assumptions used.

## Data Use

Use `scripts/route_plan.py` for the current planner implementation. Its output is JSON and is based on the bundled SQLite graph.

Important limits:

- The current planner is static graph-based.
- `--depart` is accepted for compatibility, but it does not calculate timetable-dependent waiting time.
- Use the reported metadata to judge freshness.

## Data Files

- Primary database: `assets/data/shenzhen_transit.sqlite`
- Data-source notes: read `references/data_sources.md` before importing or refreshing data.
- Routing rules: read `references/routing_rules.md` before changing ranking, transfer penalties, or walking assumptions.

## Data Freshness

Shenzhen bus routes and timetables change frequently. If the database has no `metadata.data_updated_at` value, or if the value is old, disclose that the result is based on local static data and recommend live verification for time-sensitive travel.

## Importing Data

Import GTFS static data:

```bash
python3 scripts/import_gtfs.py /path/to/gtfs-folder --db assets/data/shenzhen_transit.sqlite --source-name "source label" --data-updated-at "YYYY-MM-DD"
```

Expected GTFS files include `stops.txt`, `routes.txt`, `trips.txt`, and `stop_times.txt`. `transfers.txt` and `calendar.txt` are optional.

After importing, confirm `metadata.data_updated_at` and the imported counts if the user asked for verification or freshness.

## Response Rules

- Prefer concise route summaries over narrative.
- Include total time, boarding stop, alighting stop, transfer points, and walking segments.
- When the planner returns multiple close matches, show the matches and ask a follow-up rather than guessing.
- When the database is stale or incomplete, say so explicitly.
- If no route is found, report the failure and the best available stop matches instead of inventing a path.

## Answer Style

Be concise and route-focused. Avoid long explanations of the skill internals unless the user asks. Always mention uncertainty from stale or incomplete data.

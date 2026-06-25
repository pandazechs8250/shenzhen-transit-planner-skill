#!/usr/bin/env python3
"""Import GTFS static files into the Shenzhen transit SQLite database."""

from __future__ import annotations

import argparse
import csv
import sqlite3
from collections import defaultdict
from pathlib import Path


SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS metadata (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stops (
  stop_id TEXT PRIMARY KEY,
  stop_name TEXT NOT NULL,
  stop_lat REAL,
  stop_lon REAL
);

CREATE TABLE IF NOT EXISTS routes (
  route_id TEXT PRIMARY KEY,
  route_short_name TEXT,
  route_long_name TEXT,
  route_type TEXT,
  mode TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
  trip_id TEXT PRIMARY KEY,
  route_id TEXT NOT NULL,
  service_id TEXT,
  direction_id TEXT
);

CREATE TABLE IF NOT EXISTS stop_times (
  trip_id TEXT NOT NULL,
  arrival_time TEXT,
  departure_time TEXT,
  stop_id TEXT NOT NULL,
  stop_sequence INTEGER NOT NULL,
  PRIMARY KEY (trip_id, stop_sequence)
);

CREATE TABLE IF NOT EXISTS transfers (
  from_stop_id TEXT NOT NULL,
  to_stop_id TEXT NOT NULL,
  transfer_seconds INTEGER NOT NULL,
  transfer_type TEXT,
  PRIMARY KEY (from_stop_id, to_stop_id)
);

CREATE TABLE IF NOT EXISTS edges (
  from_stop_id TEXT NOT NULL,
  to_stop_id TEXT NOT NULL,
  route_id TEXT,
  route_name TEXT,
  mode TEXT NOT NULL,
  travel_seconds INTEGER NOT NULL,
  PRIMARY KEY (from_stop_id, to_stop_id, route_id, mode)
);

CREATE INDEX IF NOT EXISTS idx_stops_name ON stops(stop_name);
CREATE INDEX IF NOT EXISTS idx_edges_from ON edges(from_stop_id);
CREATE INDEX IF NOT EXISTS idx_transfers_from ON transfers(from_stop_id);
"""


def read_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def route_mode(route_type: str) -> str:
    return {
        "0": "tram",
        "1": "metro",
        "2": "rail",
        "3": "bus",
        "4": "ferry",
        "5": "cable_tram",
        "6": "aerial_lift",
        "7": "funicular",
    }.get(str(route_type), "transit")


def seconds(value: str | None) -> int | None:
    if not value:
        return None
    parts = value.split(":")
    if len(parts) != 3:
        return None
    try:
        h, m, s = (int(p) for p in parts)
    except ValueError:
        return None
    return h * 3600 + m * 60 + s


def reset_tables(conn: sqlite3.Connection) -> None:
    for table in ("stops", "routes", "trips", "stop_times", "transfers", "edges"):
        conn.execute(f"DELETE FROM {table}")


def import_gtfs(gtfs_dir: Path, db: Path, source_name: str, data_updated_at: str) -> None:
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db)
    conn.executescript(SCHEMA)
    reset_tables(conn)

    stops = read_rows(gtfs_dir / "stops.txt")
    routes = read_rows(gtfs_dir / "routes.txt")
    trips = read_rows(gtfs_dir / "trips.txt")
    stop_times = read_rows(gtfs_dir / "stop_times.txt")
    transfers = read_rows(gtfs_dir / "transfers.txt")

    conn.executemany(
        "INSERT INTO stops(stop_id, stop_name, stop_lat, stop_lon) VALUES (?, ?, ?, ?)",
        [
            (
                row.get("stop_id", ""),
                row.get("stop_name", ""),
                row.get("stop_lat") or None,
                row.get("stop_lon") or None,
            )
            for row in stops
            if row.get("stop_id") and row.get("stop_name")
        ],
    )

    route_by_id: dict[str, dict[str, str]] = {}
    for row in routes:
        route_id = row.get("route_id", "")
        if not route_id:
            continue
        mode = route_mode(row.get("route_type", ""))
        route_by_id[route_id] = row | {"mode": mode}
        conn.execute(
            """
            INSERT INTO routes(route_id, route_short_name, route_long_name, route_type, mode)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                route_id,
                row.get("route_short_name"),
                row.get("route_long_name"),
                row.get("route_type"),
                mode,
            ),
        )

    trip_route: dict[str, str] = {}
    for row in trips:
        trip_id = row.get("trip_id", "")
        route_id = row.get("route_id", "")
        if not trip_id or not route_id:
            continue
        trip_route[trip_id] = route_id
        conn.execute(
            "INSERT INTO trips(trip_id, route_id, service_id, direction_id) VALUES (?, ?, ?, ?)",
            (trip_id, route_id, row.get("service_id"), row.get("direction_id")),
        )

    stop_times_by_trip: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in stop_times:
        trip_id = row.get("trip_id", "")
        stop_id = row.get("stop_id", "")
        seq = row.get("stop_sequence", "")
        if not trip_id or not stop_id or not seq:
            continue
        conn.execute(
            """
            INSERT INTO stop_times(trip_id, arrival_time, departure_time, stop_id, stop_sequence)
            VALUES (?, ?, ?, ?, ?)
            """,
            (trip_id, row.get("arrival_time"), row.get("departure_time"), stop_id, int(seq)),
        )
        stop_times_by_trip[trip_id].append(row)

    edge_best: dict[tuple[str, str, str, str], int] = {}
    for trip_id, rows in stop_times_by_trip.items():
        rows.sort(key=lambda r: int(r.get("stop_sequence", "0")))
        route_id = trip_route.get(trip_id)
        if not route_id:
            continue
        route = route_by_id.get(route_id, {})
        route_name = route.get("route_short_name") or route.get("route_long_name") or route_id
        mode = route.get("mode", "transit")
        for prev, curr in zip(rows, rows[1:]):
            from_id = prev.get("stop_id", "")
            to_id = curr.get("stop_id", "")
            depart = seconds(prev.get("departure_time")) or seconds(prev.get("arrival_time"))
            arrive = seconds(curr.get("arrival_time")) or seconds(curr.get("departure_time"))
            if not from_id or not to_id or depart is None or arrive is None:
                continue
            travel = arrive - depart
            if travel <= 0:
                continue
            key = (from_id, to_id, route_id, mode)
            edge_best[key] = min(edge_best.get(key, travel), travel)

    conn.executemany(
        """
        INSERT INTO edges(from_stop_id, to_stop_id, route_id, route_name, mode, travel_seconds)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            (from_id, to_id, route_id, route_by_id.get(route_id, {}).get("route_short_name") or route_by_id.get(route_id, {}).get("route_long_name") or route_id, mode, travel)
            for (from_id, to_id, route_id, mode), travel in edge_best.items()
        ],
    )

    for row in transfers:
        from_stop = row.get("from_stop_id", "")
        to_stop = row.get("to_stop_id", "")
        transfer_seconds = row.get("min_transfer_time") or "300"
        if from_stop and to_stop:
            conn.execute(
                """
                INSERT OR REPLACE INTO transfers(from_stop_id, to_stop_id, transfer_seconds, transfer_type)
                VALUES (?, ?, ?, ?)
                """,
                (from_stop, to_stop, int(transfer_seconds), row.get("transfer_type")),
            )

    metadata = {
        "source_name": source_name,
        "data_updated_at": data_updated_at,
        "imported_stop_count": str(len(stops)),
        "imported_route_count": str(len(routes)),
        "imported_trip_count": str(len(trips)),
        "imported_edge_count": str(len(edge_best)),
    }
    conn.executemany(
        "INSERT OR REPLACE INTO metadata(key, value) VALUES (?, ?)",
        metadata.items(),
    )
    conn.commit()
    conn.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("gtfs_dir", type=Path)
    parser.add_argument("--db", type=Path, default=Path(__file__).resolve().parents[1] / "assets/data/shenzhen_transit.sqlite")
    parser.add_argument("--source-name", default="unknown")
    parser.add_argument("--data-updated-at", default="unknown")
    args = parser.parse_args()

    import_gtfs(args.gtfs_dir, args.db, args.source_name, args.data_updated_at)
    print(f"Imported GTFS data into {args.db}")


if __name__ == "__main__":
    main()

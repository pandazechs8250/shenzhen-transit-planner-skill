#!/usr/bin/env python3
"""Plan a simple Shenzhen transit route from the local SQLite database."""

from __future__ import annotations

import argparse
import heapq
import itertools
import json
import sqlite3
from pathlib import Path


DEFAULT_DB = Path(__file__).resolve().parents[1] / "assets/data/shenzhen_transit.sqlite"
TRANSFER_PENALTY_SECONDS = 300
BUS_UNCERTAINTY_SECONDS = 180
METRO_RANKING_BONUS_SECONDS = 120


def connect(db: Path) -> sqlite3.Connection:
    if not db.exists():
        raise FileNotFoundError(f"Transit database not found: {db}")
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    return conn


def metadata(conn: sqlite3.Connection) -> dict[str, str]:
    try:
        return {row["key"]: row["value"] for row in conn.execute("SELECT key, value FROM metadata")}
    except sqlite3.Error:
        return {}


def find_stops(conn: sqlite3.Connection, query: str, limit: int = 8) -> list[sqlite3.Row]:
    exact = list(
        conn.execute(
            "SELECT stop_id, stop_name FROM stops WHERE stop_name = ? LIMIT ?",
            (query, limit),
        )
    )
    if exact:
        return exact
    return list(
        conn.execute(
            "SELECT stop_id, stop_name FROM stops WHERE stop_name LIKE ? ORDER BY length(stop_name) LIMIT ?",
            (f"%{query}%", limit),
        )
    )


def load_graph(conn: sqlite3.Connection) -> dict[str, list[dict[str, object]]]:
    graph: dict[str, list[dict[str, object]]] = {}
    for row in conn.execute(
        """
        SELECT from_stop_id, to_stop_id, route_id, route_name, mode, travel_seconds
        FROM edges
        """
    ):
        cost = int(row["travel_seconds"])
        if row["mode"] == "bus":
            cost += BUS_UNCERTAINTY_SECONDS
        elif row["mode"] == "metro":
            cost = max(1, cost - METRO_RANKING_BONUS_SECONDS)
        graph.setdefault(row["from_stop_id"], []).append(
            {
                "to": row["to_stop_id"],
                "cost": cost,
                "seconds": int(row["travel_seconds"]),
                "mode": row["mode"],
                "route_id": row["route_id"],
                "route_name": row["route_name"],
                "kind": "ride",
            }
        )
    for row in conn.execute(
        "SELECT from_stop_id, to_stop_id, transfer_seconds FROM transfers"
    ):
        graph.setdefault(row["from_stop_id"], []).append(
            {
                "to": row["to_stop_id"],
                "cost": int(row["transfer_seconds"]) + TRANSFER_PENALTY_SECONDS,
                "seconds": int(row["transfer_seconds"]),
                "mode": "walk",
                "route_id": None,
                "route_name": "walk transfer",
                "kind": "transfer",
            }
        )
    return graph


def dijkstra(graph: dict[str, list[dict[str, object]]], starts: list[str], targets: set[str]) -> tuple[int, list[dict[str, object]]] | None:
    counter = itertools.count()
    queue: list[tuple[int, int, str, list[dict[str, object]]]] = []
    best: dict[str, int] = {}
    for start in starts:
        heapq.heappush(queue, (0, next(counter), start, []))
        best[start] = 0

    while queue:
        cost, _, node, path = heapq.heappop(queue)
        if node in targets:
            return cost, path
        if cost > best.get(node, 10**18):
            continue
        for edge in graph.get(node, []):
            new_cost = cost + int(edge["cost"])
            target = str(edge["to"])
            if new_cost >= best.get(target, 10**18):
                continue
            best[target] = new_cost
            heapq.heappush(queue, (new_cost, next(counter), target, path + [edge]))
    return None


def stop_names(conn: sqlite3.Connection, stop_ids: set[str]) -> dict[str, str]:
    if not stop_ids:
        return {}
    placeholders = ",".join("?" for _ in stop_ids)
    return {
        row["stop_id"]: row["stop_name"]
        for row in conn.execute(
            f"SELECT stop_id, stop_name FROM stops WHERE stop_id IN ({placeholders})",
            tuple(stop_ids),
        )
    }


def summarize(conn: sqlite3.Connection, result: tuple[int, list[dict[str, object]]], origin_name: str, destination_name: str) -> dict[str, object]:
    _, path = result
    ids = {str(edge["to"]) for edge in path}
    names = stop_names(conn, ids)
    legs: list[dict[str, object]] = []
    total_seconds = 0
    for edge in path:
        to_id = str(edge["to"])
        total_seconds += int(edge["seconds"])
        legs.append(
            {
                "kind": edge["kind"],
                "mode": edge["mode"],
                "route": edge["route_name"],
                "to_stop": names.get(to_id, to_id),
                "seconds": edge["seconds"],
            }
        )
    return {
        "origin": origin_name,
        "destination": destination_name,
        "estimated_minutes": round(total_seconds / 60),
        "legs": legs,
    }


def plan(db: Path, origin: str, destination: str) -> dict[str, object]:
    conn = connect(db)
    meta = metadata(conn)
    origin_stops = find_stops(conn, origin)
    destination_stops = find_stops(conn, destination)
    if not origin_stops or not destination_stops:
        return {
            "ok": False,
            "error": "origin_or_destination_not_found",
            "origin_matches": [dict(row) for row in origin_stops],
            "destination_matches": [dict(row) for row in destination_stops],
            "metadata": meta,
        }

    graph = load_graph(conn)
    result = dijkstra(
        graph,
        [row["stop_id"] for row in origin_stops],
        {row["stop_id"] for row in destination_stops},
    )
    if result is None:
        return {
            "ok": False,
            "error": "route_not_found",
            "origin_matches": [dict(row) for row in origin_stops],
            "destination_matches": [dict(row) for row in destination_stops],
            "metadata": meta,
        }
    summary = summarize(conn, result, origin_stops[0]["stop_name"], destination_stops[0]["stop_name"])
    summary["ok"] = True
    summary["metadata"] = meta
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--destination", required=True)
    parser.add_argument("--depart", help="Accepted for prompt compatibility; static routing ignores schedules for now.")
    args = parser.parse_args()

    try:
        result = plan(args.db, args.origin, args.destination)
    except FileNotFoundError as exc:
        result = {
            "ok": False,
            "error": "database_missing",
            "message": str(exc),
        }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

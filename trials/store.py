"""Keep the latest version of each study, as the registry sent it."""

from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import date, timedelta
from pathlib import Path

import duckdb

from trials.registry import COUNTRIES, nct_id

# Raise this when the requested fields or the table change. The next run then starts from zero.
FORMAT = 1
# The registry works with dates, not times, so a few days are read again to miss nothing.
OVERLAP = timedelta(days=3)
BATCH = 1000


class Store:
    def __init__(self, path: Path) -> None:
        self.db = duckdb.connect(str(path))
        self.db.execute("CREATE SCHEMA IF NOT EXISTS raw")
        self.db.execute("CREATE TABLE IF NOT EXISTS raw.format (version INTEGER)")
        if self.db.execute("SELECT max(version) FROM raw.format").fetchone()[0] != FORMAT:
            self.db.execute("DROP TABLE IF EXISTS raw.studies")
            self.db.execute("DELETE FROM raw.format")
            self.db.execute("INSERT INTO raw.format VALUES (?)", [FORMAT])
        self.db.execute(
            """
            CREATE TABLE IF NOT EXISTS raw.studies (
                nct_id VARCHAR PRIMARY KEY,
                last_update_posted DATE NOT NULL,
                document JSON NOT NULL
            )
            """
        )
        self.db.execute(
            """
            CREATE OR REPLACE TABLE raw.run (
                data_timestamp TIMESTAMP NOT NULL,
                processed_at TIMESTAMP NOT NULL
            )
            """
        )

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *_: object) -> None:
        self.db.close()

    def count(self) -> int:
        return self.db.execute("SELECT count(*) FROM raw.studies").fetchone()[0]

    def ids(self) -> set[str]:
        return {row[0] for row in self.db.execute("SELECT nct_id FROM raw.studies").fetchall()}

    def read_from(self) -> date | None:
        """The date to ask for changes from, or None when there is nothing stored yet."""
        newest = self.db.execute("SELECT max(last_update_posted) FROM raw.studies").fetchone()[0]
        return newest - OVERLAP if newest else None

    def save(self, studies: Iterable[dict]) -> int:
        """Add new studies and replace the ones already stored."""
        saved = 0
        batch: list[tuple] = []
        for study in studies:
            batch.append((nct_id(study), _last_update(study), json.dumps(_only_our_sites(study))))
            if len(batch) == BATCH:
                saved += self._write(batch)
                batch = []
        return saved + self._write(batch)

    def _write(self, batch: list[tuple]) -> int:
        if batch:
            # One JSON parameter is much faster than one insert for each row.
            rows = json.dumps([{"i": i, "d": d, "s": s} for i, d, s in batch])
            self.db.execute(
                """
                INSERT OR REPLACE INTO raw.studies
                SELECT row.i, row.d, row.s::JSON
                FROM (
                    SELECT unnest(
                        from_json(?::JSON, '[{"i":"VARCHAR","d":"DATE","s":"VARCHAR"}]')
                    ) AS row
                )
                """,
                [rows],
            )
        return len(batch)

    def delete(self, ids: set[str]) -> None:
        if ids:
            self.db.execute(
                "DELETE FROM raw.studies WHERE nct_id IN (SELECT unnest(?))", [sorted(ids)]
            )

    def record_run(self, data_timestamp: str, processed_at: str) -> None:
        self.db.execute("DELETE FROM raw.run")
        self.db.execute("INSERT INTO raw.run VALUES (?, ?)", [data_timestamp, processed_at])


def _last_update(study: dict) -> str:
    return study["protocolSection"]["statusModule"]["lastUpdatePostDateStruct"]["date"]


def _only_our_sites(study: dict) -> dict:
    """Big studies list hundreds of sites around the world. Keep the ones this project uses."""
    protocol = dict(study["protocolSection"])
    locations = protocol.get("contactsLocationsModule", {}).get("locations", [])
    protocol["contactsLocationsModule"] = {
        "locations": [site for site in locations if site.get("country") in COUNTRIES]
    }
    return {"protocolSection": protocol}

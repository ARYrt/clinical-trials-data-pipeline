"""Turn the finished tables into one HTML page and one JSON file."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
from jinja2 import Environment, FileSystemLoader, StrictUndefined

PHASES = (
    "Early phase 1",
    "Phase 1",
    "Phase 1 and 2",
    "Phase 2",
    "Phase 2 and 3",
    "Phase 3",
    "Phase 4",
    "No phase",
    "Observational",
)
CONDITIONS = 10
NEWEST = 10
YEARS = 10


def write_report(database: Path, folder: Path) -> None:
    with duckdb.connect(str(database), read_only=True) as db:
        summary = summarize(db)
    text = json.dumps(summary, indent=2, ensure_ascii=False)
    (folder / "summary.json").write_text(text + "\n", encoding="utf-8")
    templates = Environment(
        loader=FileSystemLoader(Path(__file__).parent),
        autoescape=True,
        trim_blocks=True,
        lstrip_blocks=True,
        undefined=StrictUndefined,
    )
    page = templates.get_template("report.html").render(summary)
    (folder / "report.html").write_text(page, encoding="utf-8")


def summarize(db: duckdb.DuckDBPyConnection) -> dict:
    def rows(sql: str, *values: object) -> list[dict]:
        cursor = db.execute(sql, list(values))
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

    run = rows(
        """
        SELECT strftime(data_timestamp, '%Y-%m-%d') AS data_date,
               strftime(processed_at, '%Y-%m-%d') AS processed_date,
               year(data_timestamp) AS data_year
        FROM raw.run
        """
    )[0]
    data_year = run.pop("data_year")
    phases = {
        row["phase"]: row["open_studies"]
        for row in rows("SELECT phase, open_studies FROM marts.open_by_phase")
    }
    years = {
        row["registered_year"]: row["studies"]
        for row in rows("SELECT * FROM marts.registered_by_year")
    }
    return {
        **run,
        "stored_studies": db.execute("SELECT count(*) FROM raw.studies").fetchone()[0],
        "open_studies": db.execute("SELECT count(*) FROM marts.open_studies").fetchone()[0],
        "countries": rows(
            """
            SELECT country AS name, open_studies AS studies, open_sites AS sites
            FROM marts.open_by_country ORDER BY studies DESC, name
            """
        ),
        "phases": [{"name": name, "studies": phases.get(name, 0)} for name in PHASES],
        "conditions": rows(
            """
            SELECT condition_name AS name, open_studies AS studies
            FROM marts.open_by_condition ORDER BY studies DESC, name LIMIT ?
            """,
            CONDITIONS,
        ),
        "years": [
            {"name": str(year), "studies": years.get(year, 0)}
            for year in range(data_year - YEARS + 1, data_year + 1)
        ],
        "newest": rows(
            """
            SELECT nct_id, title, countries, strftime(first_posted, '%Y-%m-%d') AS first_posted
            FROM marts.open_studies ORDER BY open_studies.first_posted DESC, nct_id DESC LIMIT ?
            """,
            NEWEST,
        ),
    }

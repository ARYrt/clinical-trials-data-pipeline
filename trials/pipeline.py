"""Download, model, check and publish. The published data changes only if every step works."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from trials.registry import Registry
from trials.report import write_report
from trials.store import Store

log = logging.getLogger("trials")

TRANSFORM = Path(__file__).resolve().parent.parent / "transform"
DATABASE = "trials.duckdb"
POINTER = "current"
KEEP_RELEASES = 2
MAX_SHRINK = 0.05


class PipelineError(RuntimeError):
    """The new data was not good enough to publish."""


def update(registry: Registry, data_dir: Path, *, full: bool = False) -> Path:
    """Build a new release next to the current one, then switch to it."""
    now = datetime.now(UTC)
    releases = data_dir / "releases"
    release = releases / now.strftime("%Y%m%dT%H%M%S%fZ")
    previous = current_release(data_dir)
    release.mkdir(parents=True)
    try:
        database = release / DATABASE
        if previous:
            shutil.copyfile(previous / DATABASE, database)
        _download(registry, database, now, full=full)
        _run_dbt(database, release)
        write_report(database, release)
    except BaseException:
        shutil.rmtree(release, ignore_errors=True)
        raise
    _switch_to(release, data_dir)
    for old in sorted(releases.iterdir())[:-KEEP_RELEASES]:
        shutil.rmtree(old)
    return release


def current_release(data_dir: Path) -> Path | None:
    pointer = data_dir / POINTER
    if not pointer.exists():
        return None
    release = data_dir / "releases" / pointer.read_text().strip()
    return release if (release / DATABASE).exists() else None


def _download(registry: Registry, database: Path, now: datetime, *, full: bool) -> None:
    with Store(database) as store:
        before = store.count()
        since = None if full else store.read_from()
        version = registry.version()

        saved = store.save(registry.studies(updated_since=since))
        log.info("Downloaded %s studies (%s)", saved, f"changed since {since}" if since else "all")

        # A study can leave the six countries or the registry. The list of changes does not
        # show that, so compare the IDs with the registry's own list.
        listed = registry.all_ids()
        missing = listed - store.ids()
        store.save(registry.studies_by_id(missing))
        gone = store.ids() - listed
        store.delete(gone)
        log.info("Compared with the registry: %s added, %s removed", len(missing), len(gone))

        if registry.version() != version:
            raise PipelineError("the registry changed its data during the download; run it again")
        after = store.count()
        if after == 0:
            raise PipelineError("there are no studies")
        if after < before * (1 - MAX_SHRINK):
            raise PipelineError(f"studies fell from {before} to {after}, which looks like an error")
        store.record_run(version, now.replace(tzinfo=None).isoformat())
        log.info("%s studies stored", after)


def _run_dbt(database: Path, release: Path) -> None:
    """Build the tables and run their tests. dbt returns an error if any test fails."""
    work = release / "dbt"
    result = subprocess.run(
        [sys.executable, "-m", "dbt.cli.main", "--no-use-colors", "build"]
        + ["--project-dir", str(TRANSFORM), "--profiles-dir", str(TRANSFORM)]
        + ["--target-path", str(work.resolve()), "--log-path", str(work.resolve())],
        env={
            **os.environ,
            "TRIALS_DATABASE": str(database.resolve()),
            "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
        },
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise PipelineError(f"the tables or their checks failed\n{result.stdout}{result.stderr}")
    shutil.rmtree(work, ignore_errors=True)
    log.info("Tables built and every check passed")


def _switch_to(release: Path, data_dir: Path) -> None:
    """Replacing one small file is a single step, so readers see the old release or the new one."""
    pointer = data_dir / POINTER
    temporary = data_dir / f"{POINTER}.new"
    temporary.write_text(release.name)
    temporary.replace(pointer)

"""Run the whole pipeline, dbt included, on invented studies."""

import json

import pytest

from trials.pipeline import PipelineError, current_release, update


def summary(data_dir):
    return json.loads((current_release(data_dir) / "summary.json").read_text(encoding="utf-8"))


def counts(rows):
    return {row["name"]: row["studies"] for row in rows if row["studies"]}


def test_counts_and_report(tmp_path, study, registry):
    update(
        registry(
            study(1, sites=[("Colombia", "RECRUITING"), ("Colombia", "RECRUITING")]),
            study(2, sites=[("Colombia", "RECRUITING"), ("Peru", "RECRUITING")], phases=["NA"]),
            # Not open here: the site in Chile has not started, the open one is in Spain.
            study(3, sites=[("Chile", "NOT_YET_RECRUITING"), ("Spain", "RECRUITING")]),
            study(4, status="COMPLETED"),
            study(5, conditions=["asthma", "Breast Neoplasms", "Breast cancer"], phases=None),
            study(6, title="<script>alert(1)</script>", conditions=["ASTHMA"]),
        ),
        tmp_path,
    )
    result = summary(tmp_path)
    assert result["stored_studies"] == 6
    assert result["open_studies"] == 4
    assert counts(result["countries"]) == {"Colombia": 4, "Peru": 1}
    assert result["countries"][0]["sites"] == 5
    assert counts(result["phases"]) == {"Phase 3": 2, "No phase": 2}
    assert counts(result["conditions"]) == {"Asthma": 4, "Breast Cancer": 1}
    assert counts(result["years"]) == {"2025": 6}

    page = (current_release(tmp_path) / "report.html").read_text(encoding="utf-8")
    assert "data from <time>2026-06-02</time>" in page
    assert "&lt;script&gt;alert(1)" in page
    assert "<script" not in page


def test_second_run_downloads_only_changes(tmp_path, study, registry):
    source = registry(
        study(1, updated="2026-01-01"), *[study(n, updated="2026-01-01") for n in range(10, 50)]
    )
    source.put(study(2), study(3))
    update(source, tmp_path)

    source.sent.clear()
    source.put(
        study(2, status="COMPLETED", updated="2026-06-05"),  # closed
        study(4, updated="2026-06-05"),  # new
        study(5, updated="2020-01-01"),  # old study that just added a site in these countries
    )
    del source.current["NCT00000003"]  # left the registry
    update(source, tmp_path)

    assert sorted(source.sent) == ["NCT00000002", "NCT00000004", "NCT00000005"]
    assert summary(tmp_path)["stored_studies"] == 44
    assert summary(tmp_path)["open_studies"] == 43


def test_bad_data_never_replaces_good_data(tmp_path, study, registry):
    good = [study(n) for n in range(1, 5)]
    update(registry(*good), tmp_path)
    release = current_release(tmp_path)

    unknown_status = registry(*good, study(5, status="SOMETHING_NEW"))
    with pytest.raises(PipelineError, match="checks failed"):
        update(unknown_status, tmp_path)

    almost_empty = registry(good[0])
    with pytest.raises(PipelineError, match="fell from 4 to 1"):
        update(almost_empty, tmp_path, full=True)

    changed_halfway = registry(*good)
    changed_halfway.versions = ["2026-06-02T10:00:00", "2026-06-03T10:00:00"]
    with pytest.raises(PipelineError, match="during the download"):
        update(changed_halfway, tmp_path)

    assert current_release(tmp_path) == release
    assert summary(tmp_path)["open_studies"] == 4
    assert list((tmp_path / "releases").iterdir()) == [release]


def test_empty_registry_is_an_error(tmp_path, registry):
    with pytest.raises(PipelineError, match="no studies"):
        update(registry(), tmp_path)
    assert current_release(tmp_path) is None

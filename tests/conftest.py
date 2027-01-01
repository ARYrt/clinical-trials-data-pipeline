import pytest


def make_study(number, **changes):
    """An invented study. Keyword arguments replace the usual values."""
    values = {
        "title": f"Study {number}",
        "status": "RECRUITING",
        "updated": "2026-06-01",
        "sites": [("Colombia", "RECRUITING")],
        "conditions": ["Asthma"],
        "phases": ["PHASE3"],
        **changes,
    }
    return {
        "protocolSection": {
            "identificationModule": {"nctId": f"NCT{number:08}", "briefTitle": values["title"]},
            "statusModule": {
                "overallStatus": values["status"],
                "studyFirstPostDateStruct": {"date": "2025-03-10"},
                "lastUpdatePostDateStruct": {"date": values["updated"]},
            },
            "conditionsModule": {"conditions": values["conditions"]},
            "designModule": {"studyType": "INTERVENTIONAL", "phases": values["phases"]},
            "contactsLocationsModule": {
                "locations": [
                    {"city": "Somewhere", "country": country, "status": status}
                    for country, status in values["sites"]
                ]
            },
        }
    }


class FakeRegistry:
    """Keeps studies in memory and answers like the real registry."""

    def __init__(self, *studies):
        self.versions = ["2026-06-02T10:00:00"]
        self.current = {}
        self.sent = []
        self.put(*studies)

    def put(self, *studies):
        for study in studies:
            self.current[study["protocolSection"]["identificationModule"]["nctId"]] = study

    def version(self):
        return self.versions.pop(0) if len(self.versions) > 1 else self.versions[0]

    def all_ids(self):
        return set(self.current)

    def studies(self, updated_since=None):
        for study in self.current.values():
            updated = study["protocolSection"]["statusModule"]["lastUpdatePostDateStruct"]["date"]
            if updated_since is None or updated >= str(updated_since):
                yield self._send(study)

    def studies_by_id(self, ids):
        for nct_id in ids:
            yield self._send(self.current[nct_id])

    def _send(self, study):
        self.sent.append(study["protocolSection"]["identificationModule"]["nctId"])
        return study


@pytest.fixture
def study():
    return make_study


@pytest.fixture
def registry():
    return FakeRegistry

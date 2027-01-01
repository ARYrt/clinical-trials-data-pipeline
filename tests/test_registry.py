import pytest
import requests

from trials.registry import FIELDS, Registry, RegistryError


class Response:
    def __init__(self, body, status=200):
        self.body, self.status = body, status

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(f"status {self.status}")

    def json(self):
        return self.body


class Session:
    """Answers with the given pages in order and remembers what was asked."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.asked = []

    def get(self, url, params, timeout):
        self.asked.append(params)
        return self.responses.pop(0)


def page(*ids, total=None, token=None):
    body = {"studies": [{"protocolSection": {"identificationModule": {"nctId": i}}} for i in ids]}
    if total is not None:
        body["totalCount"] = total
    if token:
        body["nextPageToken"] = token
    return Response(body)


def test_reads_every_page():
    session = Session(page("NCT1", "NCT2", total=3, token="next"), page("NCT3"))
    assert Registry(session).all_ids() == {"NCT1", "NCT2", "NCT3"}
    assert session.asked[1]["pageToken"] == "next"


@pytest.mark.parametrize(
    "pages",
    [
        [page("NCT1", total=2)],
        [page("NCT1", total=2, token="a"), page("NCT1", token="a")],
        [Response({"message": "busy"})],
        [Response({}, status=503)],
    ],
    ids=["too few studies", "same page twice", "no studies in the page", "server error"],
)
def test_incomplete_downloads_fail(pages):
    with pytest.raises(RegistryError):
        Registry(Session(*pages)).all_ids()


def test_long_id_lists_are_split():
    ids = {f"NCT{number:08}" for number in range(250)}
    ordered = sorted(ids)
    session = Session(page(*ordered[:200], total=200), page(*ordered[200:], total=50))
    assert len(list(Registry(session).studies_by_id(ids))) == 250


def test_contact_details_are_never_requested():
    private = ("contacts", "officials", "email", "phone", "responsibleparty", "investigator")
    for field in FIELDS:
        last_parts = field.split(".", 2)[2].lower()
        assert not any(word in last_parts for word in private), field

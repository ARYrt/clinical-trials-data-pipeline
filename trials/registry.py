"""Read studies from the ClinicalTrials.gov API."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

API = "https://clinicaltrials.gov/api/v2"
COUNTRIES = ("Argentina", "Brazil", "Chile", "Colombia", "Mexico", "Peru")
PAGE_SIZE = 1000
IDS_PER_REQUEST = 200

# The registry also publishes names, emails and phones of study contacts.
# Only the fields listed here are requested, so that data never arrives.
FIELDS = (
    "protocolSection.identificationModule.nctId",
    "protocolSection.identificationModule.briefTitle",
    "protocolSection.statusModule.overallStatus",
    "protocolSection.statusModule.startDateStruct.date",
    "protocolSection.statusModule.studyFirstPostDateStruct.date",
    "protocolSection.statusModule.lastUpdatePostDateStruct.date",
    "protocolSection.conditionsModule.conditions",
    "protocolSection.designModule.studyType",
    "protocolSection.designModule.phases",
    "protocolSection.designModule.enrollmentInfo",
    "protocolSection.sponsorCollaboratorsModule.leadSponsor.class",
    "protocolSection.contactsLocationsModule.locations.city",
    "protocolSection.contactsLocationsModule.locations.country",
    "protocolSection.contactsLocationsModule.locations.status",
)
ID_FIELD = FIELDS[0]


class RegistryError(RuntimeError):
    """The registry could not be read completely."""


class Registry:
    def __init__(self, session: requests.Session | None = None, timeout: float = 60) -> None:
        self.session = session or _session()
        self.timeout = timeout

    def version(self) -> str:
        """When the registry last refreshed its data."""
        timestamp = self._get("/version", {}).get("dataTimestamp")
        if not timestamp:
            raise RegistryError("the registry did not say how recent its data is")
        return timestamp

    def all_ids(self) -> set[str]:
        return {nct_id(study) for study in self._search(_in_countries(), (ID_FIELD,))}

    def studies(self, updated_since: date | None = None) -> Iterator[dict]:
        """Every study in the six countries, or only those updated since a date."""
        query = _in_countries()
        if updated_since:
            query = f"({query}) AND AREA[LastUpdatePostDate]RANGE[{updated_since},MAX]"
        return self._search(query, FIELDS)

    def studies_by_id(self, ids: set[str]) -> Iterator[dict]:
        ordered = sorted(ids)
        for start in range(0, len(ordered), IDS_PER_REQUEST):
            chunk = ordered[start : start + IDS_PER_REQUEST]
            yield from self._search(f"AREA[NCTId]({' OR '.join(chunk)})", FIELDS)

    def _search(self, query: str, fields: tuple[str, ...]) -> Iterator[dict]:
        params = {
            "filter.advanced": query,
            "fields": "|".join(fields),
            "pageSize": PAGE_SIZE,
            "countTotal": "true",
        }
        expected = None
        seen: set[str] = set()
        tokens: set[str] = set()
        while True:
            page = self._get("/studies", params)
            if "studies" not in page:
                raise RegistryError("a page arrived without studies")
            if expected is None:
                expected = page.get("totalCount")
            for study in page["studies"]:
                seen.add(nct_id(study))
                yield study
            token = page.get("nextPageToken")
            if not token:
                break
            if token in tokens:
                raise RegistryError("the registry sent the same page twice")
            tokens.add(token)
            params = {**params, "pageToken": token}
        if len(seen) != expected:
            raise RegistryError(f"expected {expected} studies and received {len(seen)}")

    def _get(self, path: str, params: dict) -> dict:
        try:
            response = self.session.get(API + path, params=params, timeout=self.timeout)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as error:
            raise RegistryError(f"could not read {path}: {error}") from error


def nct_id(study: dict) -> str:
    try:
        return study["protocolSection"]["identificationModule"]["nctId"]
    except KeyError as error:
        raise RegistryError("a study arrived without its ID") from error


def _in_countries() -> str:
    return " OR ".join(f"AREA[LocationCountry]{country}" for country in COUNTRIES)


def _session() -> requests.Session:
    session = requests.Session()
    session.headers["User-Agent"] = "clinical-trials-data-pipeline"
    retry = Retry(total=5, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session

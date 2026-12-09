from typing import TypedDict


class EpidemiologicalRecord(TypedDict):
    source: str
    disease: str
    country: str
    country_code: str
    region: str
    date: str
    cases: int

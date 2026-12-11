"""
Connector for the ECDC Surveillance Atlas of Infectious Diseases.

Two ways to get data:
  * EcdcAtlasClient   -> calls the public REST API and saves the responses in data/raw
  * LocalAtlasSource  -> reads responses already saved in data/raw
                         (layout produced by extractor.py:
                          data/raw/measure_<id>/measure_<id>.json | .csv)

Both return the same thing: a list of "Atlas result" dicts, i.e. the items of the
API's ``MeasureResults`` list (keys: dGeoMnemonic, TimeCode, YValue, N, NMissing...).
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests

# The Atlas sits behind a bot-protection layer that answers 404 to the default
# python-requests User-Agent. A browser-like User-Agent is required.
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
}


class AtlasError(RuntimeError):
    """Raised when the Atlas returns no usable data."""


def dotnet_date_to_time_code(value: str, resolution: str = "M") -> str:
    """'/Date(915148800000+0000)/' -> '1999-01' (monthly) or '1999' (yearly)."""
    match = re.search(r"/Date\((-?\d+)", value or "")
    if not match:
        raise ValueError(f"Not a .NET JSON date: {value!r}")
    dt = datetime.fromtimestamp(int(match.group(1)) / 1000, tz=timezone.utc)
    return dt.strftime("%Y-%m") if resolution == "M" else dt.strftime("%Y")


# ---------------------------------------------------------------------------
# Live API
# ---------------------------------------------------------------------------
class EcdcAtlasClient:
    def __init__(
        self,
        base_url: str,
        timeout: int = 180,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)

    def _get(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        response = self.session.get(
            f"{self.base_url}/{endpoint}", params=params, timeout=self.timeout
        )
        response.raise_for_status()
        return response.json()

    # --- metadata -----------------------------------------------------------
    def get_indicator_measure(self, measure_id: int) -> dict[str, Any]:
        return self._get("GetIndicatorMeasure", {"measureId": measure_id})

    def get_time_span(self, measure_id: int, preferred: str = "M") -> tuple[str, str, str]:
        """Return (start, end_exclusive, resolution); falls back from M to Y."""
        for resolution in dict.fromkeys([preferred, "M", "Y"]):
            data = self._get(
                "GetValueSpanForMeasure",
                {"measureId": measure_id, "timeResolution": resolution},
            )
            spans = data.get("ValueSpans") or []
            if spans and spans[0].get("MinDatetime") and spans[0].get("MaxDatetimeExcl"):
                return (
                    dotnet_date_to_time_code(spans[0]["MinDatetime"], resolution),
                    dotnet_date_to_time_code(spans[0]["MaxDatetimeExcl"], resolution),
                    resolution,
                )
        raise AtlasError(f"Measure {measure_id}: no monthly or yearly data")

    # --- data ---------------------------------------------------------------
    def get_results(
        self, measure_id: int, start: str, end_excl: str, geo_level: int = 2
    ) -> dict[str, Any]:
        return self._get(
            "GetMeasureResultsForTimePeriodAndGeoLevel",
            {
                "measureIds": measure_id,
                "timeCodes": "",
                "startTimeCode": start,
                "endTimeCodeExcl": end_excl,
                "geoLevel": geo_level,
            },
        )

    def download_measure(
        self,
        measure_id: int,
        raw_dir: Path,
        geo_level: int = 2,
        resolution: str = "M",
    ) -> Path:
        """Download every period of one measure and save the raw JSON response."""
        start, end_excl, res = self.get_time_span(measure_id, resolution)
        data = self.get_results(measure_id, start, end_excl, geo_level)
        if not data.get("MeasureResults"):
            raise AtlasError(f"Measure {measure_id}: empty MeasureResults")

        try:
            label = self.get_indicator_measure(measure_id).get("Label")
        except Exception:  # label is optional metadata
            label = None
        data["_extraction"] = {
            "measure_id": measure_id,
            "measure_label": label,
            "start": start,
            "end_excl": end_excl,
            "time_resolution": res,
            "geo_level": geo_level,
            "extracted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }

        folder = Path(raw_dir) / f"measure_{measure_id}"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"measure_{measure_id}.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return path


# ---------------------------------------------------------------------------
# Local files (data/raw)
# ---------------------------------------------------------------------------
# Column names written by extractor.py's CSV -> Atlas field names
_CSV_TO_ATLAS = {
    "geo": "dGeoMnemonic",
    "time": "TimeCode",
    "month": "TimeCode",
    "value": "YValue",
    "confirmed_cases": "YValue",
    "n_reported": "N",
    "n_missing": "NMissing",
}


class LocalAtlasSource:
    def __init__(self, raw_dir: Path) -> None:
        self.raw_dir = Path(raw_dir)

    def _find_file(self, measure_id: int) -> Path | None:
        candidates = [
            self.raw_dir / f"measure_{measure_id}" / f"measure_{measure_id}.json",
            self.raw_dir / f"measure_{measure_id}.json",
            self.raw_dir / f"measure_{measure_id}" / f"measure_{measure_id}.csv",
            self.raw_dir / f"measure_{measure_id}.csv",
        ]
        return next((c for c in candidates if c.exists()), None)

    def available_measures(self) -> list[int]:
        ids = set()
        for p in self.raw_dir.rglob("measure_*.*"):
            m = re.fullmatch(r"measure_(\d+)\.(json|csv)", p.name)
            if m:
                ids.add(int(m.group(1)))
        return sorted(ids)

    def load_measure(self, measure_id: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Return (atlas_results, extraction_metadata) for one measure."""
        path = self._find_file(measure_id)
        if path is None:
            raise FileNotFoundError(
                f"No raw file for measure {measure_id} in {self.raw_dir} "
                f"(expected measure_{measure_id}/measure_{measure_id}.json)"
            )

        if path.suffix == ".json":
            data = json.loads(path.read_text(encoding="utf-8"))
            results = data.get("MeasureResults") or []
            meta = data.get("_extraction", {})
        else:
            df = pd.read_csv(path).rename(columns=_CSV_TO_ATLAS)
            df = df.astype(object).where(df.notna(), None)
            results = df.to_dict(orient="records")
            meta = {}

        for r in results:
            r.setdefault("MeasureId", measure_id)
        meta = {"measure_id": measure_id, "file": str(path), **meta}
        return results, meta

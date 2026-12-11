import json

import pandas as pd
import pytest

from surveillance.agents.collector.agent import collect
from surveillance.agents.collector.connectors.ecdc_atlas import (
    EcdcAtlasClient,
    LocalAtlasSource,
    dotnet_date_to_time_code,
)
from surveillance.data_pipeline.pipeline import prepare_measure
from surveillance.data_pipeline.validation import validate
from tests.conftest import SAMPLE_DIR


def test_dotnet_date_conversion():
    assert dotnet_date_to_time_code("/Date(915148800000+0000)/") == "1999-01"
    assert dotnet_date_to_time_code("/Date(1612137600000+0000)/") == "2021-02"
    assert dotnet_date_to_time_code("/Date(1612137600000+0000)/", "Y") == "2021"
    with pytest.raises(ValueError):
        dotnet_date_to_time_code("2021-02-01")


def test_local_source_reads_sample():
    src = LocalAtlasSource(SAMPLE_DIR)
    assert 493023 in src.available_measures()
    results, meta = src.load_measure(493023)
    assert len(results) > 100
    assert {"dGeoMnemonic", "TimeCode", "YValue"} <= set(results[0])
    with pytest.raises(FileNotFoundError):
        src.load_measure(1)


def test_local_source_reads_extractor_csv(tmp_path):
    folder = tmp_path / "measure_42"
    folder.mkdir()
    pd.DataFrame({
        "measure_id": [42, 42], "measure_label": ["x", "x"], "geo": ["FR", "FR"],
        "time": ["2019-01", "2019-02"], "value": [3, None],
        "n_reported": [3, 1], "n_missing": [0, 1],
    }).to_csv(folder / "measure_42.csv", index=False)
    results, _ = LocalAtlasSource(tmp_path).load_measure(42)
    df, errors = prepare_measure(results, 42, "x", "Measles", "ECDC Atlas")
    assert errors == []
    assert df["cases"].isna().tolist() == [False, True]   # missing stays missing


def test_pipeline_normalizes_and_flags_aggregates():
    results, _ = LocalAtlasSource(SAMPLE_DIR).load_measure(493023)
    df, errors = prepare_measure(results, 493023, "Confirmed", "Measles", "ECDC Atlas", ["EU_EEA31"])
    assert errors == []
    assert df.loc[df["country_code"] == "EU_EEA31", "is_aggregate"].all()
    assert not df.loc[df["country_code"] == "FR", "is_aggregate"].any()
    assert df.loc[df["country_code"] == "EL", "country"].iloc[0] == "Greece"
    assert df["date"].str.match(r"^\d{4}-\d{2}-01$").all()


def test_validation_rejects_bad_rows():
    df = pd.DataFrame({
        "source": "ECDC Atlas", "disease": "Measles", "measure_id": 1,
        "geo_code": ["FR", "FR", None, "IT", "IT"],
        "time_code": ["2019-01", "2019-01", "2019-02", "2019/03", "2019-04"],
        "value": [1, 1, 2, 3, -5],
    })
    valid, errors = validate(df)
    assert len(valid) == 1
    assert len(errors) == 4  # duplicate, no geo, bad time code, negative


def test_collect_returns_records_and_quality(settings):
    out = collect({}, settings)
    assert out["status"] == "collection_completed"
    assert len(out["normalized_data"]) > 100
    assert "FR" in out["data_quality"]["countries"]
    assert "EU_EEA31" not in out["data_quality"]["countries"]


def test_collect_reports_missing_files(settings, tmp_path):
    out = collect({"raw_dir": str(tmp_path)}, settings)
    assert out["status"] == "collection_failed"
    assert out["normalized_data"] == []
    assert any("No raw file" in e for e in out["errors"])


class _FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class _FakeSession:
    headers: dict = {}

    def get(self, url, params=None, timeout=None):
        if url.endswith("GetValueSpanForMeasure"):
            return _FakeResponse({"ValueSpans": [{
                "MinDatetime": "/Date(915148800000+0000)/",
                "MaxDatetimeExcl": "/Date(1612137600000+0000)/"}]})
        if url.endswith("GetMeasureResultsForTimePeriodAndGeoLevel"):
            assert params["startTimeCode"] == "1999-01"
            assert params["endTimeCodeExcl"] == "2021-02"
            return _FakeResponse({"MeasureResults": [
                {"dGeoMnemonic": "FR", "TimeCode": "1999-01", "YValue": 4, "N": 4, "NMissing": 0}]})
        if url.endswith("GetIndicatorMeasure"):
            return _FakeResponse({"Label": "Reported confirmed cases"})
        raise AssertionError(url)


def test_client_download_measure(tmp_path):
    client = EcdcAtlasClient("https://example.org/rest", session=_FakeSession())
    path = client.download_measure(493023, tmp_path)
    data = json.loads(path.read_text())
    assert path.name == "measure_493023.json"
    assert data["_extraction"]["measure_label"] == "Reported confirmed cases"
    assert "Mozilla" in client.session.headers["User-Agent"]  # bot-protection workaround

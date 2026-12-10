"""Tests for AIRClient.list_series and the --list-series table."""

from unittest.mock import MagicMock

import pytest

from air_download import cli
from air_download.client import AIRClient

SERIES = [
    {"seriesNumber": 200, "description": "Sag 3D T1", "imageCount": 171},
    {"seriesNumber": 1, "description": "LOC", "imageCount": 21},
    {"seriesNumber": 5, "description": "Ax DTI b2000", "imageCount": 4800},
    {"seriesNumber": None, "description": None, "imageCount": 1},
]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("AIR_URL", "https://example.com/api/")
    c = AIRClient()
    c._jwt = "token"
    response = MagicMock()
    response.json.return_value = [dict(s) for s in SERIES]
    c._post = MagicMock(return_value=response)
    return c


def test_list_series_posts_study_to_series_endpoint(client):
    study = {"accessionNumber": "1"}
    assert len(client.list_series(study)) == 4
    endpoint = client._post.call_args.args[0]
    assert endpoint == "secure/search/series"
    assert client._post.call_args.kwargs["json"] == study


def test_list_series_inclusion_filter(client):
    out = client.list_series({}, series_inclusion="t1,dti")
    assert [s["seriesNumber"] for s in out] == [200, 5]


def test_list_series_exclusion_filter(client):
    out = client.list_series({}, series_exclusion="loc")
    assert 1 not in [s["seriesNumber"] for s in out]


def test_print_series_table_sorted_numerically(capsys):
    exam = {"accessionNumber": "1", "dateTime": "2024-01-02T10:00", "modality": "MR", "description": "BRAIN"}
    cli._print_series_table(exam, SERIES)
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("1  2024-01-02  MR  BRAIN  (4 series)")
    numbers = [line.split()[0] for line in lines[2:]]
    assert numbers == ["1", "5", "200", "None"]

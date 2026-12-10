"""Tests for the downloaded-zip completeness check."""

import io
import zipfile
from unittest.mock import MagicMock

import pytest

from air_download.client import AIRClient, IncompleteDownloadError
from air_download.utils import count_zip_images

SERIES = [
    {"seriesNumber": 5, "description": "DTI", "imageCount": 3},
    {"seriesNumber": 2, "description": "T1", "imageCount": "2"},
    {"seriesNumber": 9, "description": "odd", "imageCount": None},
]


def _zip_bytes(n_files: int) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("study/", "")
        for i in range(n_files):
            z.writestr(f"study/series/{i}.dcm", b"x")
    return buf.getvalue()


def test_count_zip_images_complete(tmp_path):
    p = tmp_path / "a.zip"
    p.write_bytes(_zip_bytes(5))
    assert count_zip_images(p, SERIES) == (5, 5)


def test_count_zip_images_ignores_directories_and_bad_counts(tmp_path):
    p = tmp_path / "a.zip"
    p.write_bytes(_zip_bytes(4))
    assert count_zip_images(p, SERIES) == (4, 5)


def test_count_zip_images_unreadable(tmp_path):
    p = tmp_path / "a.zip"
    p.write_bytes(b"not a zip")
    assert count_zip_images(p, SERIES) == (-1, 5)


def _client(monkeypatch, zip_payload: bytes) -> AIRClient:
    monkeypatch.setenv("AIR_URL", "https://example.com/api/")
    c = AIRClient()
    c._jwt = "token"
    c.search = MagicMock(return_value=[{"accessionNumber": "1"}])
    c.list_series = MagicMock(return_value=SERIES)
    c._check_download_started = MagicMock(return_value=True)

    def post(endpoint, **kwargs):
        r = MagicMock()
        if endpoint.endswith("download/start"):
            r.json.return_value = {"downloadId": "d"}
        else:
            r.headers = {"Content-Length": str(len(zip_payload))}
            r.iter_content.return_value = [zip_payload]
        return r

    c._post = post
    return c


def test_download_complete_returns_none(monkeypatch, tmp_path):
    c = _client(monkeypatch, _zip_bytes(5))
    assert c.download(accession="1", project=1, profile=1, output=tmp_path) is None
    assert (tmp_path / "1.zip").exists()


def test_download_short_raises_and_keeps_zip(monkeypatch, tmp_path):
    c = _client(monkeypatch, _zip_bytes(3))
    with pytest.raises(IncompleteDownloadError) as e:
        c.download(accession="1", project=1, profile=1, output=tmp_path)
    assert e.value.incomplete == [(tmp_path / "1.zip", 3, 5)]
    assert "3 of 5 images" in str(e.value)
    assert (tmp_path / "1.zip").exists()


def test_cli_exits_1_on_incomplete(monkeypatch, tmp_path):
    from air_download import cli

    client = MagicMock()
    client.download.side_effect = IncompleteDownloadError([(tmp_path / "1.zip", 3, 5)])
    monkeypatch.setattr(cli, "AIRClient", MagicMock(return_value=client))
    args = MagicMock(list_projects=False, list_profiles=False, list_series=False, search_only=False)
    with pytest.raises(SystemExit) as e:
        cli.main(args)
    assert e.value.code == 1

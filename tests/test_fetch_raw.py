from datetime import date, datetime, timedelta, timezone
from unittest.mock import Mock

import pytest
import requests

from jobs import fetch_player_histories, fetch_raw


def test_snapshot_filename_uses_a_utc_timestamp_and_never_overwrites(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(fetch_raw, "RAW_DIR", tmp_path)
    local_time = datetime(
        2026,
        11,
        30,
        8,
        20,
        0,
        tzinfo=timezone(timedelta(hours=5, minutes=45)),
    )
    expected_timestamp = "20261130T023500000000Z"
    assert fetch_raw.utc_timestamp(local_time) == expected_timestamp
    monkeypatch.setattr(fetch_raw, "utc_timestamp", lambda: expected_timestamp)

    snapshot = fetch_raw.save_snapshot("bootstrap-static", {"elements": []})

    assert snapshot.name == f"bootstrap-static_{expected_timestamp}.json"
    assert snapshot.read_text(encoding="utf-8") == '{\n  "elements": []\n}\n'
    with pytest.raises(FileExistsError):
        fetch_raw.save_snapshot("bootstrap-static", {"elements": []})


def test_fetch_retries_a_transient_request_failure(monkeypatch) -> None:
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"ok": True}
    session = Mock()
    session.get.side_effect = [requests.ConnectionError("temporary"), response]
    monkeypatch.setattr(fetch_raw.time, "sleep", lambda _seconds: None)

    result = fetch_raw.fetch_json(session, "https://example.test/data", attempts=2)

    assert result == {"ok": True}
    assert session.get.call_count == 2
    assert session.get.call_args.kwargs["timeout"] == fetch_raw.REQUEST_TIMEOUT


def test_player_history_path_uses_player_id_and_utc_day(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(fetch_player_histories, "PLAYER_DIR", tmp_path)

    path = fetch_player_histories.history_path(42, date(2026, 11, 30))

    assert path == tmp_path / "42_20261130.json"

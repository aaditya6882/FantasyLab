from datetime import date, datetime, timedelta, timezone
from unittest.mock import Mock

import requests

from jobs import fetch_player_histories, fetch_raw


def test_snapshot_is_saved_in_a_utc_dated_folder_and_can_be_refreshed(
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
    snapshot_date = fetch_raw.utc_date(local_time)
    monkeypatch.setattr(fetch_raw, "utc_date", lambda: snapshot_date)

    snapshot = fetch_raw.save_snapshot("bootstrap-static", {"elements": []})

    assert snapshot == tmp_path / "2026-11-30" / "bootstrap-static.json"
    assert snapshot.read_text(encoding="utf-8") == '{\n  "elements": []\n}\n'
    fetch_raw.save_snapshot("bootstrap-static", {"elements": [{"id": 42}]})
    assert '"id": 42' in snapshot.read_text(encoding="utf-8")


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


def test_player_history_path_uses_shared_snapshot_layout(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(fetch_player_histories, "RAW_DIR", tmp_path)

    path = fetch_player_histories.history_path(42, date(2026, 11, 30))

    assert path == tmp_path / "2026-11-30" / "players" / "42.json"


def test_player_history_partial_failure_returns_nonzero(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(fetch_player_histories, "RAW_DIR", tmp_path)
    monkeypatch.setattr(fetch_player_histories.time, "sleep", lambda _seconds: None)
    session = Mock()
    session.headers = Mock()
    monkeypatch.setattr(fetch_player_histories.requests, "Session", lambda: session)

    def fetch_json(_session, url):
        if url.endswith("bootstrap-static/"):
            return {"elements": [{"id": 1}, {"id": 2}]}
        if url.endswith("element-summary/1/"):
            return {"history": []}
        raise requests.ConnectionError("temporary API failure")

    monkeypatch.setattr(fetch_player_histories, "fetch_json", fetch_json)

    result = fetch_player_histories.collect_player_histories()

    assert result == 1
    assert (tmp_path / fetch_player_histories.utc_date().isoformat() / "players" / "1.json").exists()

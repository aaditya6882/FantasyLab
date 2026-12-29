from types import SimpleNamespace

from scripts import run_pipeline


def test_pipeline_stops_after_first_failed_step(monkeypatch, caplog) -> None:
    monkeypatch.setattr(run_pipeline, "load_environment", lambda *_args: None)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///test.sqlite")
    calls = []

    def failed_run(command, **_kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=7)

    monkeypatch.setattr(run_pipeline.subprocess, "run", failed_run)

    result = run_pipeline.main(["--season", "2026-27"])

    assert result == 1
    assert len(calls) == 1
    assert "Pipeline step failed: bootstrap and fixtures fetch (exit code 7)" in caplog.text

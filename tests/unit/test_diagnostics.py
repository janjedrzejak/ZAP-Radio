from zap_radio import diagnostics


def test_log_rotation_is_bounded_and_preserves_latest_events(tmp_path, monkeypatch):
    monkeypatch.setattr(diagnostics, "LOG_BYTES", 128)
    monkeypatch.setattr(diagnostics, "LOG_BACKUPS", 2)
    with diagnostics.local_diagnostics(tmp_path) as log:
        for _ in range(50):
            log.event("runtime_stop")
        log.event("session_end_confirmed")
        assert log.available
    paths = sorted((tmp_path / "diagnostics").iterdir())
    assert [path.name for path in paths] == ["radio.log", "radio.log.1", "radio.log.2"]
    assert all(path.stat().st_size <= 128 for path in paths)
    assert paths[0].read_text(encoding="utf-8").endswith("session_end_confirmed\n")


def test_unavailable_log_directory_is_reported(tmp_path):
    (tmp_path / "diagnostics").touch()
    with diagnostics.local_diagnostics(tmp_path) as log:
        assert not log.available
        log.event("session_start")

import json
import wave
from pathlib import Path

from zap_radio.audio.tools import MediaToolError
from zap_radio.database.library import LibraryStore
from zap_radio.database.store import Database
from zap_radio.library.catalog import Catalog
from zap_radio.library.sources import fingerprint


class LocalDecoder:
    def run(self, tool, args, *, timeout):
        source = Path(args[args.index("-i") + 1])
        try:
            with wave.open(str(source), "rb"):
                pass
        except (wave.Error, EOFError) as error:
            raise MediaToolError("decode_failed") from error
        return json.dumps(
            {
                "streams": [{"codec_type": "audio"}],
                "format": {
                    "duration": "1.25",
                    "tags": {"TITLE": "Test title", "artist": "Test artist"},
                },
            }
        ), ""


def write_wave(path, sample=0):
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        stream.writeframes(sample.to_bytes(2, "little", signed=True) * 10000)


def test_folder_import_validates_and_tracks_changes_without_writing_source(tmp_path):
    database = Database(tmp_path / "radio.sqlite3")
    database.initialize()
    music = tmp_path / "music"
    music.mkdir()
    source = music / "Piosenka ą.wav"
    write_wave(source)
    original = fingerprint(source), source.stat().st_mtime_ns
    (music / "broken.wav").write_bytes(b"not audio")
    (music / "irrelevant.txt").touch()
    store = LibraryStore(database)
    catalog = Catalog(store, LocalDecoder(), lambda: False)
    assert catalog.import_paths([music], lambda: None) == 2
    invalid, valid = sorted(store.tracks(), key=lambda track: track.status)
    assert invalid.status == "invalid"
    assert (valid.title, valid.artist, valid.duration_ms) == ("Test title", "Test artist", 1250)
    assert (fingerprint(source), source.stat().st_mtime_ns) == original
    write_wave(source, 256)
    catalog.refresh()
    updated = next(track for track in store.tracks() if track.id == valid.id)
    assert updated.digest != valid.digest and updated.status == "verified"
    source.unlink()
    catalog.refresh()
    updated = next(track for track in store.tracks() if track.id == valid.id)
    assert updated.status == "missing" and not updated.digest


def test_real_probe_and_decode_for_wav_and_mp3(media_tools, tmp_path):
    database = Database(tmp_path / "radio.sqlite3")
    database.initialize()
    source = tmp_path / "original.wav"
    write_wave(source, 128)
    mp3 = tmp_path / "metadata.mp3"
    media_tools.run(
        "ffmpeg",
        [
            "-v",
            "error",
            "-i",
            str(source),
            "-metadata",
            "title=Fixture name",
            "-metadata",
            "artist=Fixture artist",
            str(mp3),
        ],
        timeout=20,
    )
    corrupted = tmp_path / "invalid.mp3"
    corrupted.write_bytes(b"broken mp3")
    store = LibraryStore(database)
    catalog = Catalog(store, media_tools, lambda: False)
    originals = [fingerprint(path) for path in (source, mp3, corrupted)]
    assert catalog.import_paths([tmp_path], lambda: None) == 3
    tracks = {track.path.name: track for track in store.tracks()}
    assert tracks[source.name].status == "verified"
    assert (tracks[mp3.name].title, tracks[mp3.name].artist) == ("Fixture name", "Fixture artist")
    assert tracks[corrupted.name].status == "invalid"
    assert [fingerprint(path) for path in (source, mp3, corrupted)] == originals


def test_folder_import_continues_when_one_subfolder_is_denied(tmp_path, monkeypatch):
    database = Database(tmp_path / "radio.sqlite3")
    database.initialize()
    denied = tmp_path / "denied"
    original = tmp_path / "reachable" / "track.wav"
    original.parent.mkdir()
    write_wave(original)
    store = LibraryStore(database)
    catalog = Catalog(store, LocalDecoder(), lambda: False)
    errors = []

    def walk(root, *, follow_symlinks, on_error):
        assert root == tmp_path and not follow_symlinks
        on_error(PermissionError(str(denied)))
        yield original.parent, [], [original.name]

    monkeypatch.setattr(Path, "walk", walk)
    assert catalog.import_paths([tmp_path], lambda: None, on_error=errors.append) == 1
    assert isinstance(errors[0], PermissionError)
    assert [track.path for track in store.tracks()] == [original]

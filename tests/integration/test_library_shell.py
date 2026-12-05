import math
import wave
from array import array
from unittest.mock import Mock

from PySide6.QtCore import Q_ARG, QMetaObject, QObject, QUrl

from zap_radio.core.safety import SafetyService
from zap_radio.database.store import Database
from zap_radio.library.playlists import PlaylistPlayback
from zap_radio.library.service import LibraryService
from zap_radio.main import load_shell
from zap_radio.ui.controller import ShellController
from zap_radio.ui.library import LibraryControls


def test_shell_imports_and_normalizes_without_blocking_operator(
    qapp,
    qtbot,
    media_tools,
    tmp_path,
):
    database = Database(tmp_path / "profile.sqlite3")
    safety = SafetyService(database)
    service = LibraryService(database, media_tools.directory)
    playback = PlaylistPlayback(service, Mock(), lambda: False)
    controls = LibraryControls(service, playback)
    controller = ShellController(safety, library=controls)
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    music = tmp_path / "music"
    music.mkdir()
    with wave.open(str(music / "synthetic.wav"), "wb") as stream:
        rate = 16000
        stream.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        samples = array(
            "h", (round(1200 * math.sin(2 * math.pi * 440 * t / rate)) for t in range(rate * 4))
        )
        stream.writeframes(samples.tobytes())

    def ready():
        controls.refresh()
        return controls.readyCount == 1

    service.start()
    try:
        window.setProperty("currentPage", 2)
        tracks = window.findChild(QObject, "libraryTracks")
        name = window.findChild(QObject, "newPlaylistName")
        create = window.findChild(QObject, "createPlaylistButton")
        assert QMetaObject.invokeMethod(
            controls, "importFolder", Q_ARG(QUrl, QUrl.fromLocalFile(str(music)))
        )
        stop = window.findChild(QObject, "emergencyStopButton")
        assert QMetaObject.invokeMethod(stop, "clicked")
        assert safety.snapshot.emergency_stop
        qtbot.waitUntil(ready, timeout=25000)
        assert tracks.property("count") == 1
        name.setProperty("text", "Długa przerwa")
        assert QMetaObject.invokeMethod(create, "clicked")

        def playlist_available():
            controls.refresh()
            return bool(controls.playlists)

        qtbot.waitUntil(playlist_available, timeout=5000)
        playlist = controls.playlists[0]
        assert playlist["name"] == "Długa przerwa"
        controls.setPlaylistMember(playlist["playlistId"], controls.tracks[0]["trackId"], True)
        qtbot.waitUntil(lambda: playlist["playlistId"] in service.ready_playlists, timeout=5000)
        controls.search("brak dopasowania")
        assert tracks.property("count") == 0
        controls.search("synthetic")
        assert tracks.property("count") == 1
    finally:
        window.close()
        service.close()
        safety.finish()

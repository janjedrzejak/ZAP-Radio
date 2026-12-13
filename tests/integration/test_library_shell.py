import math
import sys
import wave
from array import array
from pathlib import Path
from threading import Event
from unittest.mock import Mock

import pytest
from PySide6.QtCore import Q_ARG, QMetaObject, QObject, QPointF, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtQml import QQmlExpression, qmlContext
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QAbstractItemView, QDialogButtonBox, QFileDialog

from zap_radio.audio.tools import MediaToolError
from zap_radio.core.safety import SafetyService
from zap_radio.database.store import Database
from zap_radio.library.normalization import Loudness
from zap_radio.library.playlists import PlaylistPlayback
from zap_radio.library.service import LibraryService
from zap_radio.library.sources import FileStamp, Source, fingerprint
from zap_radio.main import load_shell
from zap_radio.ui.controller import ShellController
from zap_radio.ui.library import LibraryControls


def test_file_picker_imports_multiple_selected_files(qapp, qtbot, tmp_path, monkeypatch):
    library, controller, safety = library_shell(tmp_path)
    import_paths = Mock(return_value=True)
    monkeypatch.setattr(library, "import_paths", import_paths)
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    window.setProperty("currentPage", 2)
    button = window.findChild(QQuickItem, "importMusicFilesButton")
    first = tmp_path / "A Piosenka ą.wav"
    middle = tmp_path / "B Przerwa.wav"
    last = tmp_path / "C Piosenka ć.mp3"
    for path in (first, middle, last):
        path.touch()

    def open_picker():
        assert QMetaObject.invokeMethod(button, "clicked")
        (picker,) = [
            widget
            for widget in qapp.topLevelWidgets()
            if isinstance(widget, QFileDialog) and widget.isVisible()
        ]
        assert picker.windowModality() == Qt.WindowModality.NonModal
        picker.setDirectory(str(tmp_path))
        (file_list,) = [
            view
            for view in picker.findChildren(QAbstractItemView)
            if view.objectName() in ("listView", "treeView") and view.isVisible()
        ]
        qtbot.waitUntil(lambda: file_list.model().rowCount(file_list.rootIndex()) == 3)
        return picker, file_list

    def select(file_list, path, modifiers=Qt.KeyboardModifier.NoModifier):
        index = file_list.model().index(str(path))
        QTest.mouseClick(
            file_list.viewport(),
            Qt.MouseButton.LeftButton,
            modifiers,
            file_list.visualRect(index).center(),
        )

    try:
        picker, file_list = open_picker()
        select(file_list, first)
        select(file_list, last, Qt.KeyboardModifier.ShiftModifier)
        assert set(picker.selectedFiles()) == {path.as_posix() for path in (first, middle, last)}
        QTest.keyClick(picker, Qt.Key.Key_Escape)
        import_paths.assert_not_called()

        picker, file_list = open_picker()
        select(file_list, first)
        select(file_list, last, Qt.KeyboardModifier.ControlModifier)
        stop = window.findChild(QQuickItem, "emergencyStopButton")
        assert QMetaObject.invokeMethod(stop, "clicked")
        assert safety.snapshot.emergency_stop
        buttons = picker.findChild(QDialogButtonBox)
        add = buttons.button(QDialogButtonBox.StandardButton.Open)
        assert add.isEnabled()
        QTest.mouseClick(add, Qt.MouseButton.LeftButton)
        assert not picker.isVisible()
        import_paths.assert_called_once()
        (selection,) = import_paths.call_args.args
        assert len(selection) == 2
        assert set(selection) == {first, last}
    finally:
        controller.library.close_file_picker()
        window.close()
        safety.finish()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows drive letters")
def test_folder_picker_changes_windows_drives(qapp, qtbot, tmp_path, monkeypatch):
    if not Path("C:/Windows").is_dir() or not Path("D:/").is_dir():
        pytest.skip("This test needs both C: and D:")
    library, controller, safety = library_shell(tmp_path)
    submit = Mock(return_value=True)
    monkeypatch.setattr(library, "import_paths", submit)
    monkeypatch.chdir("D:/")
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    window.setProperty("currentPage", 2)
    button = window.findChild(QQuickItem, "importMusicFolderButton")

    def open_picker():
        assert QMetaObject.invokeMethod(button, "clicked")
        (picker,) = [
            widget
            for widget in qapp.topLevelWidgets()
            if isinstance(widget, QFileDialog) and widget.isVisible()
        ]
        return picker

    def click_drive(picker, drive):
        urls = [Path(url.toLocalFile()) for url in picker.sidebarUrls()]
        sidebar = picker.findChild(QAbstractItemView, "sidebar")
        index = sidebar.model().index(urls.index(Path(drive)), 0)
        sidebar.scrollTo(index)
        QTest.mouseClick(
            sidebar.viewport(), Qt.MouseButton.LeftButton, pos=sidebar.visualRect(index).center()
        )
        qtbot.waitUntil(lambda: Path(picker.directory().absolutePath()) == Path(drive))

    try:
        picker = open_picker()
        assert Path(picker.directory().absolutePath()) == Path("D:/")
        click_drive(picker, "C:/")
        click_drive(picker, "D:/")
        QTest.keyClick(picker, Qt.Key.Key_Escape)
        submit.assert_not_called()
        picker = open_picker()
        click_drive(picker, "C:/")
        (view,) = [
            item
            for item in picker.findChildren(QAbstractItemView)
            if item.objectName() in ("listView", "treeView") and item.isVisible()
        ]
        index = view.model().index("C:/Windows")
        qtbot.waitUntil(lambda: view.visualRect(index).isValid())
        view.scrollTo(index)
        QTest.mouseClick(
            view.viewport(), Qt.MouseButton.LeftButton, pos=view.visualRect(index).center()
        )
        assert [Path(path) for path in picker.selectedFiles()] == [Path("C:/Windows")]
        stop = window.findChild(QQuickItem, "emergencyStopButton")
        assert stop.isEnabled() and QMetaObject.invokeMethod(stop, "clicked")
        assert safety.snapshot.emergency_stop and picker.isVisible()
        picker.accept()
        submit.assert_called_once_with((Path("C:/Windows"),))
    finally:
        controller.library.close_file_picker()
        window.close()
        safety.finish()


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
    nested = music / "nested"
    nested.mkdir(parents=True)
    with wave.open(str(nested / "synthetic.wav"), "wb") as stream:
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
        folder = window.findChild(QQuickItem, "importMusicFolderButton")
        assert QMetaObject.invokeMethod(folder, "clicked")
        (picker,) = [
            widget
            for widget in qapp.topLevelWidgets()
            if isinstance(widget, QFileDialog) and widget.isVisible()
        ]
        picker.setDirectory(str(music))
        stop = window.findChild(QObject, "emergencyStopButton")
        assert QMetaObject.invokeMethod(stop, "clicked")
        assert safety.snapshot.emergency_stop
        assert picker.isVisible()
        picker.accept()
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


@pytest.mark.parametrize("system_dark", [False, True])
def test_library_and_level_fields_follow_application_theme(qapp, qtbot, tmp_path, system_dark):
    original_palette = qapp.palette()
    system_palette = QPalette(original_palette)
    colors = ("#222222", "#FFFFFF") if system_dark else ("#F2F2F2", "#171717")
    for role in (QPalette.ColorRole.Button, QPalette.ColorRole.Base, QPalette.ColorRole.Window):
        system_palette.setColor(role, QColor(colors[0]))
    for role in (QPalette.ColorRole.ButtonText, QPalette.ColorRole.Text):
        system_palette.setColor(role, QColor(colors[1]))
    library, controller, safety = library_shell(tmp_path)
    qapp.setPalette(system_palette)
    try:
        engine = load_shell(controller)
        (window,) = engine.rootObjects()
        try:
            assert window.color() == QColor("#0C121C")
            switch = window.findChild(QQuickItem, "themeSwitch")
            assert switch.property("checked")
            for dark, surface, ink in (
                (True, "#151F2D", "#EAF0F7"),
                (False, "#FFFFFF", "#152B43"),
            ):
                assert switch.setProperty("checked", dark)
                qtbot.waitUntil(
                    lambda expected=surface: window.findChild(
                        QQuickItem,
                        "librarySearch",
                    )
                    .property("background")
                    .property("color")
                    == QColor(expected)
                )
                for name in ("newPlaylistName", "librarySearch"):
                    field = window.findChild(QQuickItem, name)
                    assert field.property("color") == QColor(ink)
                    assert field.property("background").property("color") == QColor(surface)
                for name in (
                    "libraryPlaylistPicker",
                    "librarySortPicker",
                    "loudnessTarget",
                    "truePeakLimit",
                ):
                    field = window.findChild(QQuickItem, name)
                    assert field.property("contentItem").property("color") == QColor(ink)
                    assert field.property("background").property("color") == QColor(surface)
                picker = window.findChild(QQuickItem, "libraryPlaylistPicker")
                popup_color = QQmlExpression(qmlContext(picker), picker, "popup.background.color")
                assert popup_color.evaluate()[0] == QColor(surface)
        finally:
            window.close()
    finally:
        qapp.setPalette(original_palette)
        safety.finish()


def library_shell(tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    safety = SafetyService(database)
    library = LibraryService(database, tmp_path / "tools")
    playback = PlaylistPlayback(library, Mock(), lambda: False)
    controls = LibraryControls(library, playback)
    return library, ShellController(safety, library=controls), safety


def visual_item(parent, name):
    return next(visual_items(parent, name), None)


def visual_items(parent, name):
    for child in parent.childItems():
        if child.objectName() == name:
            yield child
        yield from visual_items(child, name)


def test_library_shows_artists_and_memberships_and_saves_dragged_order(qapp, qtbot, tmp_path):
    library, controller, safety = library_shell(tmp_path)
    controls = controller.library
    for title, artist, duration in (
        ("Zebra", "Bartosz", 75000),
        ("Jabłko", "Celina", 240000),
        ("Album", "Alicja", 190000),
    ):
        path = tmp_path / f"{title}.wav"
        path.write_bytes(b"fixture")
        library.tracks.register(
            path,
            Source(
                path,
                FileStamp.read(path),
                fingerprint(path),
                title,
                artist,
                duration,
            ),
            "verified",
        )
    first = library.playlists.create("Długa przerwa")
    second = library.playlists.create("Rano")
    for track_id in (1, 2, 3):
        library.playlists.add(first, track_id)
    library.playlists.add(second, 1)
    library._publish()
    controls.refresh()
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    window.resize(1366, 960)
    started = False
    try:
        window.setProperty("currentPage", 2)
        tracks = window.findChild(QQuickItem, "libraryTracks")
        picker = window.findChild(QQuickItem, "libraryPlaylistPicker")
        sort = window.findChild(QQuickItem, "librarySortPicker")
        arrow = window.findChild(QQuickItem, "librarySortDirection")
        assert [row["title"] for row in controls.tracks] == ["Album", "Jabłko", "Zebra"]
        assert QMetaObject.invokeMethod(sort, "activated", Q_ARG(int, 1))
        assert [row["duration"] for row in controls.tracks] == ["1:15", "3:10", "4:00"]
        assert QMetaObject.invokeMethod(sort, "activated", Q_ARG(int, 2))
        assert [row["artist"] for row in controls.tracks] == ["Alicja", "Bartosz", "Celina"]
        assert sort.setProperty("currentIndex", 2)
        assert QMetaObject.invokeMethod(arrow, "clicked")
        assert [row["artist"] for row in controls.tracks] == ["Celina", "Bartosz", "Alicja"]
        assert QMetaObject.invokeMethod(tracks, "forceLayout")
        qtbot.waitUntil(lambda: visual_item(tracks, "libraryTrackRow1") is not None)
        row = visual_item(tracks, "libraryTrackRow1")
        assert visual_item(row, "libraryTrackArtist").property("text") == "Bartosz"
        assert [tag.property("text") for tag in visual_items(row, "libraryPlaylistTag")] == [
            "Długa przerwa",
            "Rano",
        ]

        assert QMetaObject.invokeMethod(picker, "activated", Q_ARG(int, 0))
        order_button = window.findChild(QQuickItem, "playlistOrderButton")
        assert QMetaObject.invokeMethod(order_button, "clicked")
        assert [row["trackId"] for row in controls.playlistTracks] == [1, 2, 3]
        grips = window.findChild(QQuickItem, "playlistDragArea")
        qtbot.waitUntil(lambda: grips.isEnabled() and grips.height() >= 230)
        qtbot.wait(80)
        library.start()
        started = True
        start = grips.mapToScene(QPointF(22, 38)).toPoint()
        destination = grips.mapToScene(QPointF(22, 210)).toPoint()
        QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        assert tracks.property("draggedId") == 1
        QTest.mouseMove(window, destination, 30)
        assert tracks.property("dropIndex") == 2
        QTest.mouseRelease(
            window,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            destination,
        )

        def reordered():
            controls.refresh()
            assert [row["trackId"] for row in controls.playlistTracks] == [2, 3, 1], (
                library.playlists.playlists(),
                controls.status,
            )

        qtbot.waitUntil(reordered, timeout=5000)
        persisted = {playlist.id: playlist.track_ids for playlist in library.playlists.playlists()}
        assert persisted == {first: (2, 3, 1), second: (1,)}
    finally:
        window.close()
        if started:
            library.close()
        safety.finish()


def test_normalization_progress_locks_playlist_edits_without_resetting_tracks(
    qapp, qtbot, tmp_path, monkeypatch
):
    library, controller, safety = library_shell(tmp_path)
    controls = controller.library
    playlist_id = library.playlists.create("Przerwy")
    library.playlists.configure(playlist_id, shuffle=False, resume=False)
    for number, content in enumerate((b"track 1", b"track 2", b"track 2"), start=1):
        source = tmp_path / f"Utwór {number}.wav"
        source.write_bytes(content)
        library.tracks.register(
            source,
            Source(
                source,
                FileStamp.read(source),
                fingerprint(source),
                source.stem,
                "",
                1000,
            ),
            "verified",
        )
        if number <= 2:
            library.playlists.add(playlist_id, number)
    library._publish()
    controls.refresh()
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    window.resize(1366, 960)
    window.setProperty("currentPage", 2)
    library._tools.directory.mkdir()
    for tool in ("ffmpeg", "ffprobe"):
        library._tools.executable(tool).touch()
    begun = [Event(), Event()]
    finish = [Event(), Event()]

    def build(track, settings):
        index = track.id - 1
        key = settings.key(track.digest)
        assert library.normalization.claim(key, library.cache.now())
        begun[index].set()
        assert finish[index].wait(15)
        library.normalization.failure(key, "invalid_loudness", False, 0)
        return True

    monkeypatch.setattr(library.cache, "build", build)
    resets = QSignalSpy(controls.trackModel.modelReset)
    changed = QSignalSpy(controls.trackModel.dataChanged)
    picker = window.findChild(QQuickItem, "libraryPlaylistPicker")
    assert QMetaObject.invokeMethod(picker, "activated", Q_ARG(int, 0))
    name = window.findChild(QQuickItem, "newPlaylistName")
    create = window.findChild(QQuickItem, "createPlaylistButton")
    order = window.findChild(QQuickItem, "playlistOrderButton")
    progress = window.findChild(QQuickItem, "normalizationProgress")
    tracks = window.findChild(QQuickItem, "libraryTracks")
    name.setProperty("text", "Nowa playlista")
    assert create.isEnabled()
    library.start()

    def refresh_until(condition):
        def verify():
            controls.refresh()
            return condition()

        qtbot.waitUntil(verify, timeout=6000)

    try:
        refresh_until(lambda: begun[0].is_set() and controls.normalizationActive)
        assert progress.isVisible()
        assert (progress.property("value"), progress.property("to")) == (0, 2)
        assert controls.normalizationTitle == "Utwór 1"
        assert not name.isEnabled() and not create.isEnabled()
        assert not window.findChild(QQuickItem, "playlistShuffleOption").isEnabled()
        assert not window.findChild(QQuickItem, "playlistResumeOption").isEnabled()
        assert not window.findChild(QQuickItem, "renamePlaylistButton").isEnabled()
        assert not window.findChild(QQuickItem, "deletePlaylistButton").isEnabled()
        row = visual_item(tracks, "libraryTrackRow1")
        assert not visual_item(row, "playlistMemberButton").isEnabled()
        assert not visual_item(row, "removeLibraryTrackButton").isEnabled()
        assert QMetaObject.invokeMethod(order, "clicked")
        grips = window.findChild(QQuickItem, "playlistDragArea")
        assert not grips.property("enabled")
        stop = window.findChild(QQuickItem, "emergencyStopButton")
        assert stop.isEnabled() and QMetaObject.invokeMethod(stop, "clicked")
        assert safety.snapshot.emergency_stop
        controls.createPlaylist("Odrzucona")
        controls.setPlaylistMember(playlist_id, 3, True)
        controls.setPlaylistMember(playlist_id, 1, False)
        controls.movePlaylistTrack(playlist_id, 2, 1)
        controls.configurePlaylist(playlist_id, True, True)
        assert not controls.renamePlaylist(playlist_id, "Zablokowana zmiana")
        assert not controls.deletePlaylist(playlist_id)
        controls.removeTrack(3)

        finish[0].set()
        refresh_until(lambda: begun[1].is_set() and controls.normalizationCompleted == 1)
        assert progress.property("value") == 1 and not create.isEnabled()
        assert changed.count() > 0
        assert resets.count() == 0

        finish[1].set()
        refresh_until(
            lambda: controls.normalizationCompleted == 2 and not controls.normalizationActive
        )
        assert progress.property("value") == 2
        assert name.isEnabled() and create.isEnabled() and grips.property("enabled")
        (playlist,) = library.playlists.playlists()
        assert playlist.track_ids == (1, 2) and not playlist.shuffle and not playlist.resume
        assert playlist.name == "Przerwy"
        assert len(library.tracks.tracks()) == 3
        assert QMetaObject.invokeMethod(create, "clicked")
        refresh_until(lambda: len(controls.playlists) == 2)
    finally:
        for event in finish:
            event.set()
        window.close()
        library.close()
        safety.finish()


def test_playlist_management_shows_current_name_and_updates_membership_tags(qapp, qtbot, tmp_path):
    library, controller, safety = library_shell(tmp_path)
    controls = controller.library
    playlist_id = library.playlists.create("Przerwa")
    other_id = library.playlists.create("Rano")
    for number in (1, 2):
        source = tmp_path / f"Utwór {number}.wav"
        source.write_bytes(b"fixture")
        library.tracks.register(
            source,
            Source(
                source,
                FileStamp.read(source),
                fingerprint(source),
                source.stem,
                "",
                1000,
            ),
            "verified",
        )
    library.playlists.add(playlist_id, 1)
    library.playlists.add(other_id, 1)
    controls.refresh()
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    window.resize(1366, 960)
    window.setProperty("currentPage", 2)
    library.start()

    def named(name):
        return window.findChild(QQuickItem, name)

    def click(name):
        item = named(name)
        assert item.isVisible() and item.isEnabled()
        assert QMetaObject.invokeMethod(item, "clicked")

    def tags_for_first_track():
        row = visual_item(named("libraryTracks"), "libraryTrackRow1")
        return (
            [tag.property("text") for tag in visual_items(row, "libraryPlaylistTag")] if row else []
        )

    def wait_for(check):
        def verify():
            controls.refresh()
            return check()

        qtbot.waitUntil(verify, timeout=6000)

    try:
        wait_for(lambda: named("libraryPlaylistPicker").property("count") == 2)
        assert QMetaObject.invokeMethod(named("libraryPlaylistPicker"), "activated", Q_ARG(int, 0))
        assert named("selectedPlaylistLabel").property("text") == "Przerwa"
        wait_for(lambda: tags_for_first_track() == ["Przerwa", "Rano"])
        tracks = named("libraryTracks")
        wait_for(lambda: visual_item(tracks, "libraryTrackRow2") is not None)
        first = visual_item(tracks, "libraryTrackRow1")
        second = visual_item(tracks, "libraryTrackRow2")
        assert visual_item(first, "playlistMemberButton").property("text") == "Usuń z playlisty"
        assert visual_item(second, "playlistMemberButton").property("text") == "Dodaj do playlisty"

        click("renamePlaylistButton")
        assert named("playlistRenameField").property("text") == "Przerwa"
        named("playlistRenameField").setProperty("text", " rano ")
        click("confirmPlaylistAction")
        assert named("playlistNameError").isVisible()
        assert "już istnieje" in named("playlistNameError").property("text")
        assert named("playlistRenameField").isVisible()
        assert named("selectedPlaylistLabel").property("text") == "Przerwa"

        named("playlistRenameField").setProperty("text", "Wieczór")
        click("confirmPlaylistAction")
        wait_for(lambda: named("selectedPlaylistLabel").property("text") == "Wieczór")
        assert named("libraryPlaylistPicker").property("currentIndex") == 1
        wait_for(lambda: tags_for_first_track() == ["Rano", "Wieczór"])
        tag = visual_item(visual_item(tracks, "libraryTrackRow1"), "libraryPlaylistTag")
        assert tag.property("background").property("radius") > 0
        assert tag.property("background").property("color") == QColor("#294963")
        named("themeSwitch").setProperty("checked", False)
        assert tag.property("background").property("color") == QColor("#E4EFFA")

        click("deletePlaylistButton")
        click("cancelPlaylistAction")
        assert named("selectedPlaylistLabel").property("text") == "Wieczór"
        click("deletePlaylistButton")
        assert named("emergencyStopButton").isEnabled()
        click("confirmPlaylistAction")
        wait_for(lambda: not named("selectedPlaylistLabel").isVisible())
        wait_for(lambda: tags_for_first_track() == ["Rano"])
        assert named("libraryPlaylistPicker").property("currentIndex") == -1
        assert library.playlists.playlists()[0].id == other_id
        assert len(library.tracks.tracks()) == 2
    finally:
        window.close()
        library.close()
        safety.finish()


def test_disable_normalization_from_settings_cancels_the_active_render(
    qapp, qtbot, tmp_path, monkeypatch
):
    library, controller, safety = library_shell(tmp_path)
    source = tmp_path / "track.wav"
    source.write_bytes(b"synthetic source")
    digest = fingerprint(source)
    library.tracks.register(
        source, Source(source, FileStamp.read(source), digest, "Track", "", 1000), "verified"
    )
    library._tools.directory.mkdir()
    for tool in ("ffmpeg", "ffprobe"):
        library._tools.executable(tool).touch()
    started = Event()
    normal = library.normalization.settings()

    def render(_source, destination, settings):
        destination.write_bytes(b"prepared fixture")
        if settings.enabled:
            started.set()
            assert library._render_cancelled.wait(5)
            raise MediaToolError("cancelled", retryable=True)
        return Loudness(-24, -6, 1, -28, 0)

    monkeypatch.setattr(library.cache.normalizer, "render", render)
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    window.setProperty("currentPage", 5)
    button = window.findChild(QQuickItem, "toggleNormalizationButton")
    library.start()
    try:
        qtbot.waitUntil(started.is_set, timeout=5000)
        controller.library.refresh()
        assert button.isEnabled() and button.property("text") == "Wyłącz normalizację"
        assert QMetaObject.invokeMethod(button, "clicked")

        def bypass_ready():
            controller.library.refresh()
            return (
                not controller.library.normalizationEnabled and controller.library.readyCount == 1
            )

        qtbot.waitUntil(bypass_ready, timeout=5000)
        assert button.property("text") == "Włącz normalizację"
        records = library.normalization.records()
        assert records[normal.key(digest)].attempts == 0
        assert records[normal.key(digest)].status == "pending"
        assert records[library.snapshot.settings.key(digest)].status == "ready"
        assert not list(library.cache.directory.glob("*.part.wav"))
    finally:
        window.close()
        library.close()
        safety.finish()

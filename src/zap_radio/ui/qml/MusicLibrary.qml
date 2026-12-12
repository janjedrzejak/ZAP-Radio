pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var library
    required property Theme theme
    property string selectedId: ""
    property string playlistAction: ""
    property bool renameRejected: false
    property bool orderMode: false
    property bool descending: false
    readonly property bool editsLocked: library?.normalizationActive ?? false
    onEditsLockedChanged: if (editsLocked) tracks.cancelMove()
    readonly property var selected: (library?.playlists ?? []).find(row => row.playlistId === selectedId)
    onSelectedChanged: if (!selected && selectedId) selectedId = ""
    onSelectedIdChanged: {
        tracks.cancelMove()
        playlistAction = ""
        library?.showPlaylist(selectedId)
        if (!selectedId)
            orderMode = false
    }
    readonly property var statuses: ({
        "ready": qsTr("Gotowy"), "pending": qsTr("Oczekuje"), "working": qsTr("Przetwarzanie"),
        "missing": qsTr("Brak pliku"), "invalid": qsTr("Nieprawidłowy plik"),
        "unavailable": qsTr("Niedostępny"), "failed": qsTr("Odrzucony")
    })
    readonly property var problems: ({
        "cache_evicted": qsTr("Zwolniono miejsce w pamięci podręcznej"),
        "cache_capacity": qsTr("Brak miejsca w pamięci podręcznej"),
        "outside_tolerance": qsTr("Poziom poza dopuszczalnym zakresem"),
        "invalid_loudness": qsTr("Brak wiarygodnego pomiaru głośności"),
        "timeout": qsTr("Przekroczono czas przetwarzania"),
        "write_failed": qsTr("Błąd zapisu"),
        "decode_failed": qsTr("Błąd odczytu dźwięku")
    })
    readonly property var messages: ({
        "queue_full": qsTr("Kolejka jest pełna. Spróbuj ponownie za chwilę."),
        "importing": qsTr("Importowanie plików…"),
        "invalid_edit": qsTr("Nie można zapisać zmiany. Sprawdź nazwę playlisty."),
        "playlist_name_in_use": qsTr("Playlista o tej nazwie już istnieje."),
        "storage_error": qsTr("Błąd zapisu lub odczytu biblioteki."),
        "tools_unavailable": qsTr("Narzędzia do przetwarzania dźwięku są niedostępne."),
        "import_complete": qsTr("Import zakończony. Sprawdź stan utworów na liście."),
        "no_importable_files": qsTr("Nie znaleziono plików MP3 ani WAV do zaimportowania."),
        "operation_complete": qsTr("Operacja zakończona.")
    })
    spacing: 12

    component LibraryButton: Button {
        id: action
        property bool selected: false
        padding: 10
        contentItem: Label {
            text: action.text
            font: action.font
            color: !action.enabled ? view.theme.secondaryInk
                 : action.selected ? "white" : view.theme.ink
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignHCenter
        }
        background: Rectangle {
            radius: 5
            color: action.selected ? view.theme.primary
                 : action.hovered ? view.theme.background : view.theme.surface
            border.color: action.visualFocus ? view.theme.ink : view.theme.border
            border.width: action.visualFocus ? 2 : 1
        }
    }

    component PlaylistTag: Label {
        id: tag
        leftPadding: 8
        rightPadding: 8
        topPadding: 3
        bottomPadding: 3
        color: view.theme.tagInk
        font.bold: true
        font.pixelSize: 12
        textFormat: Text.PlainText
        elide: Text.ElideRight
        background: Rectangle {
            radius: height / 2
            color: view.theme.tagFill
        }
    }

    FileDialog {
        id: files
        modality: Qt.NonModal
        title: qsTr("Wybierz pliki muzyczne")
        nameFilters: [qsTr("Muzyka (*.mp3 *.wav)")]
        fileMode: FileDialog.OpenFiles
        onAccepted: view.library.importFiles(selectedFiles)
    }
    FolderDialog {
        id: folder
        modality: Qt.NonModal
        title: qsTr("Wybierz folder muzyczny")
        onAccepted: view.library.importFolder(selectedFolder)
    }

    Flow {
        Layout.fillWidth: true
        spacing: 8
        LibraryButton { text: qsTr("Importuj pliki"); onClicked: files.open() }
        LibraryButton { text: qsTr("Importuj folder"); onClicked: folder.open() }
        LibraryButton { text: qsTr("Sprawdź ponownie"); onClicked: view.library.retry() }
    }
    Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: view.theme.secondaryInk
        text: qsTr("Gotowe utwory: %1 z %2").arg(view.library?.readyCount ?? 0)
                  .arg(view.library?.trackCount ?? 0)
    }
    Label {
        objectName: "libraryStatus"
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        visible: text.length > 0 && view.library?.status !== "playlist_name_in_use"
        color: view.theme.ink
        text: view.messages[view.library?.status] || ""
    }
    Label {
        Layout.fillWidth: true
        visible: view.editsLocked
        wrapMode: Text.Wrap
        color: view.theme.secondaryInk
        text: qsTr("Edycja playlist będzie dostępna po zakończeniu normalizacji.")
    }

    GroupBox {
        Layout.fillWidth: true
        title: qsTr("Playlisty")
        padding: 12
        background: Rectangle { radius: 6; color: view.theme.surface; border.color: view.theme.border }
        ColumnLayout {
            width: parent.width
            spacing: 8
            GridLayout {
                Layout.fillWidth: true
                columns: view.width >= 850 ? 2 : 1
                columnSpacing: 14
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.alignment: Qt.AlignTop
                    RowLayout {
                        Layout.fillWidth: true
                        TextField {
                            id: playlistName
                            objectName: "newPlaylistName"
                            enabled: !view.editsLocked
                            Layout.fillWidth: true
                            placeholderText: qsTr("Nazwa nowej playlisty")
                            maximumLength: 100
                            Accessible.name: placeholderText
                        }
                        LibraryButton {
                            objectName: "createPlaylistButton"
                            text: qsTr("Utwórz")
                            enabled: !view.editsLocked && playlistName.text.trim().length > 0
                            onClicked: {
                                if (view.library.createPlaylist(playlistName.text))
                                    playlistName.clear()
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        ComboBox {
                            id: picker
                            objectName: "libraryPlaylistPicker"
                            Layout.fillWidth: true
                            Layout.minimumWidth: 150
                            Accessible.name: qsTr("Wybierz playlistę")
                            model: view.library?.playlists ?? []
                            textRole: "name"
                            valueRole: "playlistId"
                            currentIndex: model.findIndex(row => row.playlistId === view.selectedId)
                            displayText: currentIndex < 0 ? qsTr("Wybierz playlistę") : currentText
                            onActivated: function(index) { view.selectedId = picker.valueAt(index) }
                        }
                        LibraryButton {
                            objectName: "renamePlaylistButton"
                            text: qsTr("Zmień nazwę")
                            enabled: !view.editsLocked && !!view.selected
                            onClicked: {
                                view.playlistAction = "rename"
                                view.renameRejected = false
                                renameField.text = view.selected.name
                                renameField.forceActiveFocus()
                                renameField.selectAll()
                            }
                        }
                        LibraryButton {
                            objectName: "deletePlaylistButton"
                            text: qsTr("Usuń playlistę")
                            enabled: !view.editsLocked && !!view.selected
                            onClicked: {
                                view.playlistAction = "delete"
                                cancelEdit.forceActiveFocus()
                            }
                        }
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.alignment: Qt.AlignTop
                    Label {
                        text: qsTr("Ustawienia odtwarzania playlisty")
                        color: view.theme.ink
                        font.bold: true
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 8
                        CheckBox {
                            objectName: "playlistShuffleOption"
                            text: qsTr("Kolejność losowa")
                            checked: view.selected?.shuffle ?? false
                            enabled: !view.editsLocked && !!view.selected
                            onToggled: view.library.configurePlaylist(view.selectedId, checked,
                                                                       view.selected?.resume ?? false)
                        }
                        CheckBox {
                            objectName: "playlistResumeOption"
                            text: qsTr("Kontynuuj kolejkę przy następnej przerwie")
                            checked: view.selected?.resume ?? false
                            enabled: !view.editsLocked && !!view.selected
                            onToggled: view.library.configurePlaylist(view.selectedId,
                                                                       view.selected?.shuffle ?? false, checked)
                        }
                    }
                }
            }
            Frame {
                visible: !!view.selected && view.playlistAction !== ""
                Layout.fillWidth: true
                padding: 10
                background: Rectangle {
                    color: view.theme.background
                    border.color: view.theme.border
                    radius: 5
                }
                contentItem: ColumnLayout {
                    Label {
                        visible: view.playlistAction === "delete"
                        Layout.fillWidth: true
                        color: view.theme.ink
                        font.bold: true
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        text: qsTr("Usunąć playlistę „%1”?").arg(view.selected?.name ?? "")
                    }
                    Label {
                        visible: view.playlistAction === "delete"
                        Layout.fillWidth: true
                        color: view.theme.secondaryInk
                        wrapMode: Text.Wrap
                        text: qsTr("Utwory pozostaną w bibliotece. Przerwy używające tej playlisty będą wyciszone.")
                    }
                    TextField {
                        id: renameField
                        objectName: "playlistRenameField"
                        visible: view.playlistAction === "rename"
                        enabled: !view.editsLocked
                        Layout.fillWidth: true
                        placeholderText: qsTr("Nowa nazwa playlisty")
                        Accessible.name: placeholderText
                        maximumLength: 100
                        onTextEdited: view.renameRejected = false
                        onAccepted: if (confirmEdit.enabled) confirmEdit.applyChange()
                    }
                    Label {
                        objectName: "playlistNameError"
                        visible: view.playlistAction === "rename" && view.renameRejected
                                 && view.library?.status === "playlist_name_in_use"
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        color: view.theme.danger
                        text: view.messages["playlist_name_in_use"]
                    }
                    RowLayout {
                        Layout.alignment: Qt.AlignRight
                        LibraryButton {
                            id: cancelEdit
                            objectName: "cancelPlaylistAction"
                            text: qsTr("Anuluj")
                            onClicked: view.playlistAction = ""
                        }
                        LibraryButton {
                            id: confirmEdit
                            objectName: "confirmPlaylistAction"
                            enabled: !view.editsLocked && !!view.selected
                                     && (view.playlistAction === "delete"
                                         || renameField.text.trim().length > 0)
                            text: view.playlistAction === "delete" ? qsTr("Potwierdź usunięcie")
                                                                 : qsTr("Zapisz nazwę")
                            selected: true
                            onClicked: applyChange()
                            function applyChange() {
                                const queued = view.playlistAction === "delete"
                                    ? view.library.deletePlaylist(view.selectedId)
                                    : view.library.renamePlaylist(view.selectedId, renameField.text)
                                if (queued)
                                    view.playlistAction = ""
                                else if (view.playlistAction === "rename")
                                    view.renameRejected = true
                            }
                        }
                    }
                }
            }
        }
    }
    RowLayout {
        visible: !!view.selected
        Layout.fillWidth: true
        Label {
            text: qsTr("Wybrana playlista")
            color: view.theme.ink
            font.bold: true
        }
        PlaylistTag {
            id: selectedTag
            objectName: "selectedPlaylistLabel"
            Layout.maximumWidth: Math.max(100, view.width - 165)
            text: view.selected?.name ?? ""
            Accessible.name: qsTr("Wybrana playlista %1").arg(text)
            HoverHandler { id: selectedHover }
            ToolTip.visible: selectedHover.hovered && selectedTag.truncated
            ToolTip.text: selectedTag.text
        }
    }
    RowLayout {
        Layout.fillWidth: true
        LibraryButton {
            text: qsTr("Wszystkie utwory")
            selected: !view.orderMode
            onClicked: view.orderMode = false
        }
        LibraryButton {
            objectName: "playlistOrderButton"
            text: qsTr("Kolejność playlisty")
            enabled: !!view.selected
            selected: view.orderMode
            onClicked: view.orderMode = true
        }
    }
    RowLayout {
        visible: !view.orderMode
        Layout.fillWidth: true
        TextField {
            objectName: "librarySearch"
            Layout.fillWidth: true
            placeholderText: qsTr("Szukaj utworu lub wykonawcy")
            Accessible.name: placeholderText
            onTextChanged: view.library?.search(text)
        }
        Label {
            text: qsTr("Sortuj")
            color: view.theme.secondaryInk
        }
        ComboBox {
            id: sortPicker
            objectName: "librarySortPicker"
            Accessible.name: qsTr("Sortuj utwory według")
            model: [
                { label: qsTr("Tytuł"), key: "title" },
                { label: qsTr("Długość"), key: "duration" },
                { label: qsTr("Wykonawca"), key: "artist" }
            ]
            textRole: "label"
            valueRole: "key"
            onActivated: function(index) { view.library.sortTracks(valueAt(index), view.descending) }
        }
        LibraryButton {
            objectName: "librarySortDirection"
            text: view.descending ? qsTr("Malejąco") : qsTr("Rosnąco")
            Accessible.description: qsTr("Zmień kierunek sortowania")
            onClicked: {
                view.descending = !view.descending
                view.library.sortTracks(sortPicker.currentValue, view.descending)
            }
        }
    }
    Label {
        visible: view.orderMode && !view.editsLocked
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: view.theme.secondaryInk
        text: view.selected?.shuffle
              ? qsTr("Przeciągnij uchwyt, aby zmienić zapisaną kolejność. Ta playlista gra losowo.")
              : qsTr("Przeciągnij uchwyt lub użyj na nim strzałek w górę i w dół.")
    }
    Label {
        visible: view.orderMode && tracks.count === 0
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: view.theme.ink
        text: qsTr("Playlista jest pusta. Dodaj do niej utwory z biblioteki.")
    }
    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 34
        color: view.theme.rail
        border.color: view.theme.border
        radius: 5
        Label {
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left
            anchors.leftMargin: 10
            text: view.orderMode ? qsTr("Utwory w kolejności playlisty") : qsTr("Katalog utworów")
            font.bold: true
            color: view.theme.ink
            Accessible.role: Accessible.Heading
        }
    }

    ListView {
        id: tracks
        objectName: "libraryTracks"
        readonly property int rowHeight: 74
        property int draggedId: 0
        property int dropIndex: -1
        property real pointerY: 0
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(count * (rowHeight + spacing), 380)
        clip: true
        spacing: 4
        model: view.orderMode ? view.library?.playlistTracks ?? [] : view.library?.trackModel ?? null
        ScrollBar.vertical: ScrollBar {}

        function rowAt(y: real): int {
            const position = contentY + Math.max(0, Math.min(height - 1, y))
            return Math.max(0, Math.min(count - 1,
                      Math.floor((position - originY) / (rowHeight + spacing))))
        }
        function moveTo(trackId: int, index: int) {
            if (view.orderMode && !view.editsLocked && index >= 0 && index < count)
                view.library.movePlaylistTrack(view.selectedId, trackId, model[index].trackId)
        }
        function cancelMove() {
            draggedId = 0
            dropIndex = -1
        }
        onModelChanged: cancelMove()

        MouseArea {
            id: grips
            objectName: "playlistDragArea"
            parent: tracks
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            width: 52
            z: 2
            enabled: view.orderMode && !view.editsLocked && tracks.count > 1
            preventStealing: true
            hoverEnabled: true
            cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
            onPressed: function(mouse) {
                tracks.pointerY = mouse.y
                tracks.dropIndex = tracks.rowAt(mouse.y)
                tracks.draggedId = tracks.model[tracks.dropIndex].trackId
            }
            onPositionChanged: function(mouse) {
                if (!pressed || !tracks.draggedId)
                    return
                tracks.pointerY = mouse.y
                tracks.dropIndex = tracks.rowAt(mouse.y)
            }
            onReleased: function(mouse) {
                if (tracks.draggedId && mouse.y >= -24 && mouse.y <= height + 24
                    && mouse.x >= -24 && mouse.x <= tracks.width)
                    tracks.moveTo(tracks.draggedId, tracks.rowAt(mouse.y))
                tracks.cancelMove()
            }
            onCanceled: tracks.cancelMove()
        }
        Timer {
            interval: 35
            repeat: true
            running: tracks.draggedId !== 0 &&
                     (tracks.pointerY < 24 || tracks.pointerY > tracks.height - 24)
            onTriggered: {
                const direction = tracks.pointerY < 24 ? -1 : 1
                tracks.contentY = Math.max(tracks.originY, Math.min(
                    tracks.originY + Math.max(0, tracks.contentHeight - tracks.height),
                    tracks.contentY + direction * 13))
                tracks.dropIndex = tracks.rowAt(tracks.pointerY)
            }
        }

        delegate: Frame {
            id: row
            required property var modelData
            required property int index
            objectName: "libraryTrackRow" + modelData.trackId
            readonly property bool inPlaylist: view.selected?.tracks?.includes(modelData.trackId) ?? false
            readonly property bool dropTarget: tracks.draggedId !== 0 && tracks.dropIndex === index
            width: tracks.width - 14
            height: tracks.rowHeight
            padding: 8
            background: Rectangle {
                radius: 5
                color: row.dropTarget ? view.theme.background : view.theme.surface
                border.color: row.dropTarget ? view.theme.primary : view.theme.border
                border.width: row.dropTarget ? 2 : 1
            }
            contentItem: RowLayout {
                LibraryButton {
                    visible: view.orderMode
                    objectName: "playlistTrackGrip"
                    enabled: !view.editsLocked && tracks.count > 1
                    text: "↕"
                    opacity: tracks.draggedId === row.modelData.trackId ? 0.5 : 1
                    Accessible.name: qsTr("Przenieś utwór %1").arg(row.modelData.title)
                    Accessible.description: qsTr("Użyj strzałek w górę lub w dół")
                    Keys.onUpPressed: tracks.moveTo(row.modelData.trackId, row.index - 1)
                    Keys.onDownPressed: tracks.moveTo(row.modelData.trackId, row.index + 1)
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 1
                    RowLayout {
                        Layout.fillWidth: true
                        Label {
                            Layout.fillWidth: true
                            color: view.theme.ink
                            font.bold: true
                            elide: Text.ElideRight
                            text: row.modelData.title
                        }
                        Label {
                            objectName: "libraryTrackArtist"
                            Layout.preferredWidth: 140
                            Layout.minimumWidth: 60
                            Layout.maximumWidth: 180
                            Layout.fillWidth: true
                            color: view.theme.ink
                            elide: Text.ElideRight
                            text: row.modelData.artist || qsTr("Nieznany wykonawca")
                        }
                        Label {
                            color: view.theme.secondaryInk
                            text: row.modelData.duration || "—"
                        }
                    }
                    Flickable {
                        id: memberships
                        objectName: "libraryTrackMemberships"
                        visible: row.modelData.playlistNames.length > 0
                        Layout.fillWidth: true
                        Layout.preferredHeight: tagRow.implicitHeight
                        contentWidth: tagRow.implicitWidth
                        contentHeight: tagRow.implicitHeight
                        clip: true
                        flickableDirection: Flickable.HorizontalFlick
                        interactive: contentWidth > width
                        Row {
                            id: tagRow
                            spacing: 5
                            Repeater {
                                model: row.modelData.playlistNames
                                delegate: PlaylistTag {
                                    id: membershipTag
                                    required property string modelData
                                    objectName: "libraryPlaylistTag"
                                    text: modelData
                                    width: Math.min(implicitWidth, 190)
                                    HoverHandler { id: membershipHover }
                                    ToolTip.visible: membershipHover.hovered && (
                                        memberships.interactive || membershipTag.truncated
                                    )
                                    ToolTip.delay: 450
                                    ToolTip.text: row.modelData.playlistNames.join(", ")
                                }
                            }
                        }
                    }
                    Label {
                        visible: row.modelData.playlistNames.length === 0
                        Layout.fillWidth: true
                        color: view.theme.secondaryInk
                        text: qsTr("Brak playlist")
                    }
                    Label {
                        visible: !view.orderMode
                        Layout.fillWidth: true
                        color: row.modelData.status === "ready" ? view.theme.good : view.theme.secondaryInk
                        elide: Text.ElideRight
                        text: [view.statuses[row.modelData.status], view.problems[row.modelData.problem]]
                              .filter(Boolean).join(" · ")
                    }
                }
                LibraryButton {
                    objectName: "playlistMemberButton"
                    enabled: !view.editsLocked && !!view.selected
                    text: row.inPlaylist ? qsTr("Usuń z playlisty") : qsTr("Dodaj do playlisty")
                    Accessible.description: qsTr("%1 · %2")
                                            .arg(row.modelData.title).arg(view.selected?.name ?? "")
                    onClicked: view.library.setPlaylistMember(view.selectedId, row.modelData.trackId,
                                                              !row.inPlaylist)
                }
                LibraryButton {
                    visible: !view.orderMode
                    objectName: "removeLibraryTrackButton"
                    enabled: !view.editsLocked
                    text: qsTr("Usuń z biblioteki")
                    Accessible.description: row.modelData.title
                    onClicked: view.library.removeTrack(row.modelData.trackId)
                }
            }
        }
    }
}

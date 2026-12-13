pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var library
    required property Theme theme
    readonly property alias tutorialImportTarget: importActions
    readonly property alias tutorialPlaylistTarget: playlistName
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
    readonly property bool wideTable: width >= 980 && !orderMode
    readonly property bool compactTable: width < 790
    readonly property int artistWidth: width > 1150 ? 162 : 124
    readonly property int durationWidth: 48
    readonly property int statusWidth: compactTable ? 77 : 122
    readonly property int membershipWidth: wideTable ? 145 : 0
    readonly property int normalizationWidth: width >= 1150 ? 156 : 122
    readonly property int rowActionsWidth: compactTable ? 154 : 251
    spacing: 9

    component LibraryButton: ActionButton {
        theme: view.theme
        property bool selected: false
        primaryAction: selected
    }

    component Cell: Label {
        color: view.theme.ink
        textFormat: Text.PlainText
        elide: Text.ElideRight
        Layout.minimumWidth: 0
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
        id: importActions
        objectName: "libraryImportActions"
        Layout.fillWidth: true
        spacing: 8
        LibraryButton { shape: 4; text: qsTr("Importuj pliki"); onClicked: files.open() }
        LibraryButton { shape: 15; text: qsTr("Importuj folder"); onClicked: folder.open() }
        LibraryButton { shape: 16; text: qsTr("Sprawdź ponownie"); onClicked: view.library.retry() }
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

    Frame {
        Layout.fillWidth: true
        padding: 12
        background: StudioSurface { theme: view.theme }
        contentItem: ColumnLayout {
            spacing: 9
            GridLayout {
                Layout.fillWidth: true
                columns: view.width >= 1050 ? 3 : view.width >= 780 ? 2 : 1
                columnSpacing: 12
                rowSpacing: 9
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.preferredWidth: 500
                    Layout.alignment: Qt.AlignTop
                    StudioHeading {
                        Layout.fillWidth: true
                        theme: view.theme
                        shape: 15
                        title: qsTr("Playlisty")
                        titleSize: 16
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
                            displayText: currentIndex < 0 ? qsTr("Wybierz playlistę")
                                : qsTr("%1 · utwory: %2").arg(currentText).arg(view.selected?.tracks?.length ?? 0)
                            onActivated: function(index) { view.selectedId = picker.valueAt(index) }
                        }
                    }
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
                            shape: 25
                            enabled: !view.editsLocked && playlistName.text.trim().length > 0
                            onClicked: {
                                if (view.library.createPlaylist(playlistName.text))
                                    playlistName.clear()
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        LibraryButton {
                            objectName: "renamePlaylistButton"
                            text: qsTr("Zmień nazwę")
                            shape: 26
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
                            shape: 27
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
                    Layout.preferredWidth: 360
                    Layout.alignment: Qt.AlignTop
                    StudioHeading {
                        Layout.fillWidth: true
                        theme: view.theme
                        shape: 8
                        title: qsTr("Ustawienia odtwarzania playlisty")
                        titleSize: 16
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 6
                        LibraryButton {
                            objectName: "playlistShuffleOption"
                            text: qsTr("Kolejność losowa")
                            selected: view.selected?.shuffle ?? false
                            enabled: !view.editsLocked && !!view.selected
                            onClicked: view.library.configurePlaylist(view.selectedId, true,
                                                                       view.selected?.resume ?? false)
                        }
                        LibraryButton {
                            text: qsTr("Kolejność sekwencyjna")
                            selected: !!view.selected && !view.selected.shuffle
                            enabled: !view.editsLocked && !!view.selected
                            onClicked: view.library.configurePlaylist(view.selectedId, false,
                                                                       view.selected?.resume ?? false)
                        }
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
                Frame {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.preferredWidth: view.width >= 1050 ? 190 : 400
                    Layout.columnSpan: view.width >= 780 && view.width < 1050 ? 2 : 1
                    Layout.alignment: Qt.AlignTop
                    padding: 9
                    background: StudioSurface { theme: view.theme; inset: true }
                    contentItem: ColumnLayout {
                        spacing: 5
                        StudioHeading {
                            Layout.fillWidth: true
                            theme: view.theme
                            shape: 2
                            title: qsTr("Wybrana playlista")
                            titleSize: 14
                        }
                        PlaylistTag {
                            id: selectedTag
                            objectName: "selectedPlaylistLabel"
                            visible: !!view.selected
                            Layout.fillWidth: true
                            Layout.maximumWidth: implicitWidth
                            text: view.selected?.name ?? ""
                            Accessible.name: qsTr("Wybrana playlista %1").arg(text)
                            HoverHandler { id: selectedHover }
                            ToolTip.visible: selectedHover.hovered && selectedTag.truncated
                            ToolTip.text: selectedTag.text
                        }
                        Cell {
                            visible: !!view.selected
                            Layout.fillWidth: true
                            text: qsTr("Utwory: %1").arg(view.selected?.tracks.length ?? 0)
                            color: view.theme.secondaryInk
                        }
                        Cell {
                            visible: !view.selected
                            Layout.fillWidth: true
                            text: qsTr("Wybierz playlistę z listy.")
                            color: view.theme.secondaryInk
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
        Layout.fillWidth: true
        LibraryButton {
            text: qsTr("Wszystkie utwory")
            selected: !view.orderMode
            onClicked: view.orderMode = false
        }
        LibraryButton {
            objectName: "playlistOrderButton"
            text: qsTr("Utwory w playliście (%1)").arg(view.selected?.tracks.length ?? 0)
            enabled: !!view.selected
            selected: view.orderMode
            onClicked: view.orderMode = true
        }
    }
    RowLayout {
        visible: !view.orderMode
        Layout.fillWidth: true
        TextField {
            id: search
            objectName: "librarySearch"
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.minimumHeight: 34
            leftPadding: 32
            placeholderText: qsTr("Szukaj utworu lub wykonawcy")
            Accessible.name: placeholderText
            onTextChanged: view.library?.search(text)
            StudioIcon {
                anchors.left: parent.left
                anchors.leftMargin: 8
                anchors.verticalCenter: parent.verticalCenter
                width: 17
                height: 17
                shape: 23
                ink: view.theme.accent
            }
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
    Frame {
        Layout.fillWidth: true
        padding: 8
        rightPadding: 14
        background: StudioSurface { theme: view.theme }
        contentItem: RowLayout {
            spacing: 7
            Cell {
                Layout.fillWidth: true
                text: view.orderMode ? qsTr("Utwory w kolejności playlisty") : qsTr("Tytuł")
                font.bold: true
                Accessible.role: Accessible.Heading
            }
            Cell { visible: !view.orderMode; Layout.preferredWidth: view.artistWidth; text: qsTr("Wykonawca"); font.bold: true }
            Cell { visible: !view.orderMode; Layout.preferredWidth: view.durationWidth; text: qsTr("Czas"); font.bold: true }
            Cell { visible: !view.orderMode; Layout.preferredWidth: view.statusWidth; text: qsTr("Gotowość"); font.bold: true }
            Cell { visible: view.wideTable; Layout.preferredWidth: view.normalizationWidth; text: qsTr("Normalizacja"); font.bold: true }
            Cell { visible: view.wideTable; Layout.preferredWidth: view.membershipWidth; text: qsTr("Playlisty"); font.bold: true }
            Item { visible: !view.orderMode; Layout.preferredWidth: view.rowActionsWidth }
        }
    }
    Cell {
        visible: !view.orderMode && tracks.count === 0
        Layout.fillWidth: true
        text: (view.library?.trackCount ?? 0) > 0 ? qsTr("Brak pasujących utworów.")
              : qsTr("Brak utworów. Zaimportuj pliki lub folder.")
        color: view.theme.secondaryInk
    }

    ListView {
        id: tracks
        objectName: "libraryTracks"
        readonly property int rowHeight: view.orderMode ? 74 : view.wideTable ? 46 : 65
        property int draggedId: 0
        property int dropIndex: -1
        property real pointerY: 0
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(count * (rowHeight + spacing), 380)
        clip: true
        spacing: view.orderMode ? 4 : 1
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
            width: tracks.width - 6
            height: tracks.rowHeight
            padding: 7
            background: Rectangle {
                radius: 3
                color: row.dropTarget ? view.theme.rail : row.index % 2 ? view.theme.well : view.theme.panel
                border.color: row.dropTarget ? view.theme.accent : view.theme.separator
                border.width: row.dropTarget ? 2 : 1
            }
            contentItem: RowLayout {
                spacing: 7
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
                GridLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    columns: 6
                    rowSpacing: 1
                    columnSpacing: 7
                    Cell {
                        Layout.row: 0
                        Layout.column: 0
                        Layout.fillWidth: true
                        color: view.theme.ink
                        font.bold: true
                        text: row.modelData.title
                    }
                    Cell {
                        objectName: "libraryTrackArtist"
                        Layout.row: 0
                        Layout.column: 1
                        Layout.preferredWidth: view.compactTable ? 88 : view.artistWidth
                        text: row.modelData.artist || qsTr("Nieznany wykonawca")
                    }
                    Cell {
                        Layout.row: 0
                        Layout.column: 2
                        Layout.preferredWidth: view.durationWidth
                        color: view.theme.secondaryInk
                        text: row.modelData.duration || "—"
                    }
                    Cell {
                        id: readiness
                        readonly property bool ready: row.modelData.status === "ready"
                        visible: !view.orderMode
                        Layout.row: 0
                        Layout.column: 3
                        Layout.preferredWidth: view.statusWidth
                        leftPadding: ready ? 21 : 5
                        rightPadding: 5
                        topPadding: 2
                        bottomPadding: 2
                        font.pixelSize: 12
                        font.bold: ready
                        color: ready ? view.theme.good : view.theme.secondaryInk
                        text: view.wideTable ? view.statuses[row.modelData.status] || "—"
                              : [view.statuses[row.modelData.status], view.problems[row.modelData.problem]]
                                  .filter(Boolean).join(" · ")
                        StudioIcon {
                            visible: readiness.ready
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 4
                            width: 13
                            height: 13
                            shape: 16
                            ink: view.theme.good
                        }
                        background: Rectangle {
                            radius: 10
                            color: view.theme.well
                            border.color: readiness.color
                        }
                        HoverHandler { id: statusHover }
                        ToolTip.visible: truncated && statusHover.hovered
                        ToolTip.text: text
                    }
                    Cell {
                        visible: view.wideTable
                        Layout.row: 0
                        Layout.column: 4
                        Layout.preferredWidth: view.normalizationWidth
                        text: row.modelData.status === "ready" ? qsTr("Znormalizowany")
                              : view.problems[row.modelData.problem] || "—"
                        color: row.modelData.status === "ready" ? view.theme.good : view.theme.secondaryInk
                        font.pixelSize: 12
                        HoverHandler { id: normalizationHover }
                        ToolTip.visible: truncated && normalizationHover.hovered
                        ToolTip.text: text
                    }
                    Flickable {
                        id: memberships
                        objectName: "libraryTrackMemberships"
                        Layout.row: view.wideTable ? 0 : 1
                        Layout.column: view.wideTable ? 5 : 0
                        Layout.columnSpan: view.wideTable ? 1 : 4
                        Layout.preferredWidth: view.wideTable ? view.membershipWidth : 0
                        Layout.maximumWidth: view.wideTable ? view.membershipWidth : Infinity
                        Layout.fillWidth: !view.wideTable
                        Layout.minimumWidth: 0
                        Layout.preferredHeight: tagRow.implicitHeight
                        contentWidth: tagRow.implicitWidth
                        contentHeight: tagRow.implicitHeight
                        clip: true
                        flickableDirection: Flickable.HorizontalFlick
                        interactive: contentWidth > width
                        Row {
                            id: tagRow
                            spacing: 5
                            Cell {
                                visible: row.modelData.playlistNames.length === 0
                                text: qsTr("Brak playlist")
                                color: view.theme.secondaryInk
                                font.pixelSize: 12
                            }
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
                }
                LibraryButton {
                    objectName: "playlistMemberButton"
                    enabled: !view.editsLocked && !!view.selected
                    Layout.preferredWidth: view.compactTable ? 74 : 125
                    leftPadding: 4
                    rightPadding: 4
                    text: view.compactTable ? (row.inPlaylist ? qsTr("Odłącz") : qsTr("Dodaj"))
                          : row.inPlaylist ? qsTr("Usuń z playlisty") : qsTr("Dodaj do playlisty")
                    Accessible.name: row.inPlaylist ? qsTr("Usuń z playlisty") : qsTr("Dodaj do playlisty")
                    Accessible.description: qsTr("%1 · %2")
                                            .arg(row.modelData.title).arg(view.selected?.name ?? "")
                    onClicked: view.library.setPlaylistMember(view.selectedId, row.modelData.trackId,
                                                              !row.inPlaylist)
                }
                LibraryButton {
                    visible: !view.orderMode
                    objectName: "removeLibraryTrackButton"
                    enabled: !view.editsLocked
                    Layout.preferredWidth: view.compactTable ? 74 : 119
                    leftPadding: 4
                    rightPadding: 4
                    text: view.compactTable ? qsTr("Usuń") : qsTr("Usuń z biblioteki")
                    Accessible.name: qsTr("Usuń z biblioteki")
                    Accessible.description: row.modelData.title
                    onClicked: view.library.removeTrack(row.modelData.trackId)
                }
            }
        }
    }
}

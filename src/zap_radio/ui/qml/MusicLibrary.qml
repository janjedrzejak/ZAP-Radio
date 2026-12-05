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
    readonly property var selected: (library?.playlists ?? []).find(row => row.playlistId === selectedId)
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
        "normalizing": qsTr("Normalizacja głośności w toku…"),
        "invalid_edit": qsTr("Nie można zapisać zmiany. Sprawdź nazwę playlisty."),
        "storage_error": qsTr("Błąd zapisu lub odczytu biblioteki."),
        "tools_unavailable": qsTr("Narzędzia do przetwarzania dźwięku są niedostępne.")
    })
    spacing: 12

    component LibraryButton: Button {
        id: action
        padding: 10
        contentItem: Label {
            text: action.text
            font: action.font
            color: action.enabled ? view.theme.ink : view.theme.secondaryInk
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignHCenter
        }
        background: Rectangle {
            radius: 5
            color: action.hovered ? view.theme.background : view.theme.surface
            border.color: action.visualFocus ? view.theme.ink : view.theme.border
            border.width: action.visualFocus ? 2 : 1
        }
    }

    FileDialog {
        id: files
        title: qsTr("Wybierz pliki muzyczne")
        nameFilters: [qsTr("Muzyka (*.mp3 *.wav)")]
        fileMode: FileDialog.OpenFiles
        onAccepted: view.library.importFiles(selectedFiles)
    }
    FolderDialog {
        id: folder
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
        visible: text.length > 0
        color: view.theme.ink
        text: view.messages[view.library?.status] || ""
    }

    GroupBox {
        Layout.fillWidth: true
        title: qsTr("Playlisty")
        padding: 12
        background: Rectangle { radius: 6; color: view.theme.surface; border.color: view.theme.border }
        ColumnLayout {
            width: parent.width
            spacing: 8
            RowLayout {
                Layout.fillWidth: true
                TextField {
                    id: playlistName
                    objectName: "newPlaylistName"
                    Layout.fillWidth: true
                    placeholderText: qsTr("Nazwa nowej playlisty")
                    maximumLength: 100
                    Accessible.name: placeholderText
                }
                LibraryButton {
                    objectName: "createPlaylistButton"
                    text: qsTr("Utwórz")
                    enabled: playlistName.text.trim().length > 0
                    onClicked: {
                        view.library.createPlaylist(playlistName.text)
                        playlistName.clear()
                    }
                }
            }
            ComboBox {
                id: picker
                objectName: "libraryPlaylistPicker"
                Layout.fillWidth: true
                Accessible.name: qsTr("Wybierz playlistę")
                model: view.library?.playlists ?? []
                textRole: "name"
                valueRole: "playlistId"
                currentIndex: model.findIndex(row => row.playlistId === view.selectedId)
                displayText: currentIndex < 0 ? qsTr("Wybierz playlistę") : currentText
                onActivated: function(index) { view.selectedId = picker.valueAt(index) }
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                CheckBox {
                    text: qsTr("Kolejność losowa")
                    checked: view.selected?.shuffle ?? false
                    enabled: !!view.selected
                    onToggled: view.library.configurePlaylist(view.selectedId, checked,
                                                               view.selected?.resume ?? false)
                }
                CheckBox {
                    text: qsTr("Kontynuuj kolejkę przy następnej przerwie")
                    checked: view.selected?.resume ?? false
                    enabled: !!view.selected
                    onToggled: view.library.configurePlaylist(view.selectedId,
                                                               view.selected?.shuffle ?? false, checked)
                }
            }
        }
    }
    TextField {
        Layout.fillWidth: true
        placeholderText: qsTr("Szukaj utworu lub wykonawcy")
        Accessible.name: placeholderText
        onTextChanged: view.library?.search(text)
    }
    ListView {
        id: tracks
        objectName: "libraryTracks"
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(contentHeight, 380)
        clip: true
        spacing: 4
        model: view.library?.tracks ?? []
        ScrollBar.vertical: ScrollBar {}
        delegate: Frame {
            id: row
            required property var modelData
            readonly property bool inPlaylist: view.selected?.tracks?.includes(modelData.trackId) ?? false
            width: tracks.width - 14
            background: Rectangle { radius: 5; color: view.theme.surface; border.color: view.theme.border }
            contentItem: RowLayout {
                ColumnLayout {
                    Layout.fillWidth: true
                    Label {
                        Layout.fillWidth: true
                        color: view.theme.ink
                        elide: Text.ElideRight
                        text: row.modelData.title
                    }
                    Label {
                        Layout.fillWidth: true
                        color: view.theme.secondaryInk
                        elide: Text.ElideRight
                        text: [row.modelData.artist, row.modelData.duration,
                               view.statuses[row.modelData.status], view.problems[row.modelData.problem]]
                              .filter(Boolean).join(" · ")
                    }
                }
                LibraryButton {
                    enabled: !!view.selected
                    text: row.inPlaylist ? qsTr("Z playlisty") : qsTr("Do playlisty")
                    Accessible.description: row.modelData.title
                    onClicked: view.library.setPlaylistMember(view.selectedId, row.modelData.trackId,
                                                              !row.inPlaylist)
                }
                LibraryButton {
                    text: qsTr("Usuń z biblioteki")
                    Accessible.description: row.modelData.title
                    onClicked: view.library.removeTrack(row.modelData.trackId)
                }
            }
        }
    }
}

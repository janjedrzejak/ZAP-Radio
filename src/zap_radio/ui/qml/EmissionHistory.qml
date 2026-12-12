pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var library
    required property Theme theme
    readonly property var events: ({
        "started": qsTr("Rozpoczęto"), "ended": qsTr("Zakończono"),
        "stopped": qsTr("Zatrzymano"), "failed": qsTr("Błąd odtwarzania")
    })
    readonly property var historyRows: view.library?.history ?? []
    readonly property var filtered: historyRows.filter(row => {
        const query = search.text.trim().toLocaleLowerCase()
        const match = !query || (row.title + " " + row.playlist).toLocaleLowerCase().includes(query)
        return match && (eventType.currentIndex === 0 || row.event === eventType.currentValue)
    })
    spacing: 12

    component Cell: Label {
        color: view.theme.ink
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        textFormat: Text.PlainText
        elide: Text.ElideRight
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 10
        TextField {
            id: search
            objectName: "historySearch"
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.minimumHeight: 40
            leftPadding: 36
            placeholderText: qsTr("Szukaj utworu lub playlisty")
            Accessible.name: placeholderText
            background: StudioSurface {
                theme: view.theme
                inset: true
                accented: search.activeFocus
            }
            StudioIcon {
                anchors.left: parent.left
                anchors.leftMargin: 10
                anchors.verticalCenter: parent.verticalCenter
                width: 18
                height: 18
                shape: 23
                ink: view.theme.accent
            }
        }
        ComboBox {
            id: eventType
            objectName: "historyEventFilter"
            Layout.preferredWidth: 192
            Layout.minimumHeight: 40
            Accessible.name: qsTr("Filtr rodzaju zdarzenia")
            implicitContentWidthPolicy: ComboBox.WidestText
            textRole: "label"
            valueRole: "event"
            model: [{ "label": qsTr("Wszystkie zdarzenia"), "event": "" }].concat(
                Object.keys(view.events).map(event => ({ "label": view.events[event], "event": event })))
            background: StudioSurface {
                theme: view.theme
                accented: eventType.activeFocus
            }
        }
    }

    Frame {
        Layout.fillWidth: true
        padding: 1
        background: StudioSurface { theme: view.theme; inset: true }

        contentItem: ColumnLayout {
            spacing: 0
            Frame {
                Layout.fillWidth: true
                padding: 10
                background: StudioSurface { theme: view.theme; radius: 5 }
                contentItem: RowLayout {
                    spacing: 10
                    Item { Layout.preferredWidth: 20 }
                    Cell { text: qsTr("Czas · Warszawa"); Layout.preferredWidth: 175; font.bold: true }
                    Cell { text: qsTr("Utwór"); Layout.preferredWidth: 325; font.bold: true }
                    Cell { text: qsTr("Playlista"); Layout.preferredWidth: 195; font.bold: true }
                    Cell { text: qsTr("Typ zdarzenia"); Layout.preferredWidth: 175; font.bold: true }
                }
            }

            Label {
                visible: entries.count === 0
                Layout.fillWidth: true
                padding: 12
                color: view.theme.secondaryInk
                text: view.library?.status === "storage_error" ? qsTr("Nie można odczytać historii.")
                      : view.historyRows.length ? qsTr("Brak zdarzeń pasujących do filtrów.")
                      : qsTr("Brak zapisów emisji.")
            }

            ListView {
                id: entries
                objectName: "historyEntries"
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(count * 44, 484)
                clip: true
                model: view.filtered
                activeFocusOnTab: count > 0
                Accessible.name: qsTr("Zdarzenia emisji")
                keyNavigationEnabled: true
                ScrollBar.vertical: ScrollBar {}
                delegate: Frame {
                    id: row
                    required property int index
                    required property var modelData
                    readonly property bool started: modelData.event === "started"
                    readonly property color eventInk: modelData.event === "failed" ? view.theme.danger
                        : started ? view.theme.accent : view.theme.secondaryInk
                    width: entries.width
                    height: 44
                    Accessible.name: [row.modelData.title, row.modelData.when, row.modelData.playlist,
                                      view.events[row.modelData.event]].join(" · ")
                    background: Rectangle {
                        color: row.index % 2 ? view.theme.well : view.theme.panel
                        border.color: entries.activeFocus && row.ListView.isCurrentItem
                                      ? view.theme.accent : view.theme.separator
                    }
                    padding: 10
                    contentItem: RowLayout {
                        spacing: 10
                        StudioIcon {
                            shape: row.started ? 8 : row.modelData.event === "failed" ? 14 : 24
                            ink: row.eventInk
                            Layout.preferredWidth: 20
                            Layout.preferredHeight: 18
                        }
                        Cell {
                            text: row.modelData.when
                            Layout.preferredWidth: 175
                            font.family: "Consolas"
                            color: view.theme.secondaryInk
                        }
                        Cell { text: row.modelData.title; Layout.preferredWidth: 325; font.bold: true }
                        Item {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 195
                            Layout.minimumWidth: 0
                            Layout.preferredHeight: playlistBadge.implicitHeight
                            Cell {
                                id: playlistBadge
                                anchors.verticalCenter: parent.verticalCenter
                                width: Math.min(implicitWidth, parent.width)
                                text: row.modelData.playlist || "—"
                                leftPadding: 8
                                rightPadding: 8
                                topPadding: 2
                                bottomPadding: 2
                                font.pixelSize: 12
                                background: Rectangle {
                                    radius: 6
                                    color: view.theme.tagFill
                                    border.color: view.theme.outline
                                }
                            }
                        }
                        Cell {
                            text: view.events[row.modelData.event] || ""
                            Layout.preferredWidth: 175
                            font.bold: row.started
                            color: row.eventInk
                        }
                    }
                }
            }
        }
    }
}

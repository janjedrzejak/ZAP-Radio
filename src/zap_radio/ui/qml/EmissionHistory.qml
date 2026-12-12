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
    component Cell: Label {
        color: view.theme.ink
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        textFormat: Text.PlainText
        elide: Text.ElideRight
    }
    RowLayout {
        Layout.fillWidth: true
        TextField {
            id: search
            objectName: "historySearch"
            Layout.fillWidth: true
            placeholderText: qsTr("Szukaj utworu lub playlisty")
            Accessible.name: placeholderText
        }
        ComboBox {
            id: eventType
            objectName: "historyEventFilter"
            Accessible.name: qsTr("Filtr rodzaju zdarzenia")
            implicitContentWidthPolicy: ComboBox.WidestText
            textRole: "label"
            valueRole: "event"
            model: [{ "label": qsTr("Wszystkie zdarzenia"), "event": "" }].concat(
                Object.keys(view.events).map(event => ({ "label": view.events[event], "event": event })))
        }
    }
    Label {
        visible: entries.count === 0
        color: view.theme.secondaryInk
        text: view.library?.status === "storage_error" ? qsTr("Nie można odczytać historii.")
              : view.historyRows.length ? qsTr("Brak zdarzeń pasujących do filtrów.")
              : qsTr("Brak zapisów emisji.")
    }
    Frame {
        Layout.fillWidth: true
        padding: 10
        background: Rectangle { radius: 5; color: view.theme.rail; border.color: view.theme.border }
        contentItem: RowLayout {
            spacing: 10
            Cell { text: qsTr("Czas · Warszawa"); Layout.preferredWidth: 155; font.bold: true }
            Cell { text: qsTr("Utwór"); Layout.preferredWidth: 275; font.bold: true }
            Cell { text: qsTr("Playlista"); Layout.preferredWidth: 170; font.bold: true }
            Cell { text: qsTr("Zdarzenie"); Layout.preferredWidth: 135; font.bold: true }
        }
    }
    ListView {
        id: entries
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(contentHeight, 410)
        clip: true
        spacing: 4
        objectName: "historyEntries"
        model: view.filtered
        activeFocusOnTab: count > 0
        Accessible.name: qsTr("Zdarzenia emisji")
        keyNavigationEnabled: true
        ScrollBar.vertical: ScrollBar {}
        delegate: Frame {
            id: row
            required property var modelData
            width: entries.width - 10
            Accessible.name: [row.modelData.title, row.modelData.when, row.modelData.playlist,
                              view.events[row.modelData.event]].join(" · ")
            background: Rectangle {
                radius: 5
                color: view.theme.surface
                border.color: entries.activeFocus && row.ListView.isCurrentItem
                              ? view.theme.ink : view.theme.border
            }
            padding: 10
            contentItem: RowLayout {
                spacing: 10
                Cell { text: row.modelData.when; Layout.preferredWidth: 155; color: view.theme.secondaryInk }
                Cell { text: row.modelData.title; Layout.preferredWidth: 275; font.bold: true }
                Cell { text: row.modelData.playlist; Layout.preferredWidth: 170 }
                Cell {
                    text: view.events[row.modelData.event] || ""
                    Layout.preferredWidth: 135
                    color: row.modelData.event === "failed" ? view.theme.danger
                          : row.modelData.event === "started" ? view.theme.good : view.theme.secondaryInk
                }
            }
        }
    }
}

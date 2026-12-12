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
            width: entries.width - 14
            Accessible.name: [row.modelData.title, row.modelData.when, row.modelData.playlist,
                              view.events[row.modelData.event]].join(" · ")
            background: Rectangle {
                radius: 5
                color: view.theme.surface
                border.color: entries.activeFocus && row.ListView.isCurrentItem
                              ? view.theme.ink : view.theme.border
            }
            contentItem: ColumnLayout {
                Label {
                    Layout.fillWidth: true
                    color: view.theme.ink
                    text: row.modelData.title
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                }
                Label {
                    Layout.fillWidth: true
                    color: view.theme.secondaryInk
                    text: [row.modelData.when, row.modelData.playlist,
                           view.events[row.modelData.event]].join(" · ")
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                }
            }
        }
    }
}

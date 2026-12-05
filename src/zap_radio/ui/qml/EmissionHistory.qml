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
    Label {
        visible: entries.count === 0
        color: view.theme.secondaryInk
        text: qsTr("Brak zapisów emisji.")
    }
    ListView {
        id: entries
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(contentHeight, 410)
        clip: true
        spacing: 4
        model: view.library?.history ?? []
        ScrollBar.vertical: ScrollBar {}
        delegate: Frame {
            id: row
            required property var modelData
            width: entries.width - 14
            background: Rectangle { radius: 5; color: view.theme.surface; border.color: view.theme.border }
            contentItem: ColumnLayout {
                Label {
                    Layout.fillWidth: true
                    color: view.theme.ink
                    text: row.modelData.title
                    elide: Text.ElideRight
                }
                Label {
                    Layout.fillWidth: true
                    color: view.theme.secondaryInk
                    text: [row.modelData.when, row.modelData.playlist,
                           view.events[row.modelData.event]].join(" · ")
                    elide: Text.ElideRight
                }
            }
        }
    }
}

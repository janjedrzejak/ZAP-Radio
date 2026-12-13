pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property Theme theme
    required property var queueModel
    spacing: 5

    StudioHeading {
        Layout.fillWidth: true
        theme: view.theme
        title: qsTr("Lista emisyjna")
        shape: 1
    }

    Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: view.theme.secondaryInk
        text: rows.count === 0 ? qsTr("Brak pozostałych emisji w dzisiejszym planie.")
                              : qsTr("Europe/Warsaw · Godziny przyszłych wejść są prognozami.")
    }

    ListView {
        id: rows
        objectName: "airQueue"
        Layout.fillWidth: true
        Layout.preferredHeight: 320
        visible: count > 0
        clip: true
        reuseItems: true
        model: view.queueModel
        ScrollBar.vertical: ScrollBar {}
        Accessible.name: qsTr("Lista emisyjna do końca dnia")

        delegate: Rectangle {
            id: row
            required property var entry
            required property int index
            readonly property bool heading: entry.heading
            readonly property bool current: entry.current ?? false
            width: rows.width
            height: heading ? 30 : 49
            color: heading || current ? view.theme.controlTop
                 : index % 2 === 0 ? view.theme.panel : "transparent"
            border.width: current ? 1 : 0
            border.color: view.theme.accent
            Accessible.role: Accessible.ListItem
            Accessible.name: [when.text, title.text, artist.text, length.text].join(" ")

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 8
                anchors.rightMargin: 18
                spacing: 9
                Label {
                    id: when
                    Layout.preferredWidth: row.heading ? 151 : 108
                    color: row.current ? view.theme.accent : view.theme.secondaryInk
                    text: row.heading ? row.entry.start + "–" + row.entry.end
                        : row.entry.start + "\n" + (row.entry.observed
                            ? qsTr("Start rzeczywisty") : row.entry.conditional
                                ? qsTr("Po wznowieniu") : qsTr("Prognoza"))
                    font.pixelSize: 12
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    spacing: 1
                    Label {
                        id: title
                        Layout.fillWidth: true
                        text: row.entry.title
                        color: view.theme.ink
                        font.bold: row.current || row.heading
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        ToolTip.visible: truncated && titleHover.hovered
                        ToolTip.text: text
                        HoverHandler { id: titleHover }
                    }
                    Label {
                        id: artist
                        visible: !row.heading
                        Layout.fillWidth: true
                        text: row.entry.artist || qsTr("Wykonawca nieznany")
                        color: view.theme.secondaryInk
                        font.pixelSize: 12
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        ToolTip.visible: truncated && artistHover.hovered
                        ToolTip.text: text
                        HoverHandler { id: artistHover }
                    }
                }
                Label {
                    id: length
                    visible: !row.heading
                    Layout.preferredWidth: 112
                    horizontalAlignment: Text.AlignRight
                    color: row.entry.partial ? view.theme.warning : view.theme.secondaryInk
                    text: row.heading ? "" : row.entry.partial
                        ? qsTr("%1 z %2").arg(row.entry.partial).arg(row.entry.duration)
                        : row.entry.duration
                }
            }
        }
    }
}

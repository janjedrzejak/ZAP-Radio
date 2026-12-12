pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Frame {
    id: readout
    required property Theme theme
    required property string heading
    required property string value
    required property string detail
    property color valueColor: theme.number
    padding: 13
    background: Rectangle { radius: 8; color: readout.theme.surface; border.color: readout.theme.border }
    contentItem: ColumnLayout {
        spacing: 3
        Label {
            text: readout.heading
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: readout.theme.secondaryInk
            font.bold: true
        }
        Label {
            text: readout.value
            color: readout.valueColor
            font.family: "Consolas"
            font.pixelSize: 34
            font.bold: true
        }
        Label {
            text: readout.detail
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
            color: readout.theme.secondaryInk
        }
    }
}

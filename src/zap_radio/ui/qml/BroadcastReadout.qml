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
    required property int shape
    property color valueColor: theme.ink
    property bool compact: false

    padding: compact ? 11 : 17
    background: StudioSurface { theme: readout.theme }

    contentItem: RowLayout {
        spacing: readout.compact ? 9 : 15
        StudioIcon {
            shape: readout.shape
            ink: readout.theme.accent
            Layout.preferredWidth: readout.compact ? 24 : 34
            Layout.preferredHeight: readout.compact ? 24 : 34
            Layout.alignment: Qt.AlignTop
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            spacing: 3
            Label {
                text: readout.heading
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: readout.theme.ink
                font.pixelSize: readout.compact ? 13 : 16
                font.bold: true
            }
            Label {
                text: readout.value
                color: readout.valueColor
                font.family: "Consolas"
                font.pixelSize: readout.compact ? 29 : 46
                font.bold: true
            }
            Label {
                text: readout.detail
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
                color: readout.theme.secondaryInk
                font.pixelSize: readout.compact ? 12 : 14
            }
        }
    }
}

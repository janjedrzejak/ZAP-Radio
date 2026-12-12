pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RowLayout {
    id: heading
    required property Theme theme
    required property int shape
    required property string title
    property int titleSize: 18
    property int iconSize: 24
    spacing: 10

    StudioIcon {
        shape: heading.shape
        ink: heading.theme.accent
        Layout.preferredWidth: heading.iconSize
        Layout.preferredHeight: heading.iconSize
    }

    Label {
        Layout.fillWidth: true
        text: heading.title
        color: heading.theme.ink
        font.bold: true
        font.pixelSize: heading.titleSize
        wrapMode: Text.Wrap
        Accessible.role: Accessible.Heading
    }
}

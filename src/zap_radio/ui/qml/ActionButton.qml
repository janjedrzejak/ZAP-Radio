pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Button {
    id: action
    required property Theme theme
    property bool primaryAction: false
    readonly property bool filled: enabled && primaryAction
    leftPadding: 16
    rightPadding: 16
    topPadding: 8
    bottomPadding: 8
    Layout.minimumHeight: 40

    background: Rectangle {
        radius: 6
        color: !action.enabled ? action.theme.surface
             : action.filled ? (action.down ? Qt.darker(action.theme.primary, 1.15)
                                : action.hovered ? Qt.lighter(action.theme.primary, 1.10)
                                : action.theme.primary)
             : action.down ? Qt.darker(action.theme.background, 1.08)
             : action.hovered ? action.theme.background : action.theme.surface
        border.width: action.visualFocus ? 2 : 1
        border.color: action.visualFocus ? (action.filled ? "#FFFFFF" : action.theme.ink)
                    : action.filled ? action.theme.primary : action.theme.border
    }

    contentItem: Label {
        text: action.text
        color: !action.enabled ? action.theme.secondaryInk
                               : action.filled ? "#FFFFFF" : action.theme.ink
        font: action.font
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
}

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Button {
    id: action
    required property Theme theme
    property bool primaryAction: false
    property int shape: -1
    readonly property bool filled: enabled && primaryAction
    leftPadding: 12
    rightPadding: 12
    topPadding: 8
    bottomPadding: 8
    Layout.minimumHeight: 36

    background: Rectangle {
        radius: 6
        color: !action.enabled ? action.theme.panel
               : action.filled ? action.theme.actionTop : action.theme.controlTop
        gradient: Gradient {
            GradientStop {
                position: 0
                color: !action.enabled ? action.theme.panel
                    : action.filled ? action.theme.actionTop
                    : action.hovered ? Qt.lighter(action.theme.controlTop, 1.1) : action.theme.controlTop
            }
            GradientStop {
                position: 1
                color: !action.enabled ? action.theme.panel
                    : action.filled ? action.theme.actionBottom
                    : action.down ? action.theme.well : action.theme.controlBottom
            }
        }
        border.width: action.visualFocus ? 2 : 1
        border.color: action.visualFocus ? (action.filled ? "#FFFFFF" : action.theme.accent)
                    : action.filled ? action.theme.accent : action.theme.outline
    }

    contentItem: Label {
        id: actionLabel
        text: action.text
        font: action.font
        leftPadding: action.shape >= 0 ? 24 : 0
        color: !action.enabled ? action.theme.secondaryInk
                                   : action.filled ? "white" : action.theme.ink
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        StudioIcon {
            visible: action.shape >= 0
            x: action.text.length ? 0 : (actionLabel.width - width) / 2
            anchors.verticalCenter: parent.verticalCenter
            width: 17
            height: 17
            shape: action.shape
            ink: !action.enabled ? action.theme.secondaryInk
                 : action.filled ? "white" : action.theme.accent
        }
    }
}

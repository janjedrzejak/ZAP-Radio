pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: setting
    required property var desktop
    required property Theme theme
    readonly property string registrationState: desktop?.startupState ?? "unavailable"
    spacing: 6

    ActionButton {
        theme: setting.theme
        objectName: "toggleWindowsStartup"
        enabled: setting.registrationState === "off" || setting.registrationState === "on"
        text: setting.registrationState === "on" ? qsTr("Wyłącz start po zalogowaniu")
                                     : qsTr("Włącz start po zalogowaniu")
        onClicked: setting.desktop.setStartup(setting.registrationState === "off")
    }

    Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: setting.desktop?.message === "startup_error" ? setting.theme.danger
                                                            : setting.theme.secondaryInk
        text: setting.desktop?.message === "startup_error" || setting.registrationState === "error"
            ? qsTr("Nie można odczytać ani zapisać ustawienia startu.")
            : setting.registrationState === "another_installation"
                ? qsTr("Start po zalogowaniu jest przypisany do innej kopii ZAP Radio.")
            : setting.registrationState === "unavailable"
                ? qsTr("Start po zalogowaniu wymaga pakietu aplikacji dla Windows.")
            : setting.registrationState === "on"
                ? qsTr("ZAP Radio uruchomi się po zalogowaniu na tym koncie Windows.")
                : qsTr("Start po zalogowaniu jest wyłączony.")
    }
}

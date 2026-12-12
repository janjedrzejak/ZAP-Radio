pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Frame {
    id: view
    required property var controller
    required property Theme theme
    property bool compact: false
    readonly property var master: controller.master
    readonly property int cap: controller.operatorAudio?.calibratedPercent ?? 0
    readonly property bool available: controller.audioOutput?.state === "ready"
    readonly property var track: controller.library?.nowPlaying ?? ({})

    readonly property int travelHeight: compact ? 146 : 194

    padding: 14
    background: Rectangle { radius: 8; color: view.theme.surface; border.color: view.theme.border }
    contentItem: ColumnLayout {
        spacing: 10
        Label {
            text: qsTr("Wyjście emisyjne")
            color: view.theme.ink
            font.pixelSize: view.compact ? 16 : 18
            font.bold: true
            Accessible.role: Accessible.Heading
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Item {
                Layout.preferredWidth: 42
                Layout.preferredHeight: view.travelHeight
                Repeater {
                    model: [100, 75, 50, 25, 0]
                    delegate: Label {
                        required property int modelData
                        x: 0
                        y: 12 + (1 - modelData / 100) * (fader.height - 24) - height / 2
                        width: parent.width
                        horizontalAlignment: Text.AlignRight
                        text: (modelData === 100 ? "0" : modelData === 0 ? "−∞"
                               : (20 * Math.log10(modelData / 100)).toFixed(1).replace("-", "−").replace(".", ",")) + " ─"
                        color: view.theme.secondaryInk
                        font.family: "Consolas"
                        font.pixelSize: 12
                    }
                }
            }
            Slider {
                id: fader
                objectName: "masterFader"
                from: 0
                to: 100
                stepSize: 1
                snapMode: Slider.SnapAlways
                orientation: Qt.Vertical
                Layout.preferredHeight: view.travelHeight
                Layout.preferredWidth: 38
                topPadding: 12
                bottomPadding: 12
                enabled: !!view.master && !view.master.failed
                value: view.master?.percent ?? 100
                Accessible.name: qsTr("MASTER, procent amplitudy")
                Accessible.description: qsTr("Poziom względem zapisanego limitu wyjścia, od −∞ do 0 dB.")
                onMoved: view.master.setPercent(Math.round(value))
                background: Rectangle {
                    x: fader.width / 2 - width / 2
                    y: fader.topPadding
                    width: 7
                    height: fader.availableHeight
                    radius: 4
                    color: view.theme.background
                    border.color: fader.visualFocus ? view.theme.accent : view.theme.border
                    border.width: fader.visualFocus ? 2 : 1
                }
                handle: Rectangle {
                    x: (fader.width - width) / 2
                    y: fader.topPadding + fader.visualPosition * fader.availableHeight - height / 2
                    width: 34
                    height: 23
                    radius: 4
                    color: fader.pressed ? view.theme.accent : view.theme.secondaryInk
                    border.width: fader.visualFocus ? 2 : 1
                    border.color: fader.visualFocus ? view.theme.accent : view.theme.background
                    Rectangle {
                        anchors.centerIn: parent
                        width: 22
                        height: 2
                        color: view.theme.background
                    }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 7
                Label {
                    text: qsTr("MASTER")
                    color: view.theme.secondaryInk
                    font.bold: true
                }
                Label {
                    objectName: "masterDb"
                    text: qsTr("%1 dB").arg(view.master?.decibels ?? "—")
                    color: view.theme.accent
                    font.family: "Consolas"
                    font.pixelSize: 20
                    font.bold: true
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    text: qsTr("Amplituda: %1%").arg(view.master?.percent ?? 0)
                    color: view.theme.secondaryInk
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: view.cap ? qsTr("Limit: %1%").arg(view.cap) : qsTr("Limit nieustalony")
                    color: view.theme.ink
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    visible: !view.controller.stopActive && view.track.mode === "playing"
                    text: qsTr("Wzmocnienie: %1%").arg(Number(view.master?.muted ? 0
                        : (view.track.effectiveGain ?? 0) * 100).toLocaleString(Qt.locale("pl_PL"), "f", 2))
                    color: view.theme.secondaryInk
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: view.available ? qsTr("Wyjście dostępne") : qsTr("Wyjście niedostępne")
                    color: view.available ? view.theme.good : view.theme.warning
                }
            }
        }
        ActionButton {
            objectName: "masterMute"
            theme: view.theme
            text: view.master?.muted ? qsTr("MUTE · włączone") : qsTr("MUTE · wyłączone")
            primaryAction: view.master?.muted ?? true
            enabled: !!view.master && !view.master.failed
            Layout.fillWidth: true
            Accessible.description: qsTr("Wycisza wyjście ZAP Radio. Odtwarzanie w ramach emisji trwa do końca zezwolenia.")
            onClicked: view.master.toggleMute()
        }
        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            visible: (view.master?.failed ?? false) || (view.master?.pending ?? false)
            text: view.master?.failed ? qsTr("Błąd ustawień MASTER. Wyjście zablokowane.") : qsTr("Zapisywanie ustawień…")
            color: view.master?.failed ? view.theme.danger : view.theme.secondaryInk
        }
    }
}

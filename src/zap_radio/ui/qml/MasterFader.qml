pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Frame {
    id: view
    required property var controller
    required property Theme theme
    readonly property alias tutorialMuteTarget: muteButton
    property bool compact: false
    property bool tall: false
    readonly property var master: controller.master
    readonly property int cap: controller.operatorAudio?.calibratedPercent ?? 0
    readonly property bool available: controller.audioOutput?.state === "ready"
    readonly property var track: controller.library?.nowPlaying ?? ({})
    readonly property int travelHeight: compact ? 152 : tall ? 348 : 231
    readonly property int handleHeight: compact ? 30 : tall ? 54 : 42

    padding: view.compact ? 9 : 12
    background: StudioSurface { theme: view.theme }

    contentItem: ColumnLayout {
        spacing: view.compact ? 6 : 11
        StudioHeading {
            Layout.fillWidth: true
            theme: view.theme
            shape: 9
            title: qsTr("Wyjście emisyjne")
            titleSize: view.compact ? 16 : 20
            iconSize: view.compact ? 20 : 26
        }
        Frame {
            Layout.fillWidth: true
            Layout.fillHeight: true
            padding: view.compact ? 7 : 12
            background: Rectangle {
                id: faceplate
                radius: 8
                border.color: view.theme.outline
                gradient: Gradient {
                    GradientStop { position: 0; color: view.theme.dark ? "#2D3C4B" : "#DBE7ED" }
                    GradientStop { position: 1; color: view.theme.dark ? "#172735" : "#C7D9E3" }
                }
                Repeater {
                    model: view.compact ? 0 : 4
                    delegate: Rectangle {
                        required property int index
                        width: 10
                        height: 10
                        radius: 5
                        x: index % 2 === 0 ? 5 : faceplate.width - width - 5
                        y: index < 2 ? 5 : faceplate.height - height - 5
                        color: view.theme.well
                        border.color: view.theme.outline
                        Rectangle {
                            anchors.centerIn: parent
                            width: 5
                            height: 1
                            rotation: 40
                            color: view.theme.outline
                        }
                    }
                }
            }

            contentItem: RowLayout {
                spacing: view.compact ? 5 : 8
                Item {
                    Layout.preferredWidth: view.compact ? 34 : 43
                    Layout.preferredHeight: view.travelHeight
                    Repeater {
                        model: [100, 75, 50, 25, 0]
                        delegate: Label {
                            required property int modelData
                            x: 0
                            y: fader.topPadding + (1 - modelData / 100) * fader.availableHeight - height / 2
                            width: parent.width
                            horizontalAlignment: Text.AlignRight
                            text: (modelData === 100 ? "0 dB" : modelData === 0 ? "−∞"
                                   : (20 * Math.log10(modelData / 100)).toFixed(1).replace("-", "−").replace(".", ",")) + " ─"
                            color: view.theme.ink
                            font.family: "Consolas"
                            font.pixelSize: view.compact ? 10 : 11
                        }
                    }
                }

                Slider {
                    id: fader
                    objectName: "masterFader"
                    from: 0
                    to: 100
                    stepSize: 1
                    orientation: Qt.Vertical
                    Layout.preferredHeight: view.travelHeight
                    Layout.preferredWidth: view.compact ? 29 : 38
                    topPadding: view.handleHeight / 2
                    bottomPadding: topPadding
                    enabled: !!view.master && !view.master.failed
                    value: view.master?.requestedPercent ?? 100
                    Accessible.name: qsTr("MASTER, procent amplitudy")
                    Accessible.description: qsTr("Poziom względem zapisanego limitu wyjścia, od −∞ do 0 dB.")
                    onMoved: view.master.setPercent(Math.round(value))

                    MouseArea {
                        id: pointer
                        anchors.fill: parent
                        z: 1
                        preventStealing: true
                        property real startY: 0
                        property real startPercent: 0

                        function requestPercent(percent: real): void {
                            view.master.setPercent(Math.round(Math.max(0, Math.min(100, percent))));
                        }

                        onPressed: function(mouse) {
                            const onHandle = sliderHandle.contains(Qt.point(mouse.x - sliderHandle.x,
                                                                             mouse.y - sliderHandle.y));
                            // Keep the grab point even if focusing the control scrolls the viewport.
                            startY = mapToItem(null, mouse.x, mouse.y).y;
                            startPercent = onHandle ? fader.value
                                : 100 * (1 - (mouse.y - fader.topPadding) / fader.availableHeight);
                            fader.forceActiveFocus(Qt.MouseFocusReason);
                            if (!onHandle)
                                requestPercent(startPercent);
                        }
                        onPositionChanged: function(mouse) {
                            if (pressed) {
                                const distance = mapToItem(null, mouse.x, mouse.y).y - startY;
                                requestPercent(startPercent - 100 * distance / fader.availableHeight);
                            }
                        }
                    }

                    background: Rectangle {
                        x: (fader.width - width) / 2
                        y: fader.topPadding
                        width: view.compact ? 8 : 10
                        height: fader.availableHeight + 1
                        radius: width / 2
                        color: view.theme.dark ? "#040B12" : "#607785"
                        border.color: fader.visualFocus ? view.theme.accent : view.theme.outline
                        border.width: fader.visualFocus ? 2 : 1
                    }
                    handle: Rectangle {
                        id: sliderHandle
                        x: (fader.width - width) / 2
                        y: fader.topPadding + fader.visualPosition * fader.availableHeight - height / 2
                        width: view.compact ? 26 : 34
                        height: view.handleHeight
                        radius: 4
                        border.width: fader.visualFocus ? 2 : 1
                        border.color: fader.visualFocus || fader.pressed || pointer.pressed ? view.theme.accent : view.theme.well
                        gradient: Gradient {
                            GradientStop { position: 0; color: "#DEE6E9" }
                            GradientStop { position: 0.12; color: "#8C9AA4" }
                            GradientStop { position: 0.47; color: "#566879" }
                            GradientStop { position: 0.51; color: "#B7C7D1" }
                            GradientStop { position: 0.93; color: "#586878" }
                            GradientStop { position: 1; color: "#293C4C" }
                        }
                        Column {
                            anchors.centerIn: parent
                            spacing: 2
                            Repeater {
                                model: view.compact ? 5 : 9
                                delegate: Rectangle {
                                    required property int index
                                    width: sliderHandle.width - 6
                                    height: 1
                                    color: index % 2 ? "#8394A0" : "#253647"
                                }
                            }
                        }
                        Rectangle {
                            anchors.centerIn: parent
                            width: sliderHandle.width - 4
                            height: 2
                            color: fader.pressed || pointer.pressed ? view.theme.accent : "#F4FAFD"
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    spacing: view.compact ? 5 : 9
                    Frame {
                        Layout.fillWidth: true
                        padding: view.compact ? 6 : 10
                        background: StudioSurface { theme: view.theme; inset: true }
                        contentItem: ColumnLayout {
                            spacing: view.compact ? 2 : 5
                            Label {
                                Layout.fillWidth: true
                                text: qsTr("Poziom MASTER")
                                color: view.theme.ink
                                wrapMode: Text.Wrap
                                font.pixelSize: view.compact ? 11 : 14
                            }
                            Label {
                                objectName: "masterDb"
                                text: qsTr("%1 dB").arg(view.master?.decibels ?? "—")
                                color: view.theme.accent
                                font.family: "Consolas"
                                font.pixelSize: view.compact ? 17 : 26
                                font.bold: true
                            }
                            Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                text: qsTr("Amplituda: %1%").arg(view.master?.percent ?? 0)
                                color: view.theme.secondaryInk
                                font.pixelSize: view.compact ? 10 : 12
                            }
                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 1
                                color: view.theme.outline
                            }
                            Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                text: view.cap ? qsTr("Limit: %1%").arg(view.cap) : qsTr("Limit nieustalony")
                                color: view.theme.ink
                                font.pixelSize: view.compact ? 11 : 14
                            }
                            Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                visible: !view.controller.stopActive && view.track.mode === "playing"
                                text: qsTr("Wzmocnienie: %1%").arg(Number(view.master?.muted ? 0
                                    : (view.track.effectiveGain ?? 0) * 100).toLocaleString(Qt.locale("pl_PL"), "f", 2))
                                color: view.theme.secondaryInk
                                font.pixelSize: view.compact ? 10 : 12
                            }
                        }
                    }
                    ActionButton {
                        id: muteButton
                        objectName: "masterMute"
                        theme: view.theme
                        text: qsTr("MUTE")
                        shape: 10
                        font.bold: true
                        primaryAction: view.master?.muted ?? true
                        enabled: !!view.master && !view.master.failed
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        leftPadding: view.compact ? 4 : 9
                        rightPadding: leftPadding
                        Accessible.name: view.master?.muted ? qsTr("MUTE włączone") : qsTr("MUTE wyłączone")
                        Accessible.description: qsTr("Wycisza wyjście ZAP Radio. Odtwarzanie w ramach emisji trwa do końca zezwolenia.")
                        onClicked: view.master.toggleMute()
                    }
                    Label {
                        Layout.fillWidth: true
                        text: view.master?.muted ? qsTr("Wyciszenie włączone")
                              : view.available ? qsTr("Wyjście dostępne") : qsTr("Wyjście niedostępne")
                        color: view.master?.muted ? view.theme.ink : view.available ? view.theme.good : view.theme.warning
                        wrapMode: Text.Wrap
                        font.pixelSize: view.compact ? 10 : 12
                    }
                }
            }
        }
        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            // Reserve the status line so a pending write cannot shift the fader.
            opacity: view.master?.failed || view.master?.pending ? 1 : 0
            Accessible.ignored: opacity === 0
            text: view.master?.failed ? qsTr("Błąd ustawień MASTER. Wyjście zablokowane.") : qsTr("Zapisywanie ustawień…")
            color: view.master?.failed ? view.theme.danger : view.theme.secondaryInk
        }
    }
}

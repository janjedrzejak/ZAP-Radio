pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Frame {
    id: panel
    objectName: "automationPanel"
    required property var controller
    required property Theme theme
    signal openPage(int page)
    signal collapse()

    readonly property var setup: controller.commissioning
    readonly property var checks: setup?.checks ?? ({})
    readonly property var operatorAudio: controller.operatorAudio
    readonly property bool stopSaved: controller.stopSaved
    readonly property bool muted: controller.master?.muted ?? false
    readonly property int testSeconds: operatorAudio?.mode === "manual" ? operatorAudio.remainingSeconds : 0
    readonly property bool needsSetup: !checks.output || !checks.normalization
        || !checks.timetable || !checks.calibration || !checks.stopCheck
    readonly property Item tutorialStopTarget: stopTrial.visible ? stopTrial : instructionLabel
    readonly property Item tutorialConsentTarget: confirmed.visible ? confirmed : instructionLabel
    property bool stopAttempted: false
    property bool enableRejected: false

    Component.onCompleted: collapseButton.forceActiveFocus(Qt.OtherFocusReason)
    padding: 12
    background: StudioSurface { theme: panel.theme }

    component PanelButton: ActionButton { theme: panel.theme }

    function instruction(): string {
        if (stopSaved && checks.stopCheck)
            return qsTr("Próba STOP zaliczona. Wybierz „Zwolnij blokadę”, aby włączyć emisję.")
        if (checks.locked)
            return qsTr("Emisja jest zablokowana. Sprawdź komunikat na pulpicie.")
        if (checks.manual)
            return qsTr("Próba trwa (%1 s). Gdy usłyszysz sygnał, naciśnij teraz STOP awaryjny.").arg(testSeconds)
        if (testSeconds > 1)
            return qsTr("Przygotowywanie sygnału… Poczekaj na komunikat o trwającej próbie.")
        if (testSeconds === 1)
            return qsTr("Próba dobiega końca. Zaczekaj i uruchom ją ponownie.")
        if (checks.ready)
            return qsTr("Jeśli trwa zaplanowana przerwa, muzyka może zacząć grać od razu.")
        if (checks.calibration && !checks.stopCheck && muted)
            return qsTr("Wyłącz MUTE, aby sprawdzić STOP.")
        if (stopAttempted && !checks.stopCheck)
            return qsTr("Próba STOP nie została zaliczona. Ponów próbę i naciśnij STOP podczas sygnału.")
        if (!needsSetup)
            return qsTr("Emisja jest niedostępna. Sprawdź stan wyjścia dźwięku.")
        return qsTr("Przed włączeniem emisji sprawdź brakujące ustawienia.")
    }

    contentItem: ColumnLayout {
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: panel.needsSetup ? qsTr("Sugestie konfiguracji") : qsTr("Automatyzacja")
                Accessible.role: Accessible.Heading
                color: panel.theme.ink
                font.bold: true
                font.pixelSize: 18
                wrapMode: Text.Wrap
            }
            PanelButton {
                id: collapseButton
                objectName: "collapseCommissioning"
                text: qsTr("Zwiń")
                onClicked: panel.collapse()
            }
        }

        Flow {
            Layout.fillWidth: true
            visible: panel.needsSetup
            spacing: 8

            PanelButton {
                objectName: "suggestAudioOutput"
                visible: !panel.checks.output
                text: qsTr("Wybierz wyjście")
                onClicked: panel.openPage(3)
            }
            PanelButton {
                objectName: "suggestMusicLibrary"
                visible: !panel.checks.normalization
                text: qsTr("Dodaj muzykę do playlisty")
                onClicked: panel.openPage(2)
            }
            PanelButton {
                objectName: "suggestSchedule"
                visible: !panel.checks.timetable
                text: qsTr("Sprawdź plan i playlisty")
                onClicked: panel.openPage(1)
            }
            PanelButton {
                objectName: "suggestCalibration"
                visible: !panel.checks.calibration
                text: qsTr("Skalibruj głośność")
                onClicked: panel.openPage(3)
            }
            PanelButton {
                id: stopTrial
                objectName: "commissioningManualTest"
                visible: !panel.checks.stopCheck
                enabled: !!panel.operatorAudio && !!panel.checks.calibration && !panel.checks.locked
                    && !panel.muted && panel.operatorAudio.mode === ""
                text: qsTr("Sprawdź STOP (10 s)")
                Accessible.description: qsTr("Próba wymaga dostępnego wyjścia i zapisanego limitu głośności.")
                onClicked: {
                    panel.stopAttempted = true
                    panel.operatorAudio.startManual()
                }
            }
        }

        Label {
            id: instructionLabel
            objectName: "commissioningInstruction"
            Layout.fillWidth: true
            color: panel.theme.secondaryInk
            wrapMode: Text.Wrap
            text: panel.instruction()
        }

        Flow {
            Layout.fillWidth: true
            spacing: 8

            CheckBox {
                id: confirmed
                objectName: "commissioningConsent"
                visible: enabled
                enabled: !!panel.checks.ready
                onEnabledChanged: if (!enabled) checked = false
                text: qsTr("Zgadzam się na emisję według planu")
            }
            PanelButton {
                objectName: "enableAutomation"
                enabled: !!panel.checks.ready && confirmed.checked
                text: qsTr("Włącz automatyzację")
                primaryAction: true
                Accessible.description: enabled ? ""
                    : panel.checks.ready ? qsTr("Zaznacz zgodę na emisję.")
                    : qsTr("Emisja wymaga gotowej konfiguracji i zwolnionej blokady.")
                onClicked: {
                    panel.setup.enable(confirmed.checked)
                    confirmed.checked = false
                    panel.enableRejected = !panel.setup.checks.enabled
                }
            }
        }
        Label {
            visible: panel.enableRejected && !panel.checks.enabled
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: panel.theme.danger
            text: qsTr("Nie udało się włączyć automatyzacji. Sprawdź konfigurację i playlisty.")
        }
    }
}

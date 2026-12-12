pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Frame {
    id: wizard
    required property var controller
    required property Theme theme
    property var desktop: null
    signal openPage(int page)
    signal collapse()
    readonly property var setup: controller.commissioning
    readonly property var checks: setup?.checks ?? ({})
    readonly property bool stopSaved: controller.stopSaved
    readonly property string audioMessage: controller.operatorAudio?.message ?? ""
    readonly property int testSeconds: controller.operatorAudio?.mode === "manual"
        ? controller.operatorAudio.remainingSeconds : 0
    property bool stopSeen: stopSaved
    property bool enableRejected: false
    readonly property int step: !checks.output ? 0 : !checks.normalization ? 1
                                 : !checks.timetable ? 2 : !checks.calibration ? 3
                                 : !checks.stopCheck ? 4 : 5
    onStopSavedChanged: if (stopSaved) stopSeen = true
    onStepChanged: {
        confirmed.checked = false
        enableRejected = false
    }
    Component.onCompleted: collapseButton.forceActiveFocus(Qt.OtherFocusReason)
    padding: 16
    background: Rectangle { radius: 8; color: wizard.theme.surface; border.color: wizard.theme.border }

    component WizardButton: ActionButton { theme: wizard.theme }

    function stopInstruction(): string {
        if (controller.master?.muted)
            return qsTr("Wyłącz MUTE na pulpicie lub w ustawieniach dźwięku przed próbą STOP.")
        if (checks.manual)
            return qsTr("Próba trwa (%1 s). Jeśli słyszysz sygnał, naciśnij teraz STOP awaryjny w nagłówku.")
                .arg(testSeconds)
        if (testSeconds > 1)
            return qsTr("Przygotowywanie sygnału… Poczekaj na komunikat o trwającej próbie.")
        if (testSeconds === 1)
            return qsTr("Próba dobiega końca. Zaczekaj i uruchom ją ponownie.")
        if (stopSeen)
            return qsTr("Zwolniono blokadę, ale próba STOP nie została zaliczona. Uruchom próbę i naciśnij STOP podczas sygnału.")
        if (audioMessage === "interrupted" || audioMessage === "unavailable"
                || audioMessage === "storage_error")
            return qsTr("Próba nie ruszyła lub została przerwana. Sprawdź wyjście dźwięku i spróbuj ponownie.")
        if (audioMessage === "finished")
            return qsTr("Próba dobiegła końca. Uruchom ją ponownie i naciśnij STOP podczas sygnału.")
        return qsTr("Uruchom próbę. Gdy pojawi się odliczanie i usłyszysz sygnał, naciśnij STOP awaryjny.")
    }

    contentItem: ColumnLayout {
        spacing: 10
        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: qsTr("Uruchomienie automatyzacji")
                Accessible.role: Accessible.Heading
                color: wizard.theme.ink
                font.bold: true
                font.pixelSize: 20
                wrapMode: Text.Wrap
            }
            WizardButton {
                id: collapseButton
                objectName: "collapseCommissioning"
                text: qsTr("Zwiń kreator")
                onClicked: wizard.collapse()
            }
        }
        GridLayout {
            Layout.fillWidth: true
            columns: 2
            columnSpacing: 16
            Repeater {
                model: [
                    { "name": qsTr("Wyjście dźwięku"), "done": wizard.checks.output },
                    { "name": qsTr("Import i normalizacja"), "done": wizard.checks.normalization },
                    { "name": qsTr("Plan z gotowymi playlistami"), "done": wizard.checks.timetable },
                    { "name": qsTr("Kalibracja głośności"), "done": wizard.checks.calibration },
                    { "name": qsTr("Sprawdzenie STOP"), "done": wizard.checks.stopCheck },
                    { "name": qsTr("Zgoda na emisję"), "done": wizard.checks.enabled }
                ]
                delegate: Label {
                    required property var modelData
                    Layout.fillWidth: true
                    color: modelData.done ? wizard.theme.good : wizard.theme.ink
                    wrapMode: Text.Wrap
                    text: qsTr("%1 · %2").arg(modelData.name)
                        .arg(modelData.done ? qsTr("Gotowe") : qsTr("Do wykonania"))
                }
            }
        }
        Label {
            objectName: "commissioningInstruction"
            Layout.fillWidth: true
            color: wizard.theme.ink
            wrapMode: Text.Wrap
            text: wizard.stopSaved && wizard.checks.stopCheck
                ? qsTr("Próba STOP zaliczona. Wybierz „Zwolnij blokadę”, aby udzielić zgody na emisję.")
                : wizard.stopSaved
                    ? qsTr("Blokada jest aktywna. Próba STOP wymaga naciśnięcia przycisku podczas sygnału. Zwolnij blokadę, aby ponowić próbę.")
                : wizard.checks.locked
                    ? qsTr("Sprawdź stan blokady i zwolnij ją, aby kontynuować konfigurację.")
                : [
                    qsTr("Wybierz urządzenie, które ma obsługiwać ZAP Radio."),
                    qsTr("Zaimportuj folder lub pliki, poczekaj na normalizację i dodaj gotowy utwór do playlisty."),
                    qsTr("Dodaj co najmniej jedną aktywną przerwę. Każda aktywna przerwa musi mieć playlistę z gotowym utworem."),
                    qsTr("Odsłuchaj krótki sygnał i zapisz bezpieczny limit dla wybranego wyjścia."),
                    wizard.stopInstruction(),
                    qsTr("Zaznacz zgodę i wybierz „Włącz automatyzację”. Jeśli trwa zaplanowana przerwa, muzyka może zacząć grać od razu.")
                ][wizard.step]
        }
        WizardButton {
            visible: !wizard.checks.locked && wizard.step < 4
            primaryAction: true
            text: [qsTr("Wybierz wyjście"), qsTr("Otwórz bibliotekę"),
                   qsTr("Otwórz harmonogram"), qsTr("Otwórz kalibrację")][wizard.step] || ""
            onClicked: wizard.openPage([3, 2, 1, 3][wizard.step])
        }
        WizardButton {
            objectName: "commissioningManualTest"
            visible: !wizard.checks.locked && wizard.step === 4
            enabled: !(wizard.controller.operatorAudio?.mode.length > 0)
                     && !(wizard.controller.master?.muted ?? false)
            text: qsTr("Uruchom próbę do sprawdzenia STOP (10 s)")
            primaryAction: true
            onClicked: {
                wizard.stopSeen = false
                wizard.controller.operatorAudio.startManual()
            }
        }
        StartupSetting {
            Layout.fillWidth: true
            visible: wizard.step === 5 && !!wizard.desktop
            desktop: wizard.desktop
            theme: wizard.theme
        }
        CheckBox {
            id: confirmed
            objectName: "commissioningConsent"
            visible: wizard.step === 5
            enabled: !!wizard.checks.ready
            onEnabledChanged: if (!enabled) checked = false
            text: qsTr("Zgadzam się na automatyczną emisję według zapisanego planu")
        }
        WizardButton {
            objectName: "enableAutomation"
            enabled: wizard.step === 5 && !!wizard.checks.ready && confirmed.checked
            text: qsTr("Włącz automatyzację")
            primaryAction: true
            Accessible.description: enabled ? ""
                : wizard.step === 5 && wizard.checks.ready ? qsTr("Zaznacz zgodę na emisję.")
                : qsTr("Dokończ czynność wskazaną w kreatorze.")
            onClicked: {
                wizard.setup.enable(confirmed.checked)
                confirmed.checked = false
                wizard.enableRejected = !wizard.setup.checks.enabled
            }
        }
        Label {
            visible: wizard.enableRejected && !wizard.checks.enabled
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: wizard.theme.danger
            text: qsTr("Automatyzacja pozostała wyłączona. Sprawdź bieżący stan konfiguracji i playlist.")
        }
    }
}

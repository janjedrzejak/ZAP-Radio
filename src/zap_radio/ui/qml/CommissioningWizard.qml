pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Frame {
    id: wizard
    required property var controller
    required property Theme theme
    signal openPage(int page)
    signal collapse()
    readonly property var setup: controller.commissioning
    readonly property var checks: setup?.checks ?? ({})
    readonly property int step: !checks.output ? 0 : !checks.normalization ? 1
                                 : !checks.timetable ? 2 : !checks.calibration ? 3
                                 : !checks.stopCheck ? 4 : 5
    onStepChanged: confirmed.checked = false
    padding: 16
    background: Rectangle { radius: 8; color: wizard.theme.surface; border.color: wizard.theme.border }

    component WizardButton: ActionButton { theme: wizard.theme }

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
            WizardButton { text: qsTr("Zwiń kreator"); onClicked: wizard.collapse() }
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
            text: wizard.checks.locked ? qsTr("Sprawdź stan blokady i zwolnij ją, aby kontynuować konfigurację.")
                : [
                    qsTr("Wybierz urządzenie, które ma obsługiwać ZAP Radio."),
                    qsTr("Zaimportuj folder lub pliki, poczekaj na normalizację i dodaj gotowy utwór do playlisty."),
                    qsTr("Dodaj co najmniej jedną aktywną przerwę. Każda aktywna przerwa musi mieć playlistę z gotowym utworem."),
                    qsTr("Odsłuchaj krótki sygnał i zapisz bezpieczny limit dla wybranego wyjścia."),
                    wizard.checks.manual
                        ? qsTr("Naciśnij STOP awaryjny w nagłówku, gdy sygnał jest słyszalny.")
                        : qsTr("Uruchom próbę ręczną. Gdy zacznie grać, sprawdź przycisk STOP w nagłówku."),
                    qsTr("Sprawdź harmonogram i głośność. Jeśli trwa zaplanowana przerwa, muzyka może zacząć grać od razu.")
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
            text: qsTr("Uruchom próbę do sprawdzenia STOP (10 s)")
            primaryAction: true
            onClicked: wizard.controller.operatorAudio.startManual()
        }
        CheckBox {
            id: confirmed
            objectName: "commissioningConsent"
            visible: wizard.step === 5 && !!wizard.checks.ready
            text: qsTr("Zgadzam się na automatyczną emisję według zapisanego planu")
        }
        WizardButton {
            objectName: "enableAutomation"
            visible: wizard.step === 5 && !!wizard.checks.ready
            enabled: visible && confirmed.checked
            text: qsTr("Włącz automatyzację")
            primaryAction: true
            onClicked: {
                wizard.setup.enable(confirmed.checked)
                confirmed.checked = false
            }
        }
    }
}

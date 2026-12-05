pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: window
    required property var controller
    required property var recovery
    required property url schoolLogo
    property int currentPage: 0
    property date currentTime: new Date()
    readonly property var audioOutput: window.controller.audioOutput

    readonly property var silenceDetails: ({
        "clock_discontinuity": qsTr("Zmiana czasu lub przerwa w pracy. Harmonogram jest sprawdzany ponownie."),
        "clock_unavailable": qsTr("Nie można odczytać bieżącego czasu."),
        "invalid_slot_time": qsTr("Harmonogram zawiera niejednoznaczną godzinę."),
        "occurrence_retired": qsTr("Emisja w tej przerwie została już zakończona."),
        "outside_slot": qsTr("Poza zaplanowaną przerwą."),
        "output_stop_failed": qsTr("Nie można potwierdzić zatrzymania odtwarzania."),
        "output_unavailable": qsTr("Wyjście dźwięku jest niedostępne."),
        "playlist_unavailable": qsTr("Brak gotowej playlisty dla tej przerwy."),
        "time_zone_unavailable": qsTr("Dane strefy czasowej są niedostępne."),
        "timetable_unavailable": qsTr("Nie można potwierdzić zapisanego harmonogramu.")
    })

    readonly property list<string> sections: [
        qsTr("Pulpit"), qsTr("Harmonogram"), qsTr("Biblioteka muzyki"),
        qsTr("Ustawienia dźwięku"), qsTr("Historia emisji"), qsTr("Ustawienia systemu")
    ]
    readonly property list<string> unavailableMessages: [
        "", qsTr("Edycja przerw i wyjątków kalendarza pojawi się w kolejnej wersji."),
        qsTr("Import utworów i tworzenie list odtwarzania są w przygotowaniu."),
        "",
        qsTr("Historia będzie dostępna po uruchomieniu emisji."),
        ""
    ]
    readonly property var outputStatusText: ({
        "unselected": qsTr("Wybierz urządzenie, które ma obsługiwać ZAP Radio."),
        "ready": qsTr("Wybrane wyjście jest dostępne."),
        "missing": qsTr("Wybrane urządzenie jest odłączone lub niedostępne."),
        "route_error": qsTr("Nie udało się podłączyć wybranego wyjścia dźwięku."),
        "storage_error": qsTr("Nie można odczytać lub zapisać ustawienia wyjścia dźwięku.")
    })

    width: 1100
    height: 670
    minimumWidth: 840
    minimumHeight: 540
    visible: true
    title: "ZAP Radio"
    color: theme.background
    palette.windowText: theme.ink
    palette.text: theme.ink
    palette.buttonText: theme.ink
    palette.highlight: theme.primary

    Theme { id: theme; dark: themeSwitch.checked }

    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: window.currentTime = new Date()
    }

    component StatusCard: Frame {
        id: card
        required property string heading
        required property string value
        required property string detail
        property color valueColor: theme.ink
        padding: 18
        Layout.fillWidth: true
        background: Rectangle { radius: 8; color: theme.surface; border.color: theme.border }
        contentItem: ColumnLayout {
            spacing: 7
            Label { text: card.heading; color: theme.secondaryInk; font.pixelSize: 14 }
            Label {
                text: card.value
                color: card.valueColor
                font.pixelSize: 21
                font.bold: true
                wrapMode: Text.Wrap
                Layout.fillWidth: true
            }
            Label {
                text: card.detail
                color: theme.secondaryInk
                font.pixelSize: 14
                wrapMode: Text.Wrap
                Layout.fillWidth: true
            }
        }
    }

    component RecoveryButton: Button {
        id: action
        property bool primaryAction: false
        readonly property bool filled: enabled && primaryAction
        leftPadding: 16
        rightPadding: 16
        topPadding: 8
        bottomPadding: 8
        Layout.minimumHeight: 40

        background: Rectangle {
            radius: 6
            color: !action.enabled ? theme.surface
                 : action.filled ? (action.down ? Qt.darker(theme.primary, 1.15)
                                    : action.hovered ? Qt.lighter(theme.primary, 1.10)
                                    : theme.primary)
                 : action.down ? Qt.darker(theme.background, 1.08)
                 : action.hovered ? theme.background : theme.surface
            border.width: action.visualFocus ? 2 : 1
            border.color: action.visualFocus ? (action.filled ? "#FFFFFF" : theme.ink)
                        : action.filled ? theme.primary : theme.border
        }

        contentItem: Label {
            text: action.text
            color: !action.enabled ? theme.secondaryInk : action.filled ? "#FFFFFF" : theme.ink
            font: action.font
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
    }

    header: Rectangle {
        height: 76
        color: theme.navy

        RowLayout {
            id: headerRow
            anchors.fill: parent
            anchors.leftMargin: 24
            anchors.rightMargin: 24
            spacing: 16

            Image {
                id: headerLogo
                source: window.schoolLogo
                visible: status === Image.Ready
                fillMode: Image.PreserveAspectFit
                Layout.fillWidth: false
                Layout.preferredWidth: 68
                Layout.preferredHeight: 50
                Accessible.name: qsTr("Logo Zespołu Szkół Technicznych")
            }
            ColumnLayout {
                id: headerTitle
                Layout.fillWidth: true
                spacing: 3
                Label { text: "ZAP Radio"; color: "white"; font.pixelSize: 24; font.bold: true }
                Label { text: qsTr("Muzyka we właściwym czasie."); color: "#DFE9F4" }
            }
            // Reserve the header space that anchors the established STOP placement.
            Item {
                Layout.fillWidth: false
                readonly property real logoSpace: headerLogo.visible
                    ? headerLogo.Layout.preferredWidth + headerRow.spacing : 0
                readonly property real contentSpace: logoSpace + headerTitle.implicitWidth
                    + stopButton.Layout.preferredWidth + 2 * headerRow.spacing
                Layout.preferredWidth: Math.min(themeSwitch.implicitWidth,
                    Math.max(0, headerRow.width - contentSpace))
                Layout.preferredHeight: themeSwitch.implicitHeight
            }
            Button {
                id: stopButton
                objectName: "emergencyStopButton"
                text: qsTr("STOP awaryjny")
                Accessible.description: qsTr("Zapisuje blokadę awaryjną")
                Layout.fillWidth: false
                Layout.preferredWidth: 158
                Layout.preferredHeight: 46
                font.bold: true
                palette.button: theme.stopButton
                palette.buttonText: "white"
                palette.highlight: "white"
                background: Rectangle {
                    color: stopButton.down ? "#891C2A" : theme.stopButton
                    radius: 6
                    border.width: stopButton.visualFocus ? 2 : 0
                    border.color: "white"
                }
                onClicked: window.controller.requestStop()
            }
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            objectName: "navigationSidebar"
            Layout.preferredWidth: 228
            Layout.fillHeight: true
            color: theme.surface

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 8

                Repeater {
                    model: window.sections
                    delegate: Button {
                        id: navButton
                        required property int index
                        required property string modelData
                        text: modelData
                        highlighted: window.currentPage === index
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        Layout.preferredHeight: 44
                        background: Rectangle {
                            radius: 6
                            color: navButton.highlighted ? theme.primary
                                   : navButton.hovered ? theme.background : theme.surface
                            border.width: navButton.visualFocus ? 2 : 0
                            border.color: navButton.highlighted ? "white" : theme.primary
                        }
                        contentItem: Label {
                            text: navButton.text
                            color: navButton.highlighted ? "white" : theme.ink
                            font: navButton.font
                            leftPadding: 10
                            elide: Text.ElideRight
                            verticalAlignment: Text.AlignVCenter
                        }
                        onClicked: window.currentPage = index
                    }
                }
                Item { Layout.fillHeight: true }
                Label {
                    text: qsTr("Wersja %1").arg(window.controller.version)
                    color: theme.secondaryInk
                }
                Switch {
                    id: themeSwitch
                    objectName: "themeSwitch"
                    text: qsTr("Ciemny motyw")
                    Layout.fillWidth: true
                    Layout.minimumHeight: 36
                }
            }
        }

        ScrollView {
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            Pane {
                width: scroll.availableWidth
                padding: 26
                background: null
                contentItem: ColumnLayout {
                    spacing: 18

                    ColumnLayout {
                        spacing: 4
                        Label {
                            text: window.sections[window.currentPage]
                            color: theme.ink
                            font.pixelSize: 31
                            font.bold: true
                            Accessible.role: Accessible.Heading
                        }
                        Label {
                            objectName: "dashboardClock"
                            visible: window.currentPage === 0
                            text: window.currentTime.toLocaleString(
                                Qt.locale("pl_PL"), "dddd, d MMMM yyyy · HH:mm:ss")
                            color: theme.secondaryInk
                            font.pixelSize: 15
                        }
                    }

                    StatusCard {
                        objectName: "safetyStatusCard"
                        heading: qsTr("Stan aplikacji")
                        value: !window.controller.storageAvailable ? qsTr("Błąd danych bezpieczeństwa")
                               : window.controller.stopSaved ? qsTr("Blokada awaryjna aktywna")
                               : window.controller.recoveryRequired ? qsTr("Wymagana kontrola po restarcie")
                               : qsTr("Automatyzacja wyłączona")
                        valueColor: window.controller.stopActive ? theme.danger : theme.ink
                        detail: !window.controller.storageAvailable
                                ? qsTr("Aplikacja pozostaje wyciszona. Zgłoś błąd osobie odpowiedzialnej za konfigurację.")
                                : window.controller.stopSaved
                                  ? qsTr("Blokada została zapisana i pozostanie aktywna po ponownym uruchomieniu.")
                                  : window.controller.recoveryRequired
                                    ? qsTr("Sprawdź ustawienia po nieoczekiwanym zamknięciu programu lub przywróceniu kopii.")
                                  : qsTr("Wersja rozwojowa działa bez odtwarzania dźwięku.")
                    }

                    RowLayout {
                        visible: window.currentPage === 0
                        spacing: 16
                        uniformCellSizes: true
                        StatusCard {
                            heading: qsTr("Odtwarzanie")
                            value: window.controller.scheduleReason === "output_stop_failed"
                                   ? qsTr("Stan dźwięku nieznany") : qsTr("Cisza")
                            valueColor: window.controller.scheduleReason === "output_stop_failed"
                                        ? theme.danger : theme.ink
                            detail: window.silenceDetails[window.controller.scheduleReason]
                                    || qsTr("Emisja muzyki jest w przygotowaniu.")
                        }
                        StatusCard {
                            heading: qsTr("Dane lokalne")
                            value: window.controller.storageAvailable ? qsTr("Dostępne") : qsTr("Błąd")
                            valueColor: window.controller.storageAvailable ? theme.good : theme.danger
                            detail: qsTr("Ustawienia są przechowywane na tym komputerze.")
                        }
                    }

                    Label {
                        visible: window.currentPage > 0 && window.currentPage < 5
                                 && window.currentPage !== 3
                        text: window.unavailableMessages[window.currentPage]
                        color: theme.secondaryInk
                        wrapMode: Text.Wrap
                        Layout.fillWidth: true
                    }

                    ColumnLayout {
                        visible: window.currentPage === 3 && !!window.audioOutput
                        Layout.fillWidth: true
                        spacing: 12

                        Label {
                            text: qsTr("Wyjście dźwięku")
                            color: theme.ink
                            font.bold: true
                            font.pixelSize: 18
                        }
                        ComboBox {
                            id: outputPicker
                            objectName: "audioOutputPicker"
                            Layout.fillWidth: true
                            Layout.maximumWidth: 620
                            Layout.minimumHeight: 40
                            enabled: count > 0
                            model: window.audioOutput ? window.audioOutput.devices : []
                            textRole: "description"
                            valueRole: "identifier"
                            currentIndex: window.audioOutput ? window.audioOutput.selectedIndex : -1
                            displayText: currentIndex < 0 ? qsTr("Wybierz wyjście") : currentText
                            Accessible.name: qsTr("Wyjście dźwięku")
                            palette.button: theme.surface
                            palette.base: theme.surface
                            palette.window: theme.surface
                            palette.mid: theme.border
                            palette.dark: theme.secondaryInk
                            palette.highlightedText: "#FFFFFF"
                            onActivated: function(index) {
                                window.audioOutput.selectDevice(outputPicker.valueAt(index))
                            }
                        }
                        Label {
                            objectName: "audioOutputStatus"
                            text: outputPicker.count === 0 && window.audioOutput?.state === "unselected"
                                  ? qsTr("System nie zgłasza żadnego wyjścia dźwięku.")
                                  : window.outputStatusText[window.audioOutput?.state] || ""
                            color: window.audioOutput?.state === "ready" ? theme.good
                                   : window.audioOutput?.state === "unselected"
                                     ? theme.secondaryInk : theme.danger
                            wrapMode: Text.Wrap
                            Layout.fillWidth: true
                        }
                    }

                    ColumnLayout {
                        visible: window.currentPage === 5 && !!window.recovery
                        Layout.fillWidth: true
                        spacing: 12

                        Label {
                            text: qsTr("Kopia konfiguracji")
                            font.bold: true
                            font.pixelSize: 18
                        }
                        RowLayout {
                            spacing: 12
                            RecoveryButton {
                                objectName: "backupConfigurationButton"
                                text: qsTr("Utwórz kopię")
                                primaryAction: true
                                enabled: !!window.recovery && !window.recovery.busy
                                onClicked: window.recovery.chooseBackupFolder()
                            }
                            RecoveryButton {
                                objectName: "chooseRestoreButton"
                                text: qsTr("Przywróć z kopii")
                                enabled: !!window.recovery && !window.recovery.busy
                                onClicked: window.recovery.chooseRestoreFile()
                            }
                        }
                        Label {
                            visible: text.length > 0
                            text: window.recovery ? window.recovery.message : ""
                            color: window.recovery && window.recovery.failed ? theme.danger : theme.ink
                            textFormat: Text.PlainText
                            wrapMode: Text.WrapAnywhere
                            Layout.fillWidth: true
                        }
                        ColumnLayout {
                            visible: !!window.recovery && window.recovery.selectedCopy.length > 0
                            Layout.fillWidth: true
                            spacing: 8
                            Label {
                                text: window.recovery ? window.recovery.selectedCopy : ""
                                textFormat: Text.PlainText
                                wrapMode: Text.WrapAnywhere
                                Layout.fillWidth: true
                            }
                            Label {
                                text: qsTr("Przywracanie zastąpi bieżącą konfigurację i zamknie ZAP Radio. Po ponownym uruchomieniu automatyzacja pozostanie wyłączona.")
                                wrapMode: Text.Wrap
                                Layout.fillWidth: true
                            }
                            RowLayout {
                                RecoveryButton {
                                    objectName: "cancelRestoreButton"
                                    text: qsTr("Anuluj")
                                    onClicked: window.recovery.cancelRestore()
                                }
                                RecoveryButton {
                                    objectName: "confirmRestoreButton"
                                    text: qsTr("Przywróć i zamknij")
                                    primaryAction: true
                                    enabled: !!window.recovery && !window.recovery.busy
                                    onClicked: window.recovery.confirmRestore()
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

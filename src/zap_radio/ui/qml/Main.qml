pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: window
    required property var controller
    required property var recovery
    property var desktop: null
    required property url schoolLogo
    property int currentPage: 0
    property bool setupOpen: !!controller.commissioning && !controller.commissioning.previouslyEnabled
    property date currentTime: new Date()
    readonly property var calendar: controller.dashboard?.data ?? ({})
    readonly property var track: controller.library?.nowPlaying ?? ({})
    readonly property var master: controller.master
    readonly property bool activeScheduled: !controller.stopActive && calendar.activeMode === "scheduled"
        && calendar.activeMs > 0 && track.generation === calendar.generation && track.mode === "playing"
    readonly property bool onAir: activeScheduled && !(master?.muted ?? false)
        && (master?.percent ?? 100) > 0 && (track.effectiveGain ?? 0) > 0
    readonly property string broadcastState: !controller.storageAvailable ? qsTr("BŁĄD DANYCH")
        : controller.stopSaved ? qsTr("STOP AKTYWNY")
        : controller.recoveryRequired ? qsTr("KONTROLA PO RESTARCIE")
        : controller.stopActive ? qsTr("BLOKADA")
        : operatorMode[operatorAudio?.mode]
          || (track.mode === "paused" ? qsTr("WSTRZYMANO")
              : track.mode === "stalled" ? qsTr("BRAK POSTĘPU")
              : track.mode === "loading" ? qsTr("PRZYGOTOWANIE")
              : activeScheduled
                ? (master?.muted ? qsTr("EMISJA · MUTE")
                    : onAir ? qsTr("NA ANTENIE") : qsTr("EMISJA · CISZA"))
                : controller.scheduleReason === "output_stop_failed"
                    || controller.scheduleReason === "output_unavailable" ? qsTr("BŁĄD WYJŚCIA")
                : controller.automationAllowed ? qsTr("CZUWANIE") : qsTr("AUTO WYŁĄCZONA"))
    readonly property var audioOutput: window.controller.audioOutput
    readonly property var operatorAudio: window.controller.operatorAudio
    readonly property var library: window.controller.library
    readonly property Theme appTheme: theme
    readonly property var operatorMode: ({
        "manual": qsTr("Próba ręczna"),
        "calibration": qsTr("Kalibracja")
    })
    readonly property var operatorMessages: ({
        "unavailable": qsTr("Nie udało się uruchomić próby. Sprawdź blokadę i wyjście dźwięku."),
        "interrupted": qsTr("Próba została przerwana. Sprawdź wyjście dźwięku."),
        "cancelled": qsTr("Próba zakończona przez operatora."),
        "finished": qsTr("Próba ręczna zakończona."),
        "needs_calibration": qsTr("Zapisz limit kalibracji, aby uruchomić próbę ręczną."),
        "confirm_limit": qsTr("Próba zakończona. Jeśli poziom był odpowiedni, zapisz limit."),
        "limit_saved": qsTr("Zapisano limit dla wybranego wyjścia."),
        "storage_error": qsTr("Nie można odczytać lub zapisać limitu głośności.")
    })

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
    minimumHeight: 440
    visible: true
    title: "ZAP Radio"
    color: theme.background
    font.family: "Segoe UI"
    palette.window: theme.surface
    palette.base: theme.surface
    palette.button: theme.surface
    palette.windowText: theme.ink
    palette.text: theme.ink
    palette.buttonText: theme.ink
    palette.placeholderText: theme.secondaryInk
    palette.mid: theme.border
    palette.dark: theme.secondaryInk
    palette.highlight: theme.primary
    palette.highlightedText: "white"

    onCurrentPageChanged: if (scroll.viewport) scroll.viewport.contentY = 0
    onActiveFocusItemChanged: Qt.callLater(scroll.revealFocus)
    onClosing: function(event) {
        if (window.desktop?.trayAvailable && !window.desktop.exiting) {
            event.accepted = false
            closeChoice.open()
        }
    }

    Theme { id: theme; dark: themeSwitch.checked }

    Timer {
        interval: 1000
        running: window.visible && !window.controller.dashboard
        repeat: true
        onTriggered: window.currentTime = new Date()
    }

    Shortcut {
        sequence: "Ctrl+Shift+S"
        context: Qt.ApplicationShortcut
        onActivated: window.controller.requestStop()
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

    component StudioPanel: Frame {
        padding: 14
        background: Rectangle { radius: 8; color: theme.surface; border.color: theme.border }
    }

    component ShellButton: ActionButton { theme: window.appTheme }

    Dialog {
        id: closeChoice
        objectName: "closeChoice"
        anchors.centerIn: Overlay.overlay
        width: Math.min(440, window.width - 32)
        modal: false
        title: qsTr("Zamknąć okno ZAP Radio?")
        contentItem: ColumnLayout {
            spacing: 12
            Label {
                text: qsTr("Po ukryciu w zasobniku harmonogram nadal działa.")
                color: theme.ink
            }
            ShellButton {
                objectName: "keepRunningButton"
                text: qsTr("Ukryj okno w zasobniku")
                primaryAction: true
                onClicked: {
                    closeChoice.close()
                    window.desktop.hideWindow()
                }
            }
            ShellButton {
                objectName: "exitFromCloseButton"
                text: qsTr("Zakończ ZAP Radio i zatrzymaj dźwięk")
                onClicked: {
                    closeChoice.close()
                    window.desktop.requestExit()
                }
            }
            ShellButton { text: qsTr("Anuluj"); onClicked: closeChoice.close() }
        }
    }

    header: Rectangle {
        id: appHeader
        height: 78
        color: theme.rail
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: theme.border }

        RowLayout {
            anchors.left: parent.left
            anchors.right: stopButton.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.leftMargin: 24
            anchors.rightMargin: 16
            spacing: 16

            Image {
                id: headerLogo
                source: window.schoolLogo
                visible: status === Image.Ready
                fillMode: Image.PreserveAspectFit
                Layout.fillWidth: false
                Layout.preferredWidth: window.width < 1000 ? 70 : 104
                Layout.preferredHeight: 60
                Accessible.name: qsTr("Logo Zespołu Szkół Technicznych")
            }
            ColumnLayout {
                Layout.fillWidth: false
                spacing: 3
                Label { text: "ZAP Radio"; color: theme.ink; font.pixelSize: 26; font.bold: true }
                Label { text: qsTr("Muzyka we właściwym czasie."); color: theme.secondaryInk }
            }
            Item { Layout.fillWidth: true }
            Item {
                id: normalizationPanel
                readonly property bool active: window.library?.normalizationActive ?? false
                readonly property bool showProgress: active || (window.currentPage === 2
                    && (window.library?.normalizationTotal ?? 0) > 0)
                Layout.fillWidth: false
                visible: showProgress
                Layout.preferredWidth: window.width < 1000 ? 96 : 170
                Layout.minimumWidth: 0
                Layout.preferredHeight: showProgress ? progressColumn.implicitHeight
                                                     : themeSwitch.implicitHeight

                ColumnLayout {
                    id: progressColumn
                    anchors.fill: parent
                    visible: normalizationPanel.showProgress
                    spacing: 3
                    Label {
                        objectName: "normalizationHeadline"
                        Layout.fillWidth: true
                        color: theme.ink
                        elide: Text.ElideRight
                        text: (normalizationPanel.active ? qsTr("Normalizacja %1 z %2")
                              : qsTr("Zakończono %1 z %2 zadań"))
                              .arg(window.library?.normalizationCompleted ?? 0)
                              .arg(window.library?.normalizationTotal ?? 0)
                    }
                    ProgressBar {
                        objectName: "normalizationProgress"
                        Layout.fillWidth: true
                        Accessible.name: qsTr("Postęp normalizacji")
                        from: 0
                        to: Math.max(1, window.library?.normalizationTotal ?? 0)
                        value: window.library?.normalizationCompleted ?? 0
                        indeterminate: normalizationPanel.active && to === 1
                                       && !!window.library?.normalizationTitle
                        palette.mid: "#405873"
                        palette.highlight: "#9CE8BB"
                    }
                    Label {
                        Layout.fillWidth: true
                        color: theme.secondaryInk
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                        visible: normalizationPanel.active
                        text: window.library?.normalizationTitle || qsTr("Oczekiwanie na kolejny utwór")
                    }
                }
            }
            Label {
                text: window.broadcastState
                color: window.controller.stopActive ? theme.danger
                     : window.onAir ? theme.good : theme.secondaryInk
                font.bold: true
                elide: Text.ElideRight
                Layout.minimumWidth: 0
                Layout.maximumWidth: 235
                leftPadding: 10
                rightPadding: 10
                topPadding: 7
                bottomPadding: 7
                background: Rectangle { radius: 6; color: theme.surface; border.color: theme.border }
            }
            ColumnLayout {
                spacing: 0
                Label {
                    text: window.calendar.time || "—:—:—"
                    font.family: "Consolas"
                    font.pixelSize: 23
                    font.bold: true
                    color: theme.number
                }
                Label {
                    text: qsTr("Warszawa %1").arg(window.calendar.zone || "")
                    color: theme.secondaryInk
                    font.pixelSize: 12
                }
            }
        }
        Button {
            id: stopButton
            objectName: "emergencyStopButton"
            anchors.right: appHeader.right
            anchors.rightMargin: 24
            anchors.verticalCenter: appHeader.verticalCenter
            width: 158
            height: 46
            text: qsTr("STOP awaryjny")
            Accessible.description: qsTr("Zatrzymuje emisję i zapisuje blokadę. Skrót Ctrl+Shift+S.")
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

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            objectName: "navigationSidebar"
            Layout.preferredWidth: window.width < 1000 ? 188 : 216
            Layout.fillHeight: true
            color: theme.rail

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: window.height < 630 ? 10 : 16
                spacing: window.height < 630 ? 4 : 8

                Repeater {
                    model: window.sections
                    delegate: Button {
                        id: navButton
                        required property int index
                        required property string modelData
                        text: modelData
                        objectName: "navigation" + index
                        Accessible.description: highlighted ? qsTr("Bieżący ekran") : ""
                        highlighted: window.currentPage === index
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        Layout.preferredHeight: window.height < 630 ? 36 : 44
                        background: Rectangle {
                            radius: 6
                            color: navButton.highlighted ? theme.primary
                                   : navButton.hovered ? theme.surface : theme.rail
                            border.width: navButton.visualFocus ? 2 : navButton.highlighted ? 1 : 0
                            border.color: navButton.visualFocus ? theme.ink : theme.accent
                        }
                        contentItem: RowLayout {
                            spacing: 7
                            StudioIcon {
                                shape: navButton.index
                                ink: navButton.highlighted ? "white" : theme.accent
                                Layout.preferredWidth: 17
                                Layout.preferredHeight: 17
                            }
                            Label {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                text: navButton.text
                                color: navButton.highlighted ? "white" : theme.ink
                                font.pixelSize: 14
                                wrapMode: Text.Wrap
                                verticalAlignment: Text.AlignVCenter
                            }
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
                    font.pixelSize: window.height < 630 ? 13 : 15
                    checked: true
                    Layout.fillWidth: true
                    Layout.minimumHeight: 36
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0
            ScrollView {
                id: scroll
                readonly property Flickable viewport: contentItem as Flickable
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                function revealFocus() {
                    if (!viewport)
                        return
                    const focused = window.activeFocusItem
                    let ancestor = focused
                    while (ancestor && ancestor !== viewport.contentItem)
                        ancestor = ancestor.parent
                    if (!ancestor || !focused)
                        return
                    const y = focused.mapToItem(viewport.contentItem, 0, 0).y
                    if (y < viewport.contentY)
                        viewport.contentY = Math.max(0, y - 10)
                    else if (y + focused.height > viewport.contentY + viewport.height)
                        viewport.contentY = Math.min(Math.max(0, viewport.contentHeight - viewport.height),
                            y + focused.height - viewport.height + 10)
                }

                Pane {
                    width: scroll.availableWidth
                    padding: window.width < 1000 ? 14 : 22
                    background: null
                    contentItem: ColumnLayout {
                        spacing: 18

                        RowLayout {
                            Layout.fillWidth: true
                            StudioIcon {
                                shape: window.currentPage
                                ink: theme.accent
                                Layout.preferredWidth: 25
                                Layout.preferredHeight: 25
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 4
                                Label {
                                    text: window.currentPage === 0 ? qsTr("Pulpit emisyjny") : window.sections[window.currentPage]
                                    color: theme.ink
                                    font.pixelSize: 31
                                    font.bold: true
                                    Accessible.role: Accessible.Heading
                                }
                                Label {
                                    objectName: "dashboardClock"
                                    visible: window.currentPage === 0 && !window.controller.dashboard
                                    text: window.controller.dashboard
                                        ? (window.controller.dashboard.data.date
                                            ? qsTr("%1 · %2 (Warszawa)")
                                                .arg(Qt.formatDate(window.controller.dashboard.data.date, "dd.MM.yyyy"))
                                                .arg(window.controller.dashboard.data.time)
                                            : qsTr("Czas niedostępny"))
                                        : window.currentTime.toLocaleString(
                                            Qt.locale("pl_PL"), "dddd, d MMMM yyyy · HH:mm:ss")
                                    color: theme.secondaryInk
                                    font.pixelSize: 15
                                }
                            }
                            ShellButton {
                                visible: window.currentPage === 0 && !!window.controller.commissioning
                                         && window.controller.automationAllowed
                                text: qsTr("Wstrzymaj automatyzację")
                                onClicked: window.controller.commissioning.pause()
                            }
                        }

                        StatusCard {
                            objectName: "safetyStatusCard"
                            visible: window.controller.stopActive
                            heading: qsTr("Stan aplikacji")
                            value: !window.controller.storageAvailable ? qsTr("Błąd danych bezpieczeństwa")
                                   : window.controller.stopSaved ? qsTr("Blokada awaryjna aktywna")
                                   : window.controller.recoveryRequired ? qsTr("Wymagana kontrola po restarcie")
                                   : window.controller.automationAllowed ? qsTr("Automatyzacja włączona")
                                   : window.controller.commissioning?.checks.ready ? qsTr("Automatyzacja wstrzymana")
                                   : qsTr("Automatyzacja wyłączona")
                            valueColor: window.controller.stopActive ? theme.danger : theme.ink
                            detail: !window.controller.storageAvailable
                                    ? qsTr("Aplikacja pozostaje wyciszona. Zgłoś błąd osobie odpowiedzialnej za konfigurację.")
                                    : window.controller.stopSaved
                                      ? qsTr("Blokada została zapisana i pozostanie aktywna po ponownym uruchomieniu.")
                                      : window.controller.recoveryRequired
                                        ? qsTr("Sprawdź ustawienia po nieoczekiwanym zamknięciu programu lub przywróceniu kopii.")
                                      : window.controller.automationAllowed
                                        ? qsTr("Emisja przebiega według zapisanego planu.")
                                        : qsTr("Próby dźwięku są dostępne w ustawieniach dźwięku.")
                        }

                        ShellButton {
                            objectName: "releaseStopButton"
                            visible: window.controller.canReleaseStop
                            enabled: visible
                            text: qsTr("Zwolnij blokadę")
                            Accessible.description: qsTr("Pozwala na uruchomienie prób dźwięku")
                            onClicked: window.controller.releaseStop()
                        }

                        ShellButton {
                            visible: !!window.controller.commissioning && !window.controller.automationAllowed
                                && ((window.currentPage === 0 && !window.setupOpen)
                                    || (window.currentPage !== 0 && window.setupOpen))
                            text: window.currentPage === 0 ? qsTr("Uruchomienie automatyzacji")
                                  : qsTr("Wróć do uruchomienia automatyzacji")
                            onClicked: {
                                window.setupOpen = true
                                window.currentPage = 0
                            }
                        }

                        Dashboard {
                            visible: window.currentPage === 0
                            Layout.fillWidth: true
                            controller: window.controller
                            theme: window.appTheme
                            reasonLabels: window.silenceDetails
                            outputLabels: window.outputStatusText
                            modeLabels: window.operatorMode
                            broadcastState: window.broadcastState
                            compact: window.height < 630
                            showSetup: window.setupOpen && !window.controller.automationAllowed
                            setupPanel: CommissioningWizard {
                                controller: window.controller
                                desktop: window.desktop
                                theme: window.appTheme
                                onOpenPage: function(page) { window.currentPage = page }
                                onCollapse: window.setupOpen = false
                            }
                        }

                        ScheduleEditor {
                            visible: window.currentPage === 1 && !!window.controller.schedule
                            Layout.fillWidth: true
                            schedule: window.controller.schedule
                            library: window.library
                            theme: window.appTheme
                            today: window.controller.dashboard?.data.date ?? ""
                        }

                        MusicLibrary {
                            visible: window.currentPage === 2 && !!window.library
                            Layout.fillWidth: true
                            library: window.library
                            theme: window.appTheme
                        }

                        EmissionHistory {
                            visible: window.currentPage === 4 && !!window.library
                            Layout.fillWidth: true
                            library: window.library
                            theme: window.appTheme
                        }

                        RowLayout {
                            visible: window.currentPage === 3 && !!window.audioOutput
                            Layout.fillWidth: true
                            spacing: 14
                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.alignment: Qt.AlignTop
                                spacing: 12
                                StudioPanel {
                                    Layout.fillWidth: true
                                    contentItem: ColumnLayout {
                                        spacing: 8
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
                                }
                                StudioPanel {
                                    readonly property bool testActive: !!window.operatorAudio?.mode
                                    readonly property bool canStart: window.audioOutput?.state === "ready"
                                        && !window.controller.stopActive && !testActive
                                        && !(window.master?.muted ?? false) && !(window.master?.failed ?? false)
                                    id: soundChecks
                                    visible: !!window.operatorAudio
                                    Layout.fillWidth: true
                                    contentItem: ColumnLayout {
                                        spacing: 10

                                        Label {
                                            text: qsTr("Kalibracja głośności")
                                            color: theme.ink
                                            font.bold: true
                                            font.pixelSize: 18
                                        }
                                        Label {
                                            text: (window.operatorAudio?.calibratedPercent ?? 0) > 0
                                                  ? qsTr("Zapisany limit wyjścia: %1%").arg(window.operatorAudio.calibratedPercent)
                                                  : qsTr("Brak zapisanego limitu dla tego wyjścia.")
                                            color: theme.secondaryInk
                                            wrapMode: Text.Wrap
                                            Layout.fillWidth: true
                                        }
                                        Label {
                                            text: qsTr("Ustaw poziom próbny, odsłuchaj krótki sygnał i zapisz odpowiedni limit.")
                                            color: theme.secondaryInk
                                            wrapMode: Text.Wrap
                                            Layout.fillWidth: true
                                        }
                                        Flow {
                                            Layout.fillWidth: true
                                            spacing: 8
                                            SpinBox {
                                                id: testPercent
                                                objectName: "testPercent"
                                                enabled: soundChecks.canStart
                                                from: 1
                                                to: window.operatorAudio?.maximumTestPercent ?? 10
                                                value: 3
                                                Accessible.name: qsTr("Poziom próbny w procentach")
                                                palette.button: theme.surface
                                                palette.base: theme.surface
                                                palette.mid: theme.border
                                                textFromValue: function(value, locale) { return Number(value).toLocaleString(locale, "f", 0) + "%" }
                                            }
                                            ShellButton {
                                                objectName: "startCalibrationButton"
                                                enabled: soundChecks.canStart
                                                primaryAction: true
                                                text: qsTr("Odtwórz sygnał (5 s)")
                                                onClicked: window.operatorAudio.startCalibration(testPercent.value)
                                            }
                                            ShellButton {
                                                objectName: "saveCalibrationButton"
                                                enabled: soundChecks.canStart
                                                    && window.operatorAudio?.testedPercent === testPercent.value
                                                text: qsTr("Zapisz limit")
                                                onClicked: window.operatorAudio.saveCalibration(testPercent.value)
                                            }
                                        }
                                        Flow {
                                            Layout.fillWidth: true
                                            spacing: 8
                                            ShellButton {
                                                objectName: "startManualButton"
                                                enabled: soundChecks.canStart && (window.operatorAudio?.calibratedPercent ?? 0) > 0
                                                text: qsTr("Próba ręczna (10 s)")
                                                onClicked: window.operatorAudio.startManual()
                                            }
                                            ShellButton {
                                                objectName: "cancelAudioCheckButton"
                                                enabled: soundChecks.testActive
                                                text: qsTr("Zakończ próbę")
                                                onClicked: window.operatorAudio.cancel()
                                            }
                                        }
                                        Label {
                                            objectName: "operatorAudioStatus"
                                            visible: text.length > 0
                                            text: soundChecks.testActive
                                                  ? qsTr("%1 · %2 s").arg(window.operatorMode[window.operatorAudio.mode])
                                                        .arg(window.operatorAudio.remainingSeconds)
                                                  : window.operatorMessages[window.operatorAudio?.message] || ""
                                            color: theme.ink
                                            wrapMode: Text.Wrap
                                            Layout.fillWidth: true
                                        }
                                    }
                                }
                                Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    color: theme.secondaryInk
                                    text: qsTr("Limit i MASTER dotyczą tylko ZAP Radio. Głośność Windows i poziom nagłośnienia ustaw osobno. Próby używają własnego limitu; przed próbą wyłącz MUTE.")
                                }
                            }
                            MasterFader {
                                visible: !!window.master
                                controller: window.controller
                                theme: window.appTheme
                                compact: window.height < 630
                                Layout.preferredWidth: window.width < 1000 ? 206 : 260
                                Layout.alignment: Qt.AlignTop
                            }
                        }

                        GridLayout {
                            visible: window.currentPage === 5
                            Layout.fillWidth: true
                            columns: width >= 820 ? 2 : 1
                            columnSpacing: 12
                            rowSpacing: 12
                            uniformCellWidths: true

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.alignment: Qt.AlignTop
                                StudioPanel {
                                    visible: !!window.recovery
                                    Layout.fillWidth: true
                                    contentItem: ColumnLayout {
                                        spacing: 12

                                        Label {
                                            text: qsTr("Kopia konfiguracji")
                                            font.bold: true
                                            font.pixelSize: 18
                                        }
                                        RowLayout {
                                            spacing: 12
                                            ShellButton {
                                                objectName: "backupConfigurationButton"
                                                text: qsTr("Utwórz kopię")
                                                primaryAction: true
                                                enabled: !!window.recovery && !window.recovery.busy
                                                onClicked: window.recovery.chooseBackupFolder()
                                            }
                                            ShellButton {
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
                                                ShellButton {
                                                    objectName: "cancelRestoreButton"
                                                    text: qsTr("Anuluj")
                                                    onClicked: window.recovery.cancelRestore()
                                                }
                                                ShellButton {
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

                                StudioPanel {
                                    visible: !!window.desktop
                                    Layout.fillWidth: true
                                    contentItem: ColumnLayout {
                                        spacing: 10
                                        Label {
                                            text: qsTr("Uruchamianie i diagnostyka")
                                            color: theme.ink
                                            font.bold: true
                                            font.pixelSize: 18
                                        }
                                        StartupSetting {
                                            Layout.fillWidth: true
                                            desktop: window.desktop
                                            theme: window.appTheme
                                        }
                                        Flow {
                                            Layout.fillWidth: true
                                            spacing: 6
                                            ShellButton {
                                                visible: window.desktop?.trayAvailable ?? false
                                                text: qsTr("Ukryj w zasobniku")
                                                onClicked: window.desktop.hideWindow()
                                            }
                                            ShellButton {
                                                text: qsTr("Otwórz folder dziennika")
                                                enabled: window.desktop?.diagnosticsAvailable ?? false
                                                onClicked: window.desktop.openDiagnostics()
                                            }
                                            ShellButton {
                                                text: qsTr("Zakończ ZAP Radio")
                                                onClicked: window.desktop.requestExit()
                                            }
                                        }
                                        Label {
                                            visible: !(window.desktop?.diagnosticsAvailable ?? false)
                                                     || window.desktop?.message === "diagnostics_error"
                                            Layout.fillWidth: true
                                            wrapMode: Text.Wrap
                                            color: theme.danger
                                            text: qsTr("Dziennik aplikacji jest niedostępny.")
                                        }
                                    }
                                }

                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.alignment: Qt.AlignTop
                                StudioPanel {
                                    Layout.fillWidth: true
                                    contentItem: ColumnLayout {
                                        spacing: 8
                                        Label {
                                            text: qsTr("Preferencje aplikacji")
                                            color: theme.ink
                                            font.bold: true
                                            font.pixelSize: 18
                                        }
                                        Switch {
                                            id: advancedSettings
                                            visible: !!window.library
                                            text: qsTr("Ustawienia zaawansowane")
                                        }

                                    }
                                }
                                StudioPanel {
                                    visible: advancedSettings.visible && advancedSettings.checked
                                    Layout.fillWidth: true
                                    contentItem: ColumnLayout {
                                        Label {
                                            text: qsTr("Normalizacja głośności")
                                            color: theme.ink
                                            font.bold: true
                                            font.pixelSize: 18
                                        }
                                        Label {
                                            text: qsTr("Zapisane ustawienia: %1 LUFS, maks. %2 dBTP.")
                                                  .arg(window.library?.targetLufs ?? -18)
                                                  .arg(window.library?.maximumDbtp ?? -2)
                                            color: theme.secondaryInk
                                            wrapMode: Text.Wrap
                                            Layout.fillWidth: true
                                        }
                                        Flow {
                                            Layout.fillWidth: true
                                            spacing: 8
                                            SpinBox {
                                                id: loudnessTarget
                                                objectName: "loudnessTarget"
                                                from: -30
                                                to: -12
                                                value: window.library?.targetLufs ?? -18
                                                Accessible.name: qsTr("Docelowa głośność w LUFS")
                                                textFromValue: function(value, locale) { return Number(value).toLocaleString(locale, "f", 0) + " LUFS" }
                                                implicitWidth: 126
                                            }
                                            SpinBox {
                                                id: truePeakLimit
                                                objectName: "truePeakLimit"
                                                from: -9
                                                to: -1
                                                value: window.library?.maximumDbtp ?? -2
                                                Accessible.name: qsTr("Maksymalny poziom szczytowy w dBTP")
                                                textFromValue: function(value, locale) { return Number(value).toLocaleString(locale, "f", 0) + " dBTP" }
                                                implicitWidth: 126
                                            }
                                            ShellButton {
                                                text: qsTr("Zapisz ustawienia normalizacji")
                                                enabled: loudnessTarget.value !== window.library?.targetLufs
                                                         || truePeakLimit.value !== window.library?.maximumDbtp
                                                onClicked: window.library.setNormalization(loudnessTarget.value,
                                                                                          truePeakLimit.value)
                                            }
                                        }
                                        Label {
                                            Layout.fillWidth: true
                                            wrapMode: Text.Wrap
                                            text: window.library?.status === "storage_error"
                                                  ? qsTr("Nie można zapisać ustawień normalizacji.")
                                                  : window.library?.status === "queue_full"
                                                    ? qsTr("Kolejka jest pełna. Spróbuj ponownie za chwilę.") : ""
                                            visible: text.length > 0
                                            color: theme.danger
                                        }
                                    }
                                }

                            }
                        }
                    }
                }
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.margins: 12
                implicitHeight: 34
                radius: 6
                color: theme.surface
                border.color: theme.border

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 12
                    spacing: 14
                    Repeater {
                        model: [
                            window.audioOutput?.state === "ready" ? qsTr("Wyjście dostępne") : qsTr("Wyjście niedostępne"),
                            window.library ? qsTr("Gotowe utwory %1/%2").arg(window.library.readyCount).arg(window.library.trackCount) : qsTr("Stan biblioteki nieznany"),
                            window.controller.automationAllowed ? qsTr("Automatyzacja włączona") : qsTr("Automatyzacja wyłączona"),
                            window.library ? qsTr("%1 LUFS · maks. %2 dBTP").arg(window.library.targetLufs).arg(window.library.maximumDbtp) : qsTr("Brak ustawień normalizacji")
                        ]
                        delegate: Label {
                            required property string modelData
                            text: modelData
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            elide: Text.ElideRight
                            color: theme.secondaryInk
                            font.pixelSize: 12
                        }
                    }
                }
            }
        }
    }
}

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
    property bool offerTutorial: false
    property int currentPage: 0
    property bool setupOpen: false
    property date currentTime: new Date()
    readonly property var calendar: controller.dashboard?.data ?? ({})
    readonly property var track: controller.library?.nowPlaying ?? ({})
    readonly property var master: controller.master
    readonly property bool compact: width < 1000 || height < 630
    readonly property int sidebarWidth: width < 1000 ? 188 : width < 1500 ? 206 : 224
    readonly property int gutter: width < 1000 ? 14 : 22
    readonly property string autoLabel: controller.automationAllowed
        ? qsTr("Automatyzacja włączona") : qsTr("Automatyzacja wyłączona")
    readonly property string outputName: audioOutput?.selectedIndex >= 0
        ? audioOutput.devices[audioOutput.selectedIndex]?.description || "" : ""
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

    width: 1366
    height: 768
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

    Item {
        id: tutorialLayer
        parent: window.contentItem.parent
        anchors.fill: parent
        enabled: false
        z: 10
    }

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
        background: StudioSurface { theme: window.appTheme }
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
        background: StudioSurface { theme: window.appTheme }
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
        height: window.compact ? 76 : window.width >= 1500 ? 96 : 88
        gradient: Gradient {
            GradientStop { position: 0; color: theme.chrome }
            GradientStop { position: 1; color: theme.rail }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: theme.outline }

        RowLayout {
            anchors.left: parent.left
            anchors.right: stopButton.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.rightMargin: window.compact ? 10 : 20
            spacing: window.compact ? 9 : 18

            Item {
                Layout.preferredWidth: window.width < 1080 ? 100 : window.sidebarWidth
                Layout.fillHeight: true
                Image {
                    source: window.schoolLogo
                    anchors.centerIn: parent
                    visible: status === Image.Ready
                    fillMode: Image.PreserveAspectFit
                    width: Math.min(parent.width - 22, 126)
                    height: appHeader.height - 16
                    Accessible.name: qsTr("Logo Zespołu Szkół Technicznych")
                }
                Rectangle {
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    width: 1
                    height: parent.height * 0.60
                    color: theme.accent
                }
            }
            ColumnLayout {
                Layout.fillWidth: false
                spacing: 1
                Label {
                    text: "ZAP Radio"
                    color: theme.ink
                    font.pixelSize: window.compact ? 24 : 30
                    font.bold: true
                }
                Label {
                    text: qsTr("Muzyka we właściwym czasie.")
                    color: theme.secondaryInk
                    font.pixelSize: window.compact ? 12 : 14
                }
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
            Frame {
                id: broadcastPill
                readonly property color statusInk: window.controller.stopActive ? theme.danger
                    : window.onAir ? theme.good : window.activeScheduled ? theme.warning : theme.accent
                Layout.minimumWidth: 0
                Layout.preferredWidth: window.width >= 1500 && automationLabel.visible ? 342 : implicitWidth
                Layout.maximumWidth: window.compact ? 152 : 370
                leftPadding: 11
                rightPadding: 11
                topPadding: window.compact ? 6 : 8
                bottomPadding: topPadding
                background: StudioSurface {
                    theme: window.appTheme
                    radius: 22
                    inset: !window.onAir
                    border.color: broadcastPill.statusInk
                }
                contentItem: RowLayout {
                    spacing: 8
                    Rectangle {
                        Layout.preferredWidth: 7
                        Layout.preferredHeight: 7
                        radius: 4
                        color: broadcastPill.statusInk
                    }
                    Label {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        text: window.broadcastState
                        color: window.controller.stopActive || window.onAir
                            ? broadcastPill.statusInk : theme.ink
                        font.bold: true
                        font.pixelSize: window.compact ? 12 : 15
                        elide: Text.ElideRight
                        Accessible.name: window.broadcastState
                    }
                    Rectangle {
                        visible: automationLabel.visible
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: 14
                        color: broadcastPill.statusInk
                    }
                    Label {
                        id: automationLabel
                        visible: window.width >= 1320 && !normalizationPanel.visible
                            && window.controller.automationAllowed
                        text: window.autoLabel
                        color: theme.ink
                        font.pixelSize: window.width >= 1500 ? 14 : 12
                    }
                }
            }
            Rectangle {
                visible: window.width >= 1000
                Layout.preferredWidth: 1
                Layout.preferredHeight: 49
                color: theme.outline
            }
            RowLayout {
                spacing: 10
                StudioIcon {
                    visible: window.width >= 1140
                    shape: 13
                    ink: theme.accent
                    Layout.preferredWidth: window.width >= 1500 ? 35 : 29
                    Layout.preferredHeight: Layout.preferredWidth
                }
                ColumnLayout {
                    spacing: 0
                    Label {
                        text: qsTr("Warszawa %1").arg(window.calendar.zone ? "(" + window.calendar.zone + ")" : "")
                        color: theme.secondaryInk
                        font.pixelSize: 12
                    }
                    Label {
                        text: window.calendar.time || "—:—:—"
                        font.family: "Consolas"
                        font.pixelSize: window.compact ? 21 : window.width >= 1500 ? 30 : 26
                        font.bold: true
                        color: theme.ink
                    }
                    Label {
                        visible: !!window.calendar.date
                        text: window.calendar.date ? Qt.formatDate(window.calendar.date, "dd.MM.yyyy") : ""
                        color: theme.secondaryInk
                        font.pixelSize: 12
                    }
                }
            }
        }
        Button {
            id: stopButton
            objectName: "emergencyStopButton"
            anchors.right: appHeader.right
            anchors.rightMargin: 24
            anchors.verticalCenter: appHeader.verticalCenter
            width: window.compact ? 146 : window.width >= 1500 ? 206 : 176
            height: window.compact ? 43 : window.width >= 1500 ? 54 : 48
            text: qsTr("STOP awaryjny")
            Accessible.description: qsTr("Zatrzymuje emisję i zapisuje blokadę. Skrót Ctrl+Shift+S.")
            font.bold: true
            palette.button: theme.stopButton
            palette.buttonText: "white"
            palette.highlight: "white"
            contentItem: RowLayout {
                spacing: 9
                StudioIcon {
                    shape: 14
                    ink: "white"
                    Layout.preferredWidth: 22
                    Layout.preferredHeight: 22
                }
                Label {
                    text: stopButton.text
                    color: "white"
                    font: stopButton.font
                }
            }
            background: Rectangle {
                radius: 8
                border.width: stopButton.visualFocus ? 2 : 1
                border.color: stopButton.visualFocus ? "white" : "#E45662"
                gradient: Gradient {
                    GradientStop { position: 0; color: stopButton.down ? theme.stopShade : theme.stopButton }
                    GradientStop { position: 1; color: theme.stopShade }
                }
            }
            onClicked: window.controller.requestStop()
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            objectName: "navigationSidebar"
            Layout.preferredWidth: window.sidebarWidth
            Layout.fillHeight: true
            gradient: Gradient {
                GradientStop { position: 0; color: theme.rail }
                GradientStop { position: 0.63; color: theme.chrome }
                GradientStop { position: 1; color: theme.rail }
            }
            Rectangle {
                anchors.right: parent.right
                width: 1
                height: parent.height
                color: theme.separator
            }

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
                            color: navButton.hovered ? theme.panel : "transparent"
                            gradient: navButton.highlighted ? selectedNavigation : null
                            Gradient {
                                id: selectedNavigation
                                GradientStop { position: 0; color: theme.actionTop }
                                GradientStop { position: 1; color: theme.actionBottom }
                            }
                            border.width: navButton.visualFocus ? 2 : navButton.highlighted ? 1 : 0
                            border.color: navButton.visualFocus ? theme.ink : theme.accent
                        }
                        contentItem: RowLayout {
                            spacing: 11
                            StudioIcon {
                                shape: navButton.index
                                ink: navButton.highlighted ? "white" : theme.secondaryInk
                                Layout.preferredWidth: window.compact ? 18 : 21
                                Layout.preferredHeight: window.compact ? 18 : 21
                            }
                            Label {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                text: navButton.text
                                color: navButton.highlighted ? "white" : theme.ink
                                font.pixelSize: window.compact ? 13 : 14
                                font.bold: navButton.highlighted
                                wrapMode: Text.Wrap
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                        onClicked: window.currentPage = index
                    }
                }
                Item { Layout.fillHeight: true }
                ShellButton {
                    id: tutorialEntry
                    objectName: "openTutorialButton"
                    Layout.fillWidth: true
                    Layout.preferredHeight: window.compact ? 32 : 40
                    text: qsTr("Samouczek")
                    shape: 11
                    onClicked: tutorial.start()
                }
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
                    indicator: Rectangle {
                        implicitWidth: 38
                        implicitHeight: 18
                        x: themeSwitch.leftPadding
                        y: (themeSwitch.height - height) / 2
                        radius: 9
                        color: themeSwitch.checked ? theme.accent : theme.controlBottom
                        border.color: themeSwitch.visualFocus ? theme.ink : theme.outline
                        border.width: themeSwitch.visualFocus ? 2 : 1
                        Rectangle {
                            width: 14
                            height: 14
                            radius: 7
                            x: themeSwitch.checked ? parent.width - width - 2 : 2
                            y: 2
                            color: themeSwitch.checked ? theme.rail : theme.outline
                        }
                    }
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0
            ScrollView {
                id: scroll
                objectName: "mainPageScroll"
                readonly property Flickable viewport: contentItem as Flickable
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                background: Rectangle {
                    gradient: Gradient {
                        GradientStop { position: 0; color: theme.stage }
                        GradientStop { position: 0.48; color: theme.well }
                        GradientStop { position: 1; color: theme.background }
                    }
                }
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                function revealFocus() { revealItem(window.activeFocusItem) }

                function revealItem(item: Item): void {
                    if (!viewport || !item)
                        return
                    let ancestor = item
                    while (ancestor && ancestor !== viewport.contentItem)
                        ancestor = ancestor.parent
                    if (!ancestor)
                        return
                    const y = item.mapToItem(viewport.contentItem, 0, 0).y
                    if (y < viewport.contentY)
                        viewport.contentY = Math.max(0, y - 10)
                    else if (item.height >= viewport.height)
                        viewport.contentY = Math.max(0, y - 10)
                    else if (y + item.height + 5 > viewport.contentY + viewport.height)
                        viewport.contentY = Math.min(Math.max(0, viewport.contentHeight - viewport.height),
                            y + item.height - viewport.height + 10)
                }

                Pane {
                    width: scroll.availableWidth
                    padding: window.gutter
                    background: null
                    contentItem: ColumnLayout {
                        spacing: window.compact ? 12 : 16

                        RowLayout {
                            Layout.fillWidth: true
                            StudioIcon {
                                shape: [12, 1, 12, 12, 4, 5][window.currentPage]
                                ink: theme.accent
                                Layout.preferredWidth: window.compact ? 26 : 34
                                Layout.preferredHeight: window.compact ? 26 : 34
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 4
                                Label {
                                    id: pageHeading
                                    text: window.currentPage === 0 ? qsTr("Pulpit emisyjny") : window.sections[window.currentPage]
                                    color: theme.ink
                                    font.pixelSize: window.compact ? 27 : 33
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
                                id: pauseAutomation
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
                            id: releaseStop
                            objectName: "releaseStopButton"
                            visible: window.controller.canReleaseStop
                            enabled: visible
                            text: qsTr("Zwolnij blokadę")
                            Accessible.description: qsTr("Pozwala na uruchomienie prób dźwięku")
                            onClicked: window.controller.releaseStop()
                        }

                        ShellButton {
                            id: commissioningEntry
                            objectName: "openCommissioning"
                            visible: !!window.controller.commissioning && !window.controller.automationAllowed
                                && ((window.currentPage === 0 && !window.setupOpen)
                                    || (window.currentPage !== 0 && window.setupOpen))
                            text: window.currentPage === 0 ? qsTr("Automatyzacja")
                                  : qsTr("Wróć do automatyzacji")
                            onClicked: {
                                window.currentPage = 0
                                window.setupOpen = true
                            }
                        }

                        Loader {
                            id: commissioningPanel
                            Layout.fillWidth: true
                            active: window.setupOpen && !window.controller.automationAllowed
                            visible: active && window.currentPage === 0
                            sourceComponent: AutomationPanel {
                                controller: window.controller
                                theme: window.appTheme
                                onOpenPage: function(page) { window.currentPage = page }
                                onCollapse: {
                                    window.setupOpen = false
                                    commissioningEntry.forceActiveFocus(Qt.OtherFocusReason)
                                }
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
                            compact: window.compact
                        }

                        ScheduleEditor {
                            id: scheduleEditor
                            visible: window.currentPage === 1 && !!window.controller.schedule
                            Layout.fillWidth: true
                            schedule: window.controller.schedule
                            library: window.library
                            theme: window.appTheme
                            today: window.controller.dashboard?.data.date ?? ""
                        }

                        MusicLibrary {
                            id: musicLibrary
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
                                        StudioHeading {
                                            Layout.fillWidth: true
                                            theme: window.appTheme
                                            shape: 21
                                            title: qsTr("Wyjście dźwięku")
                                        }
                                        Label {
                                            Layout.fillWidth: true
                                            wrapMode: Text.Wrap
                                            color: theme.secondaryInk
                                            text: qsTr("Wybierz urządzenie, na które ZAP Radio ma wysyłać dźwięk.")
                                        }
                                        ComboBox {
                                            id: outputPicker
                                            objectName: "audioOutputPicker"
                                            Layout.fillWidth: true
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
                                            background: StudioSurface {
                                                theme: window.appTheme
                                                inset: true
                                                accented: outputPicker.activeFocus
                                            }
                                            onActivated: function(index) {
                                                window.audioOutput.selectDevice(outputPicker.valueAt(index))
                                            }
                                        }
                                        Label {
                                            id: outputStatus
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

                                        StudioHeading {
                                            Layout.fillWidth: true
                                            theme: window.appTheme
                                            shape: 22
                                            title: qsTr("Kalibracja wzmocnienia")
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
                                            id: calibrationInputs
                                            objectName: "calibrationControls"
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
                                                shape: 8
                                                enabled: soundChecks.canStart
                                                primaryAction: true
                                                text: qsTr("Odtwórz sygnał (5 s)")
                                                onClicked: window.operatorAudio.startCalibration(testPercent.value)
                                            }
                                            ShellButton {
                                                objectName: "saveCalibrationButton"
                                                shape: 16
                                                enabled: soundChecks.canStart
                                                    && window.operatorAudio?.testedPercent === testPercent.value
                                                text: qsTr("Zapisz limit")
                                                onClicked: window.operatorAudio.saveCalibration(testPercent.value)
                                            }
                                        }
                                    }
                                }

                                StudioPanel {
                                    Layout.fillWidth: true
                                    visible: !!window.operatorAudio
                                    contentItem: ColumnLayout {
                                        spacing: 8
                                        StudioHeading {
                                            Layout.fillWidth: true
                                            theme: window.appTheme
                                            shape: 8
                                            title: qsTr("Test dźwięku")
                                        }
                                        Label {
                                            Layout.fillWidth: true
                                            wrapMode: Text.Wrap
                                            color: theme.secondaryInk
                                            text: qsTr("Próba ręczna sprawdza wybrane wyjście przy zapisanym limicie.")
                                        }
                                        Flow {
                                            Layout.fillWidth: true
                                            spacing: 8
                                            ShellButton {
                                                objectName: "startManualButton"
                                                shape: 21
                                                enabled: soundChecks.canStart && (window.operatorAudio?.calibratedPercent ?? 0) > 0
                                                text: qsTr("Próba ręczna (10 s)")
                                                onClicked: window.operatorAudio.startManual()
                                            }
                                            ShellButton {
                                                objectName: "cancelAudioCheckButton"
                                                shape: 24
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
                            }
                            ColumnLayout {
                                Layout.preferredWidth: window.compact ? 205 : Math.round(parent.width * 0.37)
                                Layout.maximumWidth: Layout.preferredWidth
                                Layout.minimumWidth: window.compact ? 195 : 260
                                Layout.alignment: Qt.AlignTop
                                spacing: 12
                                MasterFader {
                                    id: soundMaster
                                    Layout.fillWidth: true
                                    visible: !!window.master
                                    controller: window.controller
                                    theme: window.appTheme
                                    compact: window.compact
                                }
                                StudioPanel {
                                    Layout.fillWidth: true
                                    contentItem: ColumnLayout {
                                        spacing: 7
                                        StudioHeading {
                                            Layout.fillWidth: true
                                            theme: window.appTheme
                                            shape: 3
                                            title: qsTr("Głośność aplikacji i Windows")
                                        }
                                        Label {
                                            Layout.fillWidth: true
                                            wrapMode: Text.Wrap
                                            color: theme.secondaryInk
                                            text: qsTr("MASTER działa w granicach limitu ZAP Radio. Próby mają własny poziom i wymagają wyłączenia MUTE.")
                                        }

                                        Rectangle {
                                            Layout.fillWidth: true
                                            implicitHeight: 1
                                            color: theme.separator
                                        }
                                        Label {
                                            Layout.fillWidth: true
                                            wrapMode: Text.Wrap
                                            color: theme.secondaryInk
                                            text: qsTr("Głośność Windows i poziom nagłośnienia ustaw osobno.")
                                        }
                                    }
                                }
                            }
                        }

                        GridLayout {
                            visible: window.currentPage === 5
                            Layout.fillWidth: true
                            columns: width >= 820 ? 2 : 1
                            columnSpacing: 12
                            rowSpacing: 12
                            uniformCellWidths: true

                            StudioPanel {
                                visible: !!window.recovery
                                Layout.fillWidth: true
                                contentItem: ColumnLayout {
                                    spacing: 12

                                    StudioHeading {
                                        Layout.fillWidth: true
                                        theme: window.appTheme
                                        shape: 17
                                        title: qsTr("Kopia konfiguracji")
                                    }
                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.Wrap
                                        color: theme.secondaryInk
                                        text: qsTr("Zapisz konfigurację lub wybierz kopię do przywrócenia.")
                                    }
                                    RowLayout {
                                        spacing: 12
                                        ShellButton {
                                            objectName: "backupConfigurationButton"
                                            shape: 17
                                            text: qsTr("Utwórz kopię")
                                            primaryAction: true
                                            enabled: !!window.recovery && !window.recovery.busy
                                            onClicked: window.recovery.chooseBackupFolder()
                                        }
                                        ShellButton {
                                            objectName: "chooseRestoreButton"
                                            shape: 15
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
                                visible: !!window.library
                                Layout.fillWidth: true
                                contentItem: ColumnLayout {
                                    StudioHeading {
                                        Layout.fillWidth: true
                                        theme: window.appTheme
                                        shape: 12
                                        title: qsTr("Normalizacja głośności")
                                    }
                                    Label {
                                        text: qsTr("Zapisane ustawienia: %1 LUFS, maks. %2 dBTP.")
                                              .arg(window.library?.targetLufs ?? -18)
                                              .arg(window.library?.maximumDbtp ?? -2)
                                        color: theme.secondaryInk
                                        wrapMode: Text.Wrap
                                        Layout.fillWidth: true
                                    }
                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.Wrap
                                        color: theme.secondaryInk
                                        visible: !advancedSettings.checked
                                        text: qsTr("Edycję poziomu docelowego i limitu szczytu znajdziesz w ustawieniach zaawansowanych.")
                                    }
                                    Flow {
                                        visible: advancedSettings.checked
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
                                            implicitWidth: 158
                                        }
                                        SpinBox {
                                            id: truePeakLimit
                                            objectName: "truePeakLimit"
                                            from: -9
                                            to: -1
                                            value: window.library?.maximumDbtp ?? -2
                                            Accessible.name: qsTr("Maksymalny poziom szczytowy w dBTP")
                                            textFromValue: function(value, locale) { return Number(value).toLocaleString(locale, "f", 0) + " dBTP" }
                                            implicitWidth: 158
                                        }
                                        ShellButton {
                                            shape: 12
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
                            StudioPanel {
                                Layout.fillWidth: true
                                contentItem: ColumnLayout {
                                    spacing: 6
                                    StudioHeading {
                                        Layout.fillWidth: true
                                        theme: window.appTheme
                                        shape: 20
                                        title: qsTr("Preferencje aplikacji")
                                    }
                                    Label {
                                        text: window.autoLabel
                                        color: window.controller.automationAllowed ? theme.good : theme.secondaryInk
                                    }
                                    Switch {
                                        text: qsTr("Ciemny motyw")
                                        checked: themeSwitch.checked
                                        onToggled: themeSwitch.checked = checked
                                    }
                                }
                            }
                            StudioPanel {
                                visible: !!window.desktop
                                Layout.fillWidth: true
                                contentItem: ColumnLayout {
                                    spacing: 8
                                    StudioHeading {
                                        Layout.fillWidth: true
                                        theme: window.appTheme
                                        shape: 19
                                        title: qsTr("Uruchamianie i zasobnik")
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
                                            text: qsTr("Zakończ ZAP Radio")
                                            onClicked: window.desktop.requestExit()
                                        }
                                    }
                                }
                            }
                            StudioPanel {
                                visible: !!window.desktop
                                Layout.fillWidth: true
                                contentItem: ColumnLayout {
                                    spacing: 8
                                    StudioHeading {
                                        Layout.fillWidth: true
                                        theme: window.appTheme
                                        shape: 18
                                        title: qsTr("Diagnostyka")
                                    }

                                    ShellButton {
                                        shape: 4
                                        text: qsTr("Otwórz folder dziennika")
                                        enabled: window.desktop?.diagnosticsAvailable ?? false
                                        onClicked: window.desktop.openDiagnostics()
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
                            StudioPanel {
                                visible: !!window.library
                                Layout.fillWidth: true
                                contentItem: ColumnLayout {
                                    spacing: 8
                                    StudioHeading {
                                        Layout.fillWidth: true
                                        theme: window.appTheme
                                        shape: 3
                                        title: qsTr("Ustawienia zaawansowane")
                                    }

                                    Switch {
                                        id: advancedSettings
                                        objectName: "advancedSettings"
                                        text: qsTr("Pokaż edycję normalizacji")
                                    }
                                }
                            }
                        }
                    }
                }
            }
            Tutorial {
                id: tutorial
                Layout.fillWidth: true
                Layout.leftMargin: window.gutter
                Layout.rightMargin: window.gutter
                Layout.topMargin: 8
                theme: window.appTheme
                offer: window.offerTutorial
                page: window.currentPage
                automationEnabled: window.controller.automationAllowed
                highlightLayer: tutorialLayer
                viewport: scroll
                scrolledContent: scroll.viewport?.contentItem ?? null
                targets: ({
                    output: outputPicker,
                    outputStatus: outputStatus,
                    importFiles: musicLibrary.tutorialImportTarget,
                    playlist: musicLibrary.tutorialPlaylistTarget,
                    schedule: scheduleEditor.tutorialTarget,
                    mute: soundMaster.tutorialMuteTarget,
                    calibration: calibrationInputs,
                    stop: window.controller.automationAllowed || window.controller.commissioning?.checks.manual
                        ? stopButton
                        : window.controller.stopSaved && releaseStop.visible ? releaseStop
                        : (commissioningPanel.item as AutomationPanel)?.tutorialStopTarget
                          ?? commissioningEntry,
                    consent: (commissioningPanel.item as AutomationPanel)?.tutorialConsentTarget
                        ?? (pauseAutomation.visible ? pauseAutomation
                            : commissioningEntry.visible ? commissioningEntry : pageHeading)
                })
                onShowStep: function(page, showAutomation) {
                    window.currentPage = page
                    if (showAutomation && window.controller.commissioning)
                        window.setupOpen = true
                }
                onRevealTarget: function(item) { scroll.revealItem(item) }
                onDismissed: tutorialEntry.forceActiveFocus(Qt.OtherFocusReason)
            }
            StudioSurface {
                Layout.fillWidth: true
                Layout.leftMargin: window.gutter
                Layout.rightMargin: window.gutter
                Layout.topMargin: 8
                Layout.bottomMargin: 12
                implicitHeight: window.compact ? 35 : 44
                theme: window.appTheme

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 12
                    spacing: 9
                    Repeater {
                        model: [
                            { icon: 16, show: window.width >= 1200, label: window.controller.stopActive
                                ? qsTr("System: blokada") : (window.controller.automationAllowed || window.controller.commissioning?.checks?.ready)
                                    ? qsTr("System: gotowy") : qsTr("System: konfiguracja"),
                                ink: window.controller.stopActive ? theme.danger
                                    : (window.controller.automationAllowed || window.controller.commissioning?.checks?.ready)
                                      ? theme.good : theme.secondaryInk },
                            { icon: 21, show: true, label: window.audioOutput?.state === "ready"
                                ? qsTr("Wyjście: %1").arg(window.outputName || qsTr("dostępne")) : qsTr("Wyjście niedostępne"),
                                ink: window.audioOutput?.state === "ready" ? theme.ink : theme.warning },
                            { icon: 15, show: true, label: window.library
                                ? qsTr("Biblioteka: %1/%2 gotowych").arg(window.library.readyCount).arg(window.library.trackCount)
                                : qsTr("Stan biblioteki nieznany"), ink: theme.ink },
                            { icon: 1, show: true, label: window.autoLabel,
                                ink: window.controller.automationAllowed ? theme.good : theme.secondaryInk },
                            { icon: 22, show: true, label: window.library
                                ? qsTr("%1 LUFS · maks. %2 dBTP").arg(window.library.targetLufs).arg(window.library.maximumDbtp)
                                : qsTr("Brak ustawień normalizacji"), ink: theme.ink }
                        ]
                        delegate: RowLayout {
                            id: diagnostic
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            Layout.preferredWidth: index === 1 ? 230 : 160
                            visible: modelData.show
                            spacing: 6
                            Rectangle {
                                visible: diagnostic.index > (window.width >= 1200 ? 0 : 1)
                                Layout.preferredWidth: 1
                                Layout.preferredHeight: 20
                                color: theme.outline
                            }
                            StudioIcon {
                                visible: window.width >= 1050
                                shape: diagnostic.modelData.icon
                                ink: theme.accent
                                Layout.preferredWidth: 17
                                Layout.preferredHeight: 17
                            }
                            Label {
                                text: diagnostic.modelData.label
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                elide: Text.ElideRight
                                textFormat: Text.PlainText
                                color: diagnostic.modelData.ink
                                font.pixelSize: 12
                                ToolTip.visible: truncated && footerHover.hovered
                                ToolTip.text: text
                                HoverHandler { id: footerHover }
                            }
                        }
                    }
                }
            }
        }
    }
}

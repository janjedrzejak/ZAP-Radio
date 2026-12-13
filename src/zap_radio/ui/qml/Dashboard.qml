pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var controller
    required property Theme theme
    required property var reasonLabels
    required property var outputLabels
    required property var modeLabels
    required property string broadcastState
    required property bool compact
    readonly property var calendar: controller.dashboard?.data ?? ({})
    readonly property var track: controller.stopActive ? ({}) : controller.library?.nowPlaying ?? ({})
    readonly property var waveform: controller.library?.waveform
    readonly property var broadcast: controller.broadcast?.data ?? ({})
    readonly property var announcementReasons: ({
        unassigned: qsTr("Przypisz nagranie w ustawieniach systemu."),
        unavailable: qsTr("Nagranie nie jest gotowe lub straciło ważność. Sprawdź bibliotekę."),
        outside: qsTr("Komunikat dostępny podczas uprawnionej emisji muzyki, przed wyciszaniem."),
        busy: qsTr("Trwa nadawanie komunikatu."),
        too_long: qsTr("Nagranie nie zmieści się przed końcem emisji."),
        switch_failed: qsTr("Nie udało się bezpiecznie przełączyć odtwarzania."),
        storage_error: qsTr("Błąd odczytu danych nagrania."),
        import_failed: qsTr("Nie można zaimportować nagrania.")
    })
    readonly property bool granted: !controller.stopActive && !!calendar.activeMode
    readonly property int durationMs: track.durationMs ?? 0
    readonly property int positionMs: Math.max(0, Math.min(durationMs, track.positionMs ?? 0))
    readonly property real cutoffMs: track.mode === "playing" && track.advancing
            && granted && calendar.activeMode === "scheduled" && track.generation === calendar.generation
            && calendar.activeMs > 0
        ? positionMs + calendar.activeMs + (track.sampleAgeMs ?? 0) : -1
    readonly property real cutoff: cutoffMs > positionMs && cutoffMs < durationMs ? cutoffMs / durationMs : -1
    readonly property bool ready: !controller.stopActive
        && (controller.automationAllowed || (controller.commissioning?.checks?.ready ?? false))
    readonly property string dateLabel: calendar.date
        ? new Date(calendar.date + "T12:00:00").toLocaleDateString(Qt.locale("pl_PL"), "dddd, dd.MM.yyyy") : ""
    readonly property string libraryFailure: controller.library?.status === "tools_unavailable"
        ? qsTr("Brak narzędzi normalizacji.") : controller.library?.status === "storage_error"
        ? qsTr("Błąd danych biblioteki.") : ""
    spacing: view.compact ? 9 : 14

    function duration(seconds: real): string {
        const hours = Math.floor(seconds / 3600)
        const minutes = Math.floor(seconds / 60) % 60
        return String(hours).padStart(2, "0") + ":" + String(minutes).padStart(2, "0")
            + ":" + String(seconds % 60).padStart(2, "0")
    }

    component Card: Frame {
        id: card
        property bool accented: false
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        padding: view.compact ? 9 : 13
        background: StudioSurface { theme: view.theme; accented: card.accented }
    }
    component Caption: Label {
        Layout.fillWidth: true
        color: view.theme.secondaryInk
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }
    component Value: Caption {
        color: view.theme.ink
        font.bold: true
        font.pixelSize: view.compact ? 15 : 19
    }
    component Summary: Card {
        id: summary
        required property int shape
        required property string heading
        required property string value
        required property string detail
        property color valueColor: view.theme.ink
        contentItem: RowLayout {
            spacing: view.compact ? 6 : 10
            StudioIcon {
                visible: !view.compact
                shape: summary.shape
                ink: summary.valueColor === view.theme.good ? view.theme.good : view.theme.accent
                Layout.preferredWidth: 23
                Layout.preferredHeight: 23
                Layout.alignment: Qt.AlignTop
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.alignment: Qt.AlignTop
                spacing: 5
                Caption { text: summary.heading; color: view.theme.ink; font.bold: true; font.pixelSize: 13 }
                Value { text: summary.value; color: summary.valueColor }
                Caption { text: summary.detail; font.pixelSize: 12 }
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: view.spacing
        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.alignment: Qt.AlignTop
            spacing: view.spacing

            RowLayout {
                Layout.fillWidth: true
                uniformCellSizes: true
                spacing: view.spacing
                BroadcastReadout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumWidth: 0
                    theme: view.theme
                    compact: view.compact
                    shape: 6
                    heading: qsTr("Zegar emisyjny (Warszawa)")
                    value: view.calendar.time || "—:—:—"
                    detail: view.dateLabel || qsTr("Czas niedostępny")
                }
                BroadcastReadout {
                    objectName: "broadcastCountdown"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumWidth: 0
                    theme: view.theme
                    compact: view.compact
                    shape: 7
                    heading: view.granted
                        ? view.calendar.activeMode === "scheduled" ? qsTr("Do końca bieżącej emisji")
                            : qsTr("Do końca · %1").arg(view.modeLabels[view.calendar.activeMode] || qsTr("próba"))
                        : qsTr("Do kolejnej przerwy w planie")
                    value: view.granted ? view.duration(Math.ceil(view.calendar.activeMs / 1000))
                        : view.calendar.next ? view.duration(view.calendar.nextSeconds) : "—:—:—"
                    detail: view.granted
                        ? view.calendar.activeMode === "scheduled" ? qsTr("Koniec przerwy o %1").arg(view.calendar.current?.end || "—")
                            : qsTr("Próba ograniczona czasowo")
                        : view.reasonLabels[view.calendar.status]
                          || (view.calendar.next ? qsTr("Zapisany plan · bez zezwolenia")
                              : qsTr("Brak kolejnej przerwy"))
                    valueColor: view.granted && view.calendar.activeMs <= 10000
                        ? view.theme.warning : view.theme.ink
                }
            }

            Card {
                accented: true
                contentItem: ColumnLayout {
                    spacing: view.compact ? 6 : 9
                    StudioHeading {
                        Layout.fillWidth: true
                        theme: view.theme
                        title: qsTr("Teraz odtwarzane")
                        shape: 8
                        titleSize: view.compact ? 16 : 21
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 1
                        color: view.theme.separator
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: view.compact ? 9 : 16
                        StudioSurface {
                            visible: !view.compact
                            Layout.preferredWidth: 124
                            Layout.preferredHeight: 124
                            theme: view.theme
                            inset: true
                            StudioIcon {
                                anchors.centerIn: parent
                                width: 43
                                height: 43
                                shape: 2
                                ink: view.track.title ? view.theme.accent : view.theme.secondaryInk
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            spacing: 5
                            Value {
                                objectName: "dashboardPlaybackMode"
                                text: view.track.title || view.broadcastState
                                font.pixelSize: view.compact ? 18 : 25
                            }
                            Caption {
                                visible: text.length > 0
                                text: view.track.title ? view.track.artist || ""
                                      : view.reasonLabels[view.controller.scheduleReason] || ""
                            }
                            Label {
                                visible: !!view.track.playlist
                                Layout.fillWidth: true
                                Layout.maximumWidth: implicitWidth
                                leftPadding: 8
                                rightPadding: 8
                                topPadding: 3
                                bottomPadding: 3
                                text: qsTr("Playlista: %1").arg(view.track.playlist || "")
                                textFormat: Text.PlainText
                                elide: Text.ElideRight
                                color: view.theme.tagInk
                                font.bold: true
                                font.pixelSize: 12
                                background: Rectangle {
                                    radius: 5
                                    color: view.theme.tagFill
                                    border.color: view.theme.outline
                                }
                            }
                            WaveformView {
                                objectName: "dashboardTrackProgress"
                                Layout.fillWidth: true
                                Layout.preferredHeight: view.compact ? 50 : 63
                                theme: view.theme
                                samples: view.track.title ? view.waveform?.samples ?? [] : []
                                state: view.track.title ? view.waveform?.state ?? "unavailable" : "idle"
                                played: view.durationMs > 0 ? view.positionMs / view.durationMs : -1
                                cutoff: view.cutoff
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        visible: view.durationMs > 0
                        spacing: 10
                        Label {
                            text: view.duration(Math.floor(view.positionMs / 1000))
                            font.family: "Consolas"
                            color: view.theme.ink
                        }
                        ProgressBar {
                            id: trackProgressBar
                            Layout.fillWidth: true
                            from: 0
                            to: Math.max(1, view.durationMs)
                            value: view.positionMs
                            Accessible.name: qsTr("Postęp bieżącego utworu")
                            background: Rectangle {
                                implicitHeight: 6
                                radius: 3
                                color: view.theme.outline
                            }
                            contentItem: Item {
                                implicitHeight: 6
                                Rectangle {
                                    width: trackProgressBar.visualPosition * parent.width
                                    height: parent.height
                                    radius: 3
                                    color: view.theme.accent
                                }
                                Rectangle {
                                    x: Math.max(0, trackProgressBar.visualPosition * (parent.width - width))
                                    anchors.verticalCenter: parent.verticalCenter
                                    height: 10
                                    width: 10
                                    radius: 5
                                    color: view.theme.ink
                                }
                            }
                        }
                        Label {
                            text: qsTr("−%1").arg(view.duration(Math.ceil((view.durationMs - view.positionMs) / 1000)))
                            Accessible.name: qsTr("Pozostały czas utworu: %1").arg(text)
                            font.family: "Consolas"
                            color: view.theme.ink
                        }
                    }
                    Caption {
                        visible: view.durationMs > 0
                        font.pixelSize: 12
                        text: view.cutoff >= 0
                            ? qsTr("Czas utworu %1 · koniec emisji około %2")
                                .arg(view.duration(Math.floor(view.durationMs / 1000)))
                                .arg(view.duration(Math.floor(view.cutoffMs / 1000)))
                            : qsTr("Czas utworu %1").arg(view.duration(Math.floor(view.durationMs / 1000)))
                        color: view.cutoff >= 0 ? view.theme.warning : view.theme.secondaryInk
                    }
                    Flow {
                        Layout.fillWidth: true
                        visible: !!view.controller.broadcast
                        spacing: 8
                        ActionButton {
                            objectName: "pauseMusicButton"
                            theme: view.theme
                            text: view.broadcast.paused ? qsTr("Wznów") : qsTr("Pauza")
                            enabled: !!view.broadcast.pauseEnabled && !view.controller.stopActive
                            onClicked: view.controller.broadcast.togglePause()
                        }
                        ActionButton {
                            objectName: "sendAnnouncementButton"
                            theme: view.theme
                            text: qsTr("Nadaj komunikat")
                            enabled: view.broadcast.announcementStatus === "ready"
                                     && !view.controller.stopActive
                            onClicked: view.controller.broadcast.sendAnnouncement()
                        }
                    }
                    Caption {
                        visible: !!view.broadcast.paused
                        text: qsTr("Muzyka w pauzie. Przerwa trwa, a godziny wejść zależą od chwili wznowienia.")
                        color: view.theme.warning
                    }
                    Caption {
                        visible: !!view.controller.broadcast
                        text: [view.broadcast.announcement,
                               view.announcementReasons[view.broadcast.actionResult
                                    || view.broadcast.announcementStatus]].filter(Boolean).join(" · ")
                    }
                }
            }

            GridLayout {
                Layout.fillWidth: true
                columns: view.compact ? 2 : 3
                uniformCellWidths: true
                columnSpacing: view.spacing
                rowSpacing: view.spacing
                Summary {
                    Layout.fillHeight: true
                    shape: 1
                    heading: qsTr("Bieżąca przerwa")
                    value: view.calendar.current?.name || qsTr("Brak")
                    detail: view.calendar.current
                        ? [view.calendar.current.start + "–" + view.calendar.current.end,
                           view.calendar.current.playlist || qsTr("Playlista niedostępna")].join(" · ")
                        : qsTr("Poza przerwą w planie")
                }
                Summary {
                    Layout.fillHeight: true
                    shape: 8
                    heading: qsTr("Następna przerwa")
                    value: view.calendar.next?.name || qsTr("Brak w planie")
                    detail: view.calendar.next
                        ? [view.calendar.next.date ? Qt.formatDate(view.calendar.next.date, "dd.MM.yyyy") : "",
                           view.calendar.next.start,
                           view.calendar.next.playlist || qsTr("Playlista niedostępna")].join(" · ")
                        : qsTr("Brak kolejnej emisji")
                }
                Summary {
                    Layout.fillHeight: true
                    Layout.columnSpan: view.compact ? 2 : 1
                    shape: 11
                    heading: qsTr("Stan systemu")
                    value: view.controller.stopActive ? qsTr("Blokada aktywna")
                         : view.ready ? qsTr("Gotowy do emisji") : qsTr("Sprawdź konfigurację")
                    detail: view.libraryFailure || view.outputLabels[view.controller.audioOutput?.state]
                           || qsTr("Brak informacji o wyjściu dźwięku.")
                    valueColor: view.controller.stopActive ? view.theme.danger
                              : view.ready ? view.theme.good : view.theme.ink
                }
            }
        }
        MasterFader {
            visible: !!view.controller.master
            Layout.preferredWidth: view.compact ? 202 : view.width * 0.26
            Layout.minimumWidth: view.compact ? 195 : 244
            Layout.maximumWidth: 390
            Layout.alignment: Qt.AlignTop
            Layout.fillHeight: !view.compact
            theme: view.theme
            tall: true
            compact: view.compact
            controller: view.controller
        }
    }

    Card {
        visible: !!view.controller.airQueue
        contentItem: AirQueue {
            theme: view.theme
            queueModel: view.controller.airQueue
        }
    }

    Card {
        contentItem: ColumnLayout {
            spacing: 6
            StudioHeading {
                Layout.fillWidth: true
                theme: view.theme
                title: qsTr("Dzisiejszy plan")
                shape: 1
            }
            Caption {
                visible: text.length > 0
                text: view.reasonLabels[view.calendar.status]
                      || ((view.calendar.slots?.length ?? 0) === 0
                          ? (view.calendar.exception ? qsTr("Wyjątek w kalendarzu. Dzień bez emisji.")
                                                     : qsTr("Brak przerw w planie.")) : "")
            }
            Repeater {
                model: view.calendar.slots ?? []
                delegate: Caption {
                    required property var modelData
                    text: qsTr("%1–%2 · %3 · %4").arg(modelData.start).arg(modelData.end)
                          .arg(modelData.name)
                          .arg(!modelData.enabled ? qsTr("Wyłączona")
                              : modelData.playlist || qsTr("Playlista niedostępna"))
                }
            }
        }
    }
}

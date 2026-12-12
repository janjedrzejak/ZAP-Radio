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
    required property Component setupPanel
    required property bool showSetup
    required property bool compact
    readonly property var calendar: controller.dashboard?.data ?? ({})
    readonly property var track: controller.stopActive ? ({}) : controller.library?.nowPlaying ?? ({})
    readonly property var waveform: controller.library?.waveform
    readonly property bool granted: !controller.stopActive && !!calendar.activeMode
    readonly property int durationMs: track.durationMs ?? 0
    readonly property int positionMs: Math.max(0, Math.min(durationMs, track.positionMs ?? 0))
    readonly property real cutoffMs: track.mode === "playing" && track.advancing
            && granted && calendar.activeMode === "scheduled" && track.generation === calendar.generation
            && calendar.activeMs > 0
        ? positionMs + calendar.activeMs + (track.sampleAgeMs ?? 0) : -1
    readonly property real cutoff: cutoffMs > positionMs && cutoffMs < durationMs ? cutoffMs / durationMs : -1
    spacing: 12

    function duration(seconds: int): string {
        const hours = Math.floor(seconds / 3600)
        const minutes = Math.floor(seconds / 60) % 60
        return String(hours).padStart(2, "0") + ":" + String(minutes).padStart(2, "0")
            + ":" + String(seconds % 60).padStart(2, "0")
    }

    component Card: Frame {
        Layout.fillWidth: true
        Layout.alignment: Qt.AlignTop
        padding: 13
        background: Rectangle {
            radius: 8
            color: view.theme.surface
            border.color: view.theme.border
        }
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
        font.pixelSize: 17
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 12
        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.alignment: Qt.AlignTop
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                uniformCellSizes: true
                spacing: 12
                BroadcastReadout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    theme: view.theme
                    heading: qsTr("Zegar emisyjny · Warszawa %1").arg(view.calendar.zone || "")
                    value: view.calendar.time || "—:—:—"
                    detail: view.calendar.date ? Qt.formatDate(view.calendar.date, "dd.MM.yyyy") : qsTr("Czas niedostępny")
                }
                BroadcastReadout {
                    objectName: "broadcastCountdown"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    theme: view.theme
                    heading: view.granted
                        ? view.calendar.activeMode === "scheduled" ? qsTr("Do końca zezwolenia")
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
                    valueColor: view.theme.warning
                }
            }
            Card {
                contentItem: ColumnLayout {
                    spacing: 6
                    Caption { text: qsTr("Teraz odtwarzane"); font.bold: true }
                    Value {
                        objectName: "dashboardPlaybackMode"
                        text: view.track.title || view.broadcastState
                    }
                    Caption {
                        visible: text.length > 0
                        text: view.track.title
                              ? [view.track.artist, view.track.playlist ? qsTr("Playlista: %1").arg(view.track.playlist) : ""]
                                  .filter(Boolean).join(" · ")
                              : view.reasonLabels[view.controller.scheduleReason] || ""
                    }
                    WaveformView {
                        objectName: "dashboardTrackProgress"
                        Layout.fillWidth: true
                        theme: view.theme
                        samples: view.track.title ? view.waveform?.samples ?? [] : []
                        state: view.track.title ? view.waveform?.state ?? "unavailable" : "idle"
                        played: view.durationMs > 0 ? view.positionMs / view.durationMs : -1
                        cutoff: view.cutoff
                    }
                    Caption {
                        visible: view.durationMs > 0
                        font.family: "Consolas"
                        text: qsTr("%1 / %2  ·  pozostało %3")
                            .arg(view.duration(Math.floor(view.positionMs / 1000)))
                            .arg(view.duration(Math.floor(view.durationMs / 1000)))
                            .arg(view.duration(Math.ceil((view.durationMs - view.positionMs) / 1000)))
                    }
                    Caption {
                        visible: view.cutoff >= 0
                        color: view.theme.warning
                        text: qsTr("Koniec zezwolenia w utworze ok. %1")
                            .arg(view.duration(Math.floor(view.cutoffMs / 1000)))
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                uniformCellSizes: true
                spacing: 12
                Card {
                    Layout.fillHeight: true
                    contentItem: ColumnLayout {
                        Caption { text: qsTr("Bieżąca przerwa w planie") }
                        Value { text: view.calendar.current?.name || qsTr("Brak") }
                        Caption {
                            visible: !!view.calendar.current
                            text: [view.calendar.current?.start + "–" + view.calendar.current?.end,
                                   view.calendar.current?.playlist || qsTr("Playlista niedostępna")].join(" · ")
                        }
                    }
                }
                Card {
                    Layout.fillHeight: true
                    contentItem: ColumnLayout {
                        Caption { text: qsTr("Następna przerwa w planie") }
                        Value { text: view.calendar.next?.name || qsTr("Brak w planie") }
                        Caption {
                            visible: !!view.calendar.next
                            text: [view.calendar.next?.date ? Qt.formatDate(view.calendar.next.date, "dd.MM.yyyy") : "",
                                   view.calendar.next?.start,
                                   view.calendar.next?.playlist || qsTr("Playlista niedostępna")].join(" · ")
                        }
                    }
                }
            }
        }
        MasterFader {
            visible: !!view.controller.master
            Layout.preferredWidth: view.width < 750 ? 206 : 248
            Layout.minimumWidth: 180
            Layout.alignment: Qt.AlignTop
            theme: view.theme
            compact: view.compact
            controller: view.controller
        }
    }
    Loader {
        Layout.fillWidth: true
        visible: view.showSetup
        sourceComponent: view.setupPanel
    }
    Card {
        contentItem: ColumnLayout {
            spacing: 6
            Value { text: qsTr("Dzisiejszy plan") }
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
    Card {
        contentItem: ColumnLayout {
            spacing: 6
            Value { text: qsTr("Stan systemu") }
            Caption {
                text: view.outputLabels[view.controller.audioOutput?.state] || qsTr("Brak informacji o wyjściu dźwięku.")
                color: view.controller.audioOutput?.state === "ready" ? view.theme.good : view.theme.secondaryInk
            }
            Caption {
                readonly property string status: view.controller.library?.status ?? ""
                visible: text.length > 0
                color: view.theme.danger
                text: status === "tools_unavailable" ? qsTr("Brak narzędzi normalizacji.")
                      : status === "storage_error" ? qsTr("Błąd danych biblioteki.") : ""
            }
        }
    }
}

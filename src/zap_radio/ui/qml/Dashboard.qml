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
    readonly property var calendar: controller.dashboard?.data ?? ({})
    readonly property var track: controller.library?.nowPlaying ?? ({})
    readonly property string reason: controller.scheduleReason
    readonly property string outputState: controller.audioOutput?.state ?? ""
    readonly property int volume: controller.operatorAudio?.calibratedPercent ?? 0
    readonly property bool outputError: reason === "output_stop_failed"
        || reason === "output_unavailable"
    spacing: 14

    function duration(seconds: int): string {
        return Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0")
    }

    component Card: Frame {
        Layout.fillWidth: true
        Layout.alignment: Qt.AlignTop
        padding: 14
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
        font.pixelSize: 18
    }

    RowLayout {
        Layout.fillWidth: true
        uniformCellSizes: true
        spacing: 14
        Card {
            contentItem: ColumnLayout {
                spacing: 6
                Caption { text: qsTr("Odtwarzanie") }
                Value {
                    objectName: "dashboardPlaybackMode"
                    color: view.outputError || view.controller.stopActive
                           ? view.theme.danger : view.theme.ink
                    text: view.reason === "output_stop_failed" ? qsTr("Stan dźwięku nieznany")
                        : view.controller.stopSaved ? qsTr("STOP awaryjny")
                        : !view.controller.storageAvailable ? qsTr("Błąd danych")
                        : view.controller.recoveryRequired ? qsTr("Blokada po restarcie")
                        : view.outputError ? qsTr("Błąd dźwięku")
                        : view.modeLabels[view.controller.operatorAudio?.mode]
                          || (view.track.mode === "paused" ? qsTr("Odtwarzanie wstrzymane")
                            : view.track.mode === "loading" ? qsTr("Przygotowanie utworu")
                            : view.track.mode === "playing"
                                ? (view.reason === "scheduled_fade_out"
                                    ? qsTr("Wyciszanie emisji") : qsTr("Emisja zaplanowana"))
                                : qsTr("Cisza"))
                }
                Caption {
                    text: view.track.title || (view.controller.operatorAudio?.remainingSeconds > 0
                          ? qsTr("Do końca próby: %1 s").arg(view.controller.operatorAudio.remainingSeconds)
                          : view.reasonLabels[view.reason] || "")
                    visible: text.length > 0
                }
                ProgressBar {
                    objectName: "dashboardTrackProgress"
                    Layout.fillWidth: true
                    visible: (view.track.durationMs ?? 0) > 0
                    from: 0
                    to: Math.max(1, view.track.durationMs ?? 0)
                    value: view.track.positionMs ?? 0
                    Accessible.name: qsTr("Postęp bieżącego utworu")
                }
                Caption {
                    visible: (view.track.durationMs ?? 0) > 0
                    text: qsTr("%1 / %2").arg(view.duration(Math.floor((view.track.positionMs ?? 0) / 1000)))
                        .arg(view.duration(Math.floor((view.track.durationMs ?? 0) / 1000)))
                }
                Caption {
                    text: view.volume > 0 ? qsTr("Limit głośności: %1%").arg(view.volume)
                          : qsTr("Brak limitu głośności")
                }
            }
        }
        Card {
            contentItem: ColumnLayout {
                spacing: 6
                Caption { text: qsTr("Bieżąca przerwa") }
                Value { text: view.calendar.current?.name || qsTr("Brak") }
                Caption {
                    visible: !!view.calendar.current
                    text: qsTr("Playlista: %1 · Do końca: %2")
                        .arg(view.calendar.current?.playlist || qsTr("niedostępna"))
                        .arg(view.duration(view.calendar.secondsLeft ?? 0))
                }
                Caption { text: qsTr("Następna przerwa") }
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
                text: view.outputLabels[view.outputState] || qsTr("Brak informacji o wyjściu dźwięku.")
                color: view.outputState === "ready" ? view.theme.good : view.theme.secondaryInk
            }
            Caption {
                text: qsTr("Utwory gotowe: %1 z %2 · Normalizacja: %3 LUFS, maks. %4 dBTP")
                    .arg(view.controller.library?.readyCount ?? 0).arg(view.controller.library?.trackCount ?? 0)
                    .arg(view.controller.library?.targetLufs ?? -18).arg(view.controller.library?.maximumDbtp ?? -2)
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

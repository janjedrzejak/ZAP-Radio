pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var schedule
    required property var library
    required property Theme theme
    required property string today
    property int editing: -1
    property bool formOpen: false
    readonly property bool exceptionMode: scope.currentIndex === 1
    readonly property var exceptions: schedule?.exceptions ?? []
    readonly property var exception: exceptions.find(row => row.date === exceptionDate.text)
    readonly property var rows: exceptionMode ? (exception?.slots ?? [])
                                    : (schedule?.week?.[weekday.currentIndex] ?? [])
    readonly property string dateScope: exceptionMode ? exceptionDate.text : ""
    readonly property list<string> weekdays: [
        qsTr("Poniedziałek"), qsTr("Wtorek"), qsTr("Środa"), qsTr("Czwartek"),
        qsTr("Piątek"), qsTr("Sobota"), qsTr("Niedziela")
    ]
    readonly property list<string> kinds: ["holiday", "school_holiday", "exam", "event"]

    spacing: 10

    function edit(index: int, row: var) {
        editing = index
        slotName.text = row?.name ?? ""
        slotStart.text = row?.start ?? ""
        slotEnd.text = row?.end ?? ""
        playlist.currentIndex = row ? playlist.indexOfValue(row.playlistId) : -1
        slotEnabled.checked = row?.enabled ?? true
        formOpen = true
        slotName.forceActiveFocus()
    }

    function resetForm() {
        formOpen = false
        editing = -1
        confirmCopy.checked = false
        confirmClosure.checked = false
    }

    component Field: TextField {
        Layout.fillWidth: true
        Layout.minimumHeight: 40
        Accessible.name: placeholderText
    }

    component ScheduleButton: ActionButton { theme: view.theme }

    component Hint: Label {
        Layout.fillWidth: true
        color: view.theme.secondaryInk
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }

    ComboBox {
        id: scope
        objectName: "scheduleScope"
        model: [qsTr("Plan tygodniowy"), qsTr("Wyjątki według daty")]
        implicitContentWidthPolicy: ComboBox.WidestText
        Accessible.name: qsTr("Rodzaj planu")
        onActivated: view.resetForm()
    }

    RowLayout {
        visible: !view.exceptionMode
        Layout.fillWidth: true
        uniformCellSizes: true
        spacing: 5
        Repeater {
            model: view.weekdays
            delegate: ScheduleButton {
                required property int index
                required property string modelData
                readonly property var daySlots: view.schedule?.week?.[index] ?? []
                readonly property int enabledSlots: daySlots.filter(slot => slot.enabled).length
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                leftPadding: 3
                rightPadding: 3
                primaryAction: weekday.currentIndex === index
                text: view.width < 820 ? qsTr("%1 · %2").arg(modelData.slice(0, 3)).arg(enabledSlots)
                      : qsTr("%1 · %2").arg(modelData).arg(enabledSlots)
                Accessible.name: qsTr("%1, aktywne przerwy: %2").arg(modelData).arg(enabledSlots)
                ToolTip.visible: hovered
                ToolTip.delay: 450
                ToolTip.text: daySlots.length ? daySlots.map(row =>
                    qsTr("%1–%2 · %3%4").arg(row.start).arg(row.end).arg(row.name)
                        .arg(row.enabled ? "" : qsTr(" · wyłączona"))).join("\n")
                    : qsTr("Brak przerw w planie dnia.")
                onClicked: {
                    weekday.currentIndex = index
                    view.resetForm()
                }
            }
        }
    }

    RowLayout {
        visible: !view.exceptionMode
        Layout.fillWidth: true
        ComboBox {
            id: weekday
            objectName: "scheduleWeekday"
            model: view.weekdays
            Layout.preferredWidth: 188
            displayText: qsTr("Dzień: %1").arg(currentText)
            Accessible.name: qsTr("Edytowany dzień tygodnia")
            onActivated: view.resetForm()
        }
        ComboBox {
            id: copyTarget
            model: view.weekdays
            Layout.preferredWidth: 220
            displayText: qsTr("Kopiuj do: %1").arg(currentText)
            Accessible.name: qsTr("Dzień docelowy kopiowania")
            onActivated: confirmCopy.checked = false
        }
        ScheduleButton {
            objectName: "copyScheduleDay"
            text: qsTr("Kopiuj plan")
            enabled: weekday.currentIndex !== copyTarget.currentIndex && confirmCopy.checked
            onClicked: {
                if (view.schedule.copyDay(weekday.currentIndex, copyTarget.currentIndex)) {
                    weekday.currentIndex = copyTarget.currentIndex
                    view.resetForm()
                }
            }
        }
    }
    CheckBox {
        id: confirmCopy
        visible: !view.exceptionMode && weekday.currentIndex !== copyTarget.currentIndex
        text: qsTr("Zastąp cały plan dnia docelowego")
    }

    ColumnLayout {
        visible: view.exceptionMode
        Layout.fillWidth: true
        ComboBox {
            objectName: "savedCalendarExceptions"
            Layout.fillWidth: true
            model: view.exceptions
            textRole: "date"
            valueRole: "date"
            displayText: view.exception?.date ?? qsTr("Wybierz zapisany wyjątek")
            Accessible.name: qsTr("Zapisane wyjątki")
            onActivated: function(index) { exceptionDate.text = String(valueAt(index)) }
        }
        RowLayout {
            Layout.fillWidth: true
            Field {
                id: exceptionDate
                objectName: "scheduleExceptionDate"
                placeholderText: qsTr("Data RRRR-MM-DD")
                text: view.today
                maximumLength: 10
                onTextChanged: {
                    view.resetForm()
                    kind.currentIndex = Math.max(0, view.kinds.indexOf(view.exception?.kind ?? ""))
                }
            }
            ComboBox {
                id: kind
                model: [qsTr("Święto"), qsTr("Dzień wolny od zajęć"), qsTr("Egzamin"), qsTr("Wydarzenie")]
                Accessible.name: qsTr("Kategoria wyjątku")
            }
        }
        Hint {
            text: qsTr("Wyjątek zastępuje plan tygodniowy dla tej daty. Wyjątek bez przerw zamyka dzień.")
        }
        CheckBox {
            id: confirmClosure
            visible: (view.exception?.slots.length ?? 0) > 0
            text: qsTr("Zamknij dzień i usuń jego przerwy zastępcze")
        }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            ScheduleButton {
                text: qsTr("Zapisz wyjątek")
                primaryAction: true
                enabled: exceptionDate.text.length === 10
                onClicked: {
                    if (view.schedule.saveException(exceptionDate.text, view.kinds[kind.currentIndex],
                                                    confirmClosure.checked))
                        view.resetForm()
                }
            }
            ScheduleButton {
                text: qsTr("Usuń wyjątek i przywróć plan tygodniowy")
                enabled: !!view.exception
                onClicked: if (view.schedule.removeException(exceptionDate.text)) view.resetForm()
            }
        }
    }

    Hint {
        objectName: "scheduleFeedback"
        readonly property string status: view.schedule?.message ?? ""
        visible: text.length > 0
        color: status === "saved" ? view.theme.good : view.theme.danger
        text: status === "saved" ? qsTr("Zapisano harmonogram.")
              : status === "invalid_edit"
                ? qsTr("Zmiana odrzucona. Sprawdź datę, nazwę, playlistę i godziny. Przerwy nie mogą się nakładać.")
              : status === "storage_error" ? qsTr("Nie można odczytać lub zapisać harmonogramu.") : ""
    }
    Hint {
        visible: view.rows.length > 0
        text: view.exceptionMode ? qsTr("Przerwy dla wyjątku · %1").arg(view.dateScope)
              : qsTr("Przerwy · %1").arg(view.weekdays[weekday.currentIndex])
        color: view.theme.ink
        font.bold: true
        font.pixelSize: 17
        Accessible.role: Accessible.Heading
    }
    Hint {
        visible: view.rows.length === 0
        text: view.exceptionMode && view.exception ? qsTr("Dzień zamknięty dla emisji.")
              : view.exceptionMode ? qsTr("Zapisz wyjątek, aby dodać przerwy zastępcze.")
              : qsTr("Brak przerw w tym dniu.")
    }
    Repeater {
        model: view.rows
        delegate: Frame {
            id: row
            required property int index
            required property var modelData
            Layout.fillWidth: true
            background: Rectangle { radius: 5; color: view.theme.surface; border.color: view.theme.border }
            contentItem: RowLayout {
                Hint {
                    color: view.theme.ink
                    text: qsTr("%1–%2 · %3 · %4%5").arg(row.modelData.start).arg(row.modelData.end)
                          .arg(row.modelData.name).arg(row.modelData.playlist || qsTr("Brak playlisty"))
                          .arg(row.modelData.enabled ? "" : qsTr(" · Wyłączona"))
                }
                ScheduleButton {
                    text: qsTr("Edytuj")
                    Accessible.description: row.modelData.name
                    onClicked: view.edit(row.index, row.modelData)
                }
                ScheduleButton {
                    text: qsTr("Usuń")
                    Accessible.description: row.modelData.name
                    onClicked: if (view.schedule.removeSlot(weekday.currentIndex, view.dateScope, row.index))
                                   view.resetForm()
                }
            }
        }
    }

    ScheduleButton {
        objectName: "addScheduleSlot"
        text: qsTr("Dodaj przerwę")
        enabled: (!view.exceptionMode || !!view.exception) && (view.library?.playlists.length ?? 0) > 0
        onClicked: view.edit(-1, null)
    }
    Hint {
        visible: (view.library?.playlists.length ?? 0) === 0
        text: qsTr("Aby dodać przerwę, utwórz playlistę w bibliotece muzyki.")
    }

    GroupBox {
        visible: view.formOpen
        Layout.fillWidth: true
        title: view.editing < 0 ? qsTr("Nowa przerwa") : qsTr("Edycja przerwy")
        ColumnLayout {
            anchors.fill: parent
            Field { id: slotName; objectName: "scheduleSlotName"; placeholderText: qsTr("Nazwa przerwy") }
            RowLayout {
                Layout.fillWidth: true
                Field {
                    id: slotStart
                    objectName: "scheduleSlotStart"
                    placeholderText: qsTr("Początek (GG:MM)")
                    maximumLength: 5
                }
                Field {
                    id: slotEnd
                    objectName: "scheduleSlotEnd"
                    placeholderText: qsTr("Koniec (GG:MM)")
                    maximumLength: 5
                }
            }
            ComboBox {
                id: playlist
                objectName: "scheduleSlotPlaylist"
                Layout.fillWidth: true
                model: view.library?.playlists ?? []
                textRole: "name"
                valueRole: "playlistId"
                displayText: currentIndex < 0 ? qsTr("Wybierz playlistę") : currentText
                Accessible.name: qsTr("Playlista przerwy")
            }
            CheckBox { id: slotEnabled; text: qsTr("Przerwa aktywna") }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                ScheduleButton {
                    objectName: "saveScheduleSlot"
                    text: qsTr("Zapisz przerwę")
                    primaryAction: true
                    enabled: slotName.text.trim().length > 0 && slotStart.text.length === 5
                             && slotEnd.text.length === 5 && playlist.currentIndex >= 0
                    onClicked: {
                        if (view.schedule.saveSlot(weekday.currentIndex, view.dateScope, view.editing,
                                                   slotName.text, slotStart.text, slotEnd.text,
                                                   String(playlist.currentValue), slotEnabled.checked))
                            view.resetForm()
                    }
                }
                ScheduleButton { text: qsTr("Anuluj"); onClicked: view.resetForm() }
            }
        }
    }
}

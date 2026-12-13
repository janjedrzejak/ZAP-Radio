pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: view
    readonly property Item tutorialTarget: formOpen ? slotFields
        : exceptionMode ? addExceptionSlot : addWeeklySlot
    required property var schedule
    required property var library
    required property Theme theme
    required property string today
    property int editing: -1
    property bool formOpen: false
    property bool exceptionMode: false
    readonly property bool wide: width >= 980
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

    RowLayout {
        Layout.fillWidth: true
        spacing: 5
        ScheduleButton {
            shape: 1
            text: qsTr("Plan tygodniowy")
            primaryAction: !view.exceptionMode
            Accessible.description: primaryAction ? qsTr("Bieżący widok") : ""
            onClicked: {
                view.exceptionMode = false
                view.resetForm()
            }
        }
        ScheduleButton {
            shape: 6
            text: qsTr("Wyjątki według daty")
            primaryAction: view.exceptionMode
            Accessible.description: primaryAction ? qsTr("Bieżący widok") : ""
            onClicked: {
                view.exceptionMode = true
                view.resetForm()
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
            Layout.preferredWidth: view.width >= 920 ? 212 : 164
            Layout.minimumWidth: 130
            displayText: view.width >= 920 ? qsTr("Dzień: %1").arg(currentText) : currentText
            background: StudioSurface { theme: view.theme; inset: true; accented: weekday.activeFocus }
            Accessible.name: qsTr("Edytowany dzień tygodnia")
            onActivated: view.resetForm()
        }
        ComboBox {
            id: copyTarget
            model: view.weekdays
            Layout.preferredWidth: view.width >= 920 ? 228 : 180
            Layout.minimumWidth: 140
            displayText: qsTr("Kopiuj do: %1").arg(currentText)
            background: StudioSurface { theme: view.theme; inset: true; accented: copyTarget.activeFocus }
            Accessible.name: qsTr("Dzień docelowy kopiowania")
            onActivated: confirmCopy.checked = false
        }
        Item { Layout.fillWidth: true }
        ScheduleButton {
            objectName: "copyScheduleDay"
            shape: 15
            text: qsTr("Kopiuj plan")
            enabled: weekday.currentIndex !== copyTarget.currentIndex && confirmCopy.checked
            onClicked: {
                if (view.schedule.copyDay(weekday.currentIndex, copyTarget.currentIndex)) {
                    weekday.currentIndex = copyTarget.currentIndex
                    view.resetForm()
                }
            }
        }
        ScheduleButton {
            id: addWeeklySlot
            objectName: "addScheduleSlot"
            shape: 25
            text: qsTr("Dodaj przerwę")
            primaryAction: true
            Layout.minimumWidth: 0
            enabled: (view.library?.playlists.length ?? 0) > 0
            onClicked: view.edit(-1, null)
        }
    }
    CheckBox {
        id: confirmCopy
        visible: !view.exceptionMode && weekday.currentIndex !== copyTarget.currentIndex
        text: qsTr("Zastąp cały plan dnia docelowego")
    }

    Frame {
        visible: view.exceptionMode
        Layout.fillWidth: true
        padding: 12
        background: StudioSurface { theme: view.theme }
        contentItem: ColumnLayout {
            spacing: 8
            StudioHeading {
                Layout.fillWidth: true
                theme: view.theme
                shape: 6
                title: qsTr("Plan dla wybranej daty")
            }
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
    GridLayout {
        Layout.fillWidth: true
        columns: view.wide && !view.exceptionMode ? 2 : 1
        columnSpacing: 12
        rowSpacing: 12
        Frame {
            visible: !view.exceptionMode
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: view.wide ? 730 : 500
            Layout.minimumWidth: 0
            padding: 6
            background: StudioSurface { theme: view.theme; inset: true }
            contentItem: RowLayout {
                spacing: 4
                uniformCellSizes: true
                Repeater {
                    model: view.weekdays
                    delegate: Frame {
                        id: day
                        required property int index
                        required property string modelData
                        readonly property var daySlots: view.schedule?.week?.[index] ?? []
                        readonly property bool chosen: weekday.currentIndex === index
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 0
                        padding: 3
                        background: StudioSurface { theme: view.theme; accented: day.chosen }
                        contentItem: ColumnLayout {
                            spacing: 4
                            ScheduleButton {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                leftPadding: 1
                                rightPadding: 1
                                font.pixelSize: 12
                                font.bold: true
                                primaryAction: day.chosen
                                text: width >= 98 ? day.modelData : day.modelData.slice(0, 3) + "."
                                Accessible.name: day.modelData
                                onClicked: {
                                    weekday.currentIndex = day.index
                                    view.resetForm()
                                }
                            }
                            Hint {
                                visible: day.daySlots.length === 0
                                text: qsTr("Brak przerw")
                                horizontalAlignment: Text.AlignHCenter
                                font.pixelSize: 11
                            }
                            Repeater {
                                model: day.daySlots.slice(0, 5)
                                delegate: Frame {
                                    id: slot
                                    required property var modelData
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0
                                    padding: 4
                                    background: StudioSurface {
                                        theme: view.theme
                                        inset: !slot.modelData.enabled
                                        radius: 5
                                    }
                                    contentItem: ColumnLayout {
                                        spacing: 1
                                        Label {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0
                                            text: slot.modelData.name
                                            elide: Text.ElideRight
                                            textFormat: Text.PlainText
                                            color: slot.modelData.enabled ? view.theme.ink : view.theme.secondaryInk
                                            font.bold: slot.modelData.enabled
                                            font.pixelSize: 11
                                        }
                                        Label {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0
                                            text: slot.modelData.start + "–" + slot.modelData.end
                                            elide: Text.ElideRight
                                            color: view.theme.secondaryInk
                                            font.pixelSize: 11
                                        }
                                        Label {
                                            visible: !slot.modelData.enabled
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0
                                            text: qsTr("Wyłączona")
                                            elide: Text.ElideRight
                                            color: view.theme.warning
                                            font.pixelSize: 10
                                        }
                                    }
                                }
                            }
                            Hint {
                                visible: day.daySlots.length > 5
                                text: qsTr("+%1 w tym dniu").arg(day.daySlots.length - 5)
                                horizontalAlignment: Text.AlignHCenter
                                font.pixelSize: 11
                            }
                            Item { Layout.fillHeight: true; Layout.minimumHeight: 8 }
                        }
                    }
                }
            }
        }
        Frame {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: view.wide ? 335 : 500
            Layout.minimumWidth: view.wide ? 282 : 0
            padding: 11
            background: StudioSurface { theme: view.theme; accented: view.rows.some(row => row.enabled) }
            contentItem: ColumnLayout {
                spacing: 6
                StudioHeading {
                    Layout.fillWidth: true
                    theme: view.theme
                    shape: 1
                    title: view.exceptionMode ? qsTr("Przerwy dla wyjątku · %1").arg(view.dateScope)
                         : view.weekdays[weekday.currentIndex]
                }
                Hint {
                    readonly property int count: view.rows.filter(row => row.enabled).length
                    color: count > 0 ? view.theme.good : view.theme.secondaryInk
                    text: count > 0 ? qsTr("Aktywne przerwy: %1").arg(count)
                          : view.exceptionMode && view.exception && view.rows.length === 0
                            ? qsTr("Dzień zamknięty dla emisji.")
                            : view.exceptionMode && !view.exception
                              ? qsTr("Zapisz wyjątek, aby dodać przerwy zastępcze.")
                              : qsTr("Brak aktywnych przerw w tym dniu.")
                }
                Repeater {
                    model: view.rows
                    delegate: Frame {
                        id: row
                        required property int index
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        padding: 5
                        background: StudioSurface { theme: view.theme; inset: !row.modelData.enabled; radius: 5 }
                        contentItem: RowLayout {
                            spacing: 5
                            StudioIcon {
                                shape: row.modelData.enabled ? 8 : 24
                                ink: row.modelData.enabled ? view.theme.accent : view.theme.secondaryInk
                                Layout.preferredWidth: 17
                                Layout.preferredHeight: 17
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                spacing: 1
                                Hint { text: row.modelData.name; font.bold: true; color: view.theme.ink }
                                Hint {
                                    font.pixelSize: 11
                                    text: [row.modelData.start + "–" + row.modelData.end,
                                           row.modelData.playlist || qsTr("Brak playlisty")].join(" · ")
                                }
                            }
                            ScheduleButton {
                                shape: 26
                                text: view.wide ? "" : qsTr("Edytuj")
                                Accessible.name: qsTr("Edytuj przerwę %1").arg(row.modelData.name)
                                onClicked: view.edit(row.index, row.modelData)
                                leftPadding: 6
                                rightPadding: 6
                            }
                            ScheduleButton {
                                shape: 27
                                text: view.wide ? "" : qsTr("Usuń")
                                Accessible.name: qsTr("Usuń przerwę %1").arg(row.modelData.name)
                                onClicked: if (view.schedule.removeSlot(weekday.currentIndex, view.dateScope, row.index))
                                               view.resetForm()
                                leftPadding: 6
                                rightPadding: 6
                            }
                        }
                    }
                }
                ScheduleButton {
                    id: addExceptionSlot
                    visible: view.exceptionMode
                    shape: 25
                    primaryAction: true
                    text: qsTr("Dodaj przerwę zastępczą")
                    enabled: !!view.exception && (view.library?.playlists.length ?? 0) > 0
                    onClicked: view.edit(-1, null)
                }
                Item { Layout.fillHeight: true }
            }
        }
    }
    Hint {
        visible: (view.library?.playlists.length ?? 0) === 0
        text: qsTr("Aby dodać przerwę, utwórz playlistę w bibliotece muzyki.")
    }

    Frame {
        visible: view.formOpen
        Layout.fillWidth: true
        padding: 12
        background: StudioSurface { theme: view.theme; accented: true }
        contentItem: ColumnLayout {
            spacing: 8
            StudioHeading {
                Layout.fillWidth: true
                theme: view.theme
                shape: 25
                title: view.editing < 0 ? qsTr("Dodaj przerwę") : qsTr("Edytuj przerwę")
            }
            GridLayout {
                id: slotFields
                objectName: "scheduleSlotFields"
                Layout.fillWidth: true
                columns: view.wide ? 4 : 2
                columnSpacing: 8
                rowSpacing: 8
                Field {
                    id: slotName
                    objectName: "scheduleSlotName"
                    placeholderText: qsTr("Nazwa przerwy")
                    Layout.preferredWidth: 240
                }
                Field {
                    id: slotStart
                    objectName: "scheduleSlotStart"
                    placeholderText: qsTr("Początek (GG:MM)")
                    maximumLength: 5
                    Layout.preferredWidth: 140
                }
                Field {
                    id: slotEnd
                    objectName: "scheduleSlotEnd"
                    placeholderText: qsTr("Koniec (GG:MM)")
                    maximumLength: 5
                    Layout.preferredWidth: 140
                }
                ComboBox {
                    id: playlist
                    objectName: "scheduleSlotPlaylist"
                    Layout.fillWidth: true
                    Layout.preferredWidth: 220
                    model: view.library?.playlists ?? []
                    textRole: "name"
                    valueRole: "playlistId"
                    displayText: currentIndex < 0 ? qsTr("Wybierz playlistę") : currentText
                    Accessible.name: qsTr("Playlista przerwy")
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                CheckBox { id: slotEnabled; text: qsTr("Przerwa aktywna") }
                Item { Layout.fillWidth: true }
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

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property Theme theme
    required property var controls
    readonly property var state: controls?.data ?? ({})
    readonly property bool editable: !!state.configured && state.editResult !== "preparing"
    readonly property var announcements: state.announcements ?? []
    readonly property var targets: [{id: 0, name: qsTr("Szybki komunikat z pulpitu")}].concat(announcements)
    readonly property var devices: [{key: "", name: qsTr("Wybierz urządzenie")}]
        .concat(state.devices ?? [])
    readonly property var actions: [
        {key: "announce", name: qsTr("Nadaj wybrany komunikat")},
        {key: "pause", name: qsTr("Pauza muzyki")},
        {key: "resume", name: qsTr("Wznów muzykę")}
    ]
    property int announcementId: 0
    property int mappingId: 0
    property int targetId: 0
    readonly property bool learning: !!state.learning
    onLearningChanged: {
        if (!learning && state.editResult === "binding_saved")
            editMapping(null)
    }

    function actionLabel(key: string): string {
        return actions.find(item => item.key === key)?.name ?? ""
    }

    function targetLabel(key: int): string {
        return targets.find(item => item.id === key)?.name ?? ""
    }

    function editMapping(row: var): void {
        mappingId = row?.id ?? 0
        if (row)
            controls.selectDevice(row.device)
        signalType.currentIndex = row?.family === 176 ? 1 : 0
        channel.value = row?.channel ?? 1
        number.value = row?.number ?? 0
        action.currentIndex = Math.max(0, actions.findIndex(item => item.key === row?.action))
        targetId = row?.target ?? 0
    }

    StudioHeading {
        Layout.fillWidth: true
        title: qsTr("Nagrane komunikaty")
        theme: view.theme
        shape: 8
    }

    Label {
        color: view.theme.secondaryInk
        text: qsTr("Szybki komunikat na pulpicie: %1")
            .arg(view.state.announcement || qsTr("brak przypisania"))
        textFormat: Text.PlainText
    }

    ComboBox {
        id: announcement
        Layout.fillWidth: true
        model: view.announcements
        textRole: "name"
        valueRole: "id"
        currentIndex: view.announcements.findIndex(item => item.id === view.announcementId)
        displayText: currentIndex < 0 ? qsTr("Wybierz nagranie") : currentText
        Accessible.name: qsTr("Zapisane nagrania")
        onActivated: function(index) {
            view.announcementId = view.announcements[index].id
            announcementName.text = view.announcements[index].name
        }
    }

    Label {
        readonly property string preparation: view.announcements[announcement.currentIndex]?.status ?? ""
        visible: text.length > 0
        color: view.theme.secondaryInk
        text: preparation === "ready" ? qsTr("Nagranie gotowe")
            : preparation === "pending" || preparation === "working" ? qsTr("Przygotowanie w toku")
            : preparation ? qsTr("Nagranie niedostępne. Sprawdź bibliotekę.") : ""
    }

    TextField {
        id: announcementName
        Layout.fillWidth: true
        placeholderText: qsTr("Nazwa komunikatu")
        Accessible.name: placeholderText
        maximumLength: 240
        enabled: view.editable
    }

    Flow {
        Layout.fillWidth: true
        spacing: 8
        ActionButton {
            objectName: "chooseAnnouncementButton"
            theme: view.theme
            text: qsTr("Dodaj z MP3 lub WAV")
            enabled: view.editable
            onClicked: view.controls.chooseAnnouncement(announcementName.text)
        }
        ActionButton {
            theme: view.theme
            text: qsTr("Zmień nazwę")
            enabled: view.editable && announcement.currentIndex >= 0
                && announcementName.text.trim().length > 0
            onClicked: view.controls.renameAnnouncement(view.announcementId, announcementName.text)
        }
        ActionButton {
            theme: view.theme
            text: qsTr("Ustaw jako szybki")
            enabled: view.editable && announcement.currentIndex >= 0
                && view.state.quickId !== view.announcementId
            onClicked: view.controls.setQuick(view.announcementId)
        }
        ActionButton {
            theme: view.theme
            text: qsTr("Nadaj wybrany")
            enabled: view.editable && announcement.currentIndex >= 0
            onClicked: view.controls.sendSelectedAnnouncement(view.announcementId)
        }
        ActionButton {
            theme: view.theme
            text: qsTr("Usuń komunikat")
            enabled: view.editable && announcement.currentIndex >= 0
            onClicked: {
                view.controls.removeAnnouncement(view.announcementId)
                view.announcementId = 0
                announcementName.clear()
            }
        }
    }

    StudioHeading {
        Layout.fillWidth: true
        title: qsTr("Przypisania MIDI")
        theme: view.theme
        shape: 11
    }

    Label {
        visible: !(view.state.mappings ?? []).length
        text: qsTr("Brak zapisanych przypisań.")
        color: view.theme.secondaryInk
    }

    Repeater {
        model: view.state.mappings ?? []
        delegate: RowLayout {
            id: bindingRow
            required property var modelData
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                color: view.theme.ink
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                text: qsTr("%1 · kanał %2 · %3 %4 · %5")
                    .arg(bindingRow.modelData.deviceName).arg(bindingRow.modelData.channel)
                    .arg(bindingRow.modelData.family === 144 ? qsTr("Nuta") : qsTr("CC"))
                    .arg(bindingRow.modelData.number).arg(view.actionLabel(bindingRow.modelData.action))
                    + (bindingRow.modelData.action === "announce"
                       ? " · " + view.targetLabel(bindingRow.modelData.target) : "")
            }
            ActionButton {
                theme: view.theme
                text: qsTr("Edytuj")
                enabled: !!view.state.configured && !view.state.learning
                onClicked: view.editMapping(bindingRow.modelData)
            }
            ActionButton {
                theme: view.theme
                text: qsTr("Usuń")
                enabled: !!view.state.configured && !view.state.learning
                onClicked: {
                    const identifier = bindingRow.modelData.id
                    if (view.mappingId === identifier)
                        view.editMapping(null)
                    view.controls.removeMapping(identifier)
                }
            }
        }
    }

    Label {
        text: view.mappingId ? qsTr("Edycja przypisania") : qsTr("Nowe przypisanie")
        color: view.theme.ink
        font.bold: true
    }

    ComboBox {
        id: device
        objectName: "midiInput"
        Layout.fillWidth: true
        model: view.devices
        textRole: "name"
        valueRole: "key"
        currentIndex: Math.max(0, view.devices.findIndex(item => item.key === (view.state.device ?? "")))
        enabled: !!view.state.configured && !view.state.learning
        Accessible.name: qsTr("Urządzenie wejściowe MIDI")
        onActivated: function(index) { view.controls.selectDevice(view.devices[index].key) }
    }

    RowLayout {
        Layout.fillWidth: true
        enabled: !!view.state.configured && !view.state.learning
        ComboBox {
            id: signalType
            model: [qsTr("Nuta"), qsTr("CC")]
            Accessible.name: qsTr("Rodzaj sygnału MIDI")
        }
        Label { text: qsTr("Kanał"); color: view.theme.ink }
        SpinBox {
            id: channel
            from: 1
            to: 16
            editable: true
            Accessible.name: qsTr("Kanał MIDI")
        }
        Label { text: qsTr("Numer"); color: view.theme.ink }
        SpinBox {
            id: number
            from: 0
            to: 127
            editable: true
            Accessible.name: qsTr("Numer nuty lub CC")
        }
    }

    ComboBox {
        id: action
        Layout.fillWidth: true
        model: view.actions
        textRole: "name"
        valueRole: "key"
        enabled: !!view.state.configured && !view.state.learning
        Accessible.name: qsTr("Akcja przypisania MIDI")
    }

    ComboBox {
        id: target
        Layout.fillWidth: true
        model: view.targets
        textRole: "name"
        valueRole: "id"
        visible: action.currentValue === "announce"
        enabled: !!view.state.configured && !view.state.learning
        currentIndex: Math.max(0, view.targets.findIndex(item => item.id === view.targetId))
        Accessible.name: qsTr("Komunikat przypisania MIDI")
        onActivated: function(index) { view.targetId = view.targets[index].id }
    }

    Flow {
        Layout.fillWidth: true
        spacing: 8
        ActionButton {
            objectName: "midiLearn"
            theme: view.theme
            enabled: !!view.state.configured
                && (view.state.learning || view.state.midiStatus === "connected")
            text: view.state.learning ? qsTr("Anuluj naukę") : qsTr("Naucz sygnału i zapisz")
            onClicked: view.controls.learnMapping(
                view.mappingId, device.currentValue, action.currentValue,
                target.visible ? target.currentValue : 0)
        }
        ActionButton {
            theme: view.theme
            enabled: !!view.state.configured && !!device.currentValue && !view.state.learning
            text: qsTr("Zapisz przypisanie")
            onClicked: {
                if (view.controls.saveMapping(view.mappingId, device.currentValue,
                        signalType.currentIndex === 0 ? 144 : 176, channel.value, number.value,
                        action.currentValue, target.visible ? target.currentValue : 0))
                    view.editMapping(null)
            }
        }
        ActionButton {
            theme: view.theme
            visible: view.mappingId > 0
            enabled: !view.state.learning
            text: qsTr("Nowe przypisanie")
            onClicked: view.editMapping(null)
        }
    }

    Label {
        Layout.fillWidth: true
        color: view.theme.secondaryInk
        wrapMode: Text.Wrap
        text: view.state.learning ? qsTr("Naciśnij przycisk na kontrolerze. Nauka nie uruchamia emisji.")
            : view.state.midiStatus === "error" ? qsTr("Nie można odczytać wejścia MIDI.")
            : view.state.midiStatus === "missing" ? qsTr("Wybrane urządzenie jest niedostępne.")
            : view.state.midiStatus === "connected" ? qsTr("Urządzenie połączone.") : ""
        visible: text.length > 0
    }

    Label {
        Layout.fillWidth: true
        color: view.theme.ink
        wrapMode: Text.Wrap
        visible: text.length > 0
        text: view.state.editResult === "preparing" ? qsTr("Trwa import nagrania.")
            : view.state.editResult === "storage_error" ? qsTr("Nie można zapisać ustawienia.")
            : view.state.editResult === "import_failed" ? qsTr("Nie można zaimportować nagrania.")
            : view.state.editResult === "queue_full" ? qsTr("Kolejka operacji jest pełna.")
            : view.state.editResult === "binding_saved" ? qsTr("Zapisano przypisanie MIDI.")
            : view.state.editResult === "duplicate_mapping"
                ? qsTr("Ten sygnał jest już przypisany na tym urządzeniu.")
            : view.state.editResult === "mapping_changed"
                ? qsTr("Przypisanie lub nagranie jest już niedostępne.") : ""
    }

    Label {
        Layout.fillWidth: true
        color: view.theme.warning
        wrapMode: Text.Wrap
        visible: text.length > 0
        text: view.state.actionResult === "unavailable" ? qsTr("Nagranie nie jest gotowe.")
            : view.state.actionResult === "unassigned" ? qsTr("Wybierz zapisane nagranie.")
            : view.state.actionResult === "outside"
                ? qsTr("Komunikat jest dostępny podczas uprawnionej przerwy.")
            : view.state.actionResult === "too_long"
                ? qsTr("Nagranie nie zmieści się przed końcem emisji.")
            : view.state.actionResult === "switch_failed"
                ? qsTr("Nie udało się bezpiecznie przełączyć odtwarzania.")
            : view.state.actionResult === "storage_error" ? qsTr("Błąd odczytu danych nagrania.") : ""
    }
}

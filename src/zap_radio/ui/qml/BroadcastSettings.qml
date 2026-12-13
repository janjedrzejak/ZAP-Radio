pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property Theme theme
    required property var controls
    readonly property var state: controls?.data ?? ({})
    readonly property var devices: [{key: "", name: qsTr("Bez urządzenia")}]
        .concat(state.devices ?? [])
    readonly property int selectedDevice: devices.findIndex(item => item.key === state.device)

    FileDialog {
        id: picker
        title: qsTr("Wybierz nagrany komunikat")
        nameFilters: [qsTr("Nagrania MP3 i WAV (*.mp3 *.wav)")]
        fileMode: FileDialog.OpenFile
        modality: Qt.NonModal
        onAccepted: view.controls.importAnnouncement(selectedFile)
    }

    StudioHeading {
        Layout.fillWidth: true
        title: qsTr("Szybki komunikat")
        theme: view.theme
        shape: 8
    }

    Label {
        Layout.fillWidth: true
        color: view.theme.secondaryInk
        text: view.state.announcement || qsTr("Brak przypisanego nagrania")
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }

    Flow {
        Layout.fillWidth: true
        spacing: 8
        ActionButton {
            theme: view.theme
            text: qsTr("Wybierz MP3 lub WAV")
            enabled: view.state.configured ?? false
            onClicked: picker.open()
        }
        ActionButton {
            theme: view.theme
            text: qsTr("Usuń przypisanie")
            enabled: !!view.state.announcement && !!view.state.configured
            onClicked: view.controls.clearAnnouncement()
        }
    }

    StudioHeading {
        Layout.fillWidth: true
        title: qsTr("Wejście USB MIDI")
        theme: view.theme
        shape: 11
    }

    ComboBox {
        objectName: "midiInput"
        Layout.fillWidth: true
        model: view.devices
        textRole: "name"
        valueRole: "key"
        currentIndex: view.selectedDevice
        displayText: currentIndex < 0 && view.state.device
            ? qsTr("Zapisane urządzenie jest niedostępne") : currentText
        enabled: view.state.configured ?? false
        Accessible.name: qsTr("Urządzenie wejściowe MIDI")
        onActivated: function(index) { view.controls.selectDevice(view.devices[index].key) }
    }

    ActionButton {
        objectName: "midiLearn"
        theme: view.theme
        enabled: view.state.midiStatus === "connected"
        text: view.state.learning ? qsTr("Anuluj przypisywanie") : qsTr("Przypisz przycisk")
        onClicked: view.controls.learnButton()
    }

    Label {
        Layout.fillWidth: true
        color: view.theme.secondaryInk
        wrapMode: Text.Wrap
        readonly property var binding: view.state.binding ?? ({})
        text: view.state.learning ? qsTr("Naciśnij przycisk na kontrolerze.")
            : view.state.midiStatus === "error" ? qsTr("Nie można odczytać wejścia MIDI.")
            : view.state.midiStatus === "missing" ? qsTr("Kontroler odłączony lub niedostępny.")
            : view.state.midiStatus !== "connected" ? qsTr("Wejście MIDI wyłączone.")
            : !binding.family ? qsTr("Urządzenie połączone. Brak przypisania.")
            : (binding.family === "note" ? qsTr("Nuta %1, kanał %2") : qsTr("CC %1, kanał %2"))
                .arg(binding.control).arg(binding.channel)
                + (view.state.armed ? qsTr(" · gotowy") : qsTr(" · oczekiwanie na zwolnienie"))
    }

    Label {
        Layout.fillWidth: true
        color: view.theme.warning
        wrapMode: Text.Wrap
        visible: text.length > 0
        text: view.state.editResult === "preparing" ? qsTr("Trwa przygotowanie nagrania.")
            : view.state.editResult === "storage_error" ? qsTr("Nie można zapisać ustawienia.")
            : view.state.editResult === "import_failed" ? qsTr("Nie można zaimportować nagrania.")
            : view.state.editResult === "queue_full" ? qsTr("Kolejka operacji jest pełna.")
            : view.state.editResult === "binding_saved" ? qsTr("Zapisano przypisanie MIDI.") : ""
    }
}

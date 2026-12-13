pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Frame {
    id: guide
    objectName: "tutorialCard"
    required property Theme theme
    required property int page
    required property var targets
    required property bool automationEnabled
    required property Item highlightLayer
    required property Item viewport
    required property Item scrolledContent
    property bool offer: false
    property int stepIndex: -1
    signal showStep(int page, bool showAutomation)
    signal revealTarget(Item item)
    signal dismissed()

    readonly property var steps: [
        { page: 3, key: "output", title: qsTr("Wybierz wyjście dźwięku"),
          text: qsTr("Rozwiń pole i wybierz urządzenie podłączone do nagłośnienia.") },
        { page: 3, key: "outputStatus", title: qsTr("Sprawdź połączenie"),
          text: qsTr("Sprawdź komunikat pod listą. Jeśli wyjście jest niedostępne, sprawdź połączenie i wybierz urządzenie ponownie.") },
        { page: 2, key: "importFiles", title: qsTr("Dodaj muzykę"),
          text: qsTr("Wskaż pliki MP3 lub WAV albo użyj „Importuj folder”. Poczekaj, aż wybrane utwory otrzymają stan „Gotowy”.") },
        { page: 2, key: "playlist", title: qsTr("Utwórz playlistę"),
          text: qsTr("Wpisz nazwę i wybierz „Utwórz”. Wskaż playlistę z listy, a potem przy gotowych utworach wybierz „Dodaj do playlisty”.") },
        { page: 1, key: "schedule", title: qsTr("Zaplanuj przerwę"),
          text: qsTr("Wybierz dzień i kliknij „Dodaj przerwę”. Wpisz nazwę, początek i koniec, wybierz playlistę i zapisz przerwę.") },
        { page: 3, key: "mute", title: qsTr("Przygotuj odsłuch"),
          text: qsTr("Sprawdź, czy można bezpiecznie wykonać próbę na wybranym wyjściu. Jeśli MUTE jest włączone, wyłącz je przed próbą."),
          operatingText: qsTr("Wyłączenie MUTE może przywrócić dźwięk trwającej emisji. Jeśli chcesz wykonać próbę, najpierw wstrzymaj automatyzację na pulpicie.") },
        { page: 3, key: "calibration", title: qsTr("Skalibruj głośność"),
          text: qsTr("Ustaw niski poziom próbny i wybierz „Odtwórz sygnał (5 s)”. Gdy poziom będzie odpowiedni, wybierz „Zapisz limit”."),
          operatingText: qsTr("Tutaj ustawisz poziom próbny i zapiszesz limit. Przed ponowną kalibracją wstrzymaj automatyzację na pulpicie.") },
        { page: 0, key: "stop", automation: true, title: qsTr("Sprawdź STOP awaryjny"),
          text: qsTr("W panelu Automatyzacja wybierz „Sprawdź STOP (10 s)”. Gdy usłyszysz sygnał próby, naciśnij „STOP awaryjny”. Po zaliczeniu próby wybierz „Zwolnij blokadę”."),
          operatingText: qsTr("STOP jest dostępny na każdym ekranie. Aby powtórzyć próbę, wstrzymaj automatyzację i otwórz panel Automatyzacja.") },
        { page: 0, key: "consent", automation: true, title: qsTr("Zdecyduj o automatyzacji"),
          text: qsTr("Gdy wszystkie warunki są spełnione i chcesz rozpocząć emisję, zaznacz zgodę i wybierz „Włącz automatyzację”. Jeśli trwa uprawniona przerwa, muzyka może zacząć grać od razu."),
          operatingText: qsTr("Automatyzacja jest już włączona. Jej stan i przycisk wstrzymania są dostępne na pulpicie.") }
    ]
    readonly property bool active: stepIndex >= 0
    readonly property var step: active ? steps[stepIndex] : null
    readonly property Item activeTarget: step?.page === page && targets[step.key]?.visible
        ? targets[step.key] : null
    readonly property bool insideViewport: isDescendant(activeTarget, scrolledContent)
    readonly property point scrolledTargetOffset: insideViewport
        ? positionIn(activeTarget, scrolledContent) : Qt.point(0, 0)

    visible: offer || active
    padding: 10
    background: StudioSurface { theme: guide.theme; accented: true }
    Keys.onEscapePressed: guide.finish()

    Component.onCompleted: if (offer) Qt.callLater(guide.focusPrimary)
    onActiveTargetChanged: Qt.callLater(guide.revealActiveTarget)
    onScrolledTargetOffsetChanged: if (insideViewport) Qt.callLater(guide.revealActiveTarget)
    onHeightChanged: if (active) Qt.callLater(guide.revealActiveTarget)

    function isDescendant(item: Item, ancestor: Item): bool {
        for (let node = item; node; node = node.parent)
            if (node === ancestor)
                return true
        return false
    }

    // The setup controls use position-only layouts. Reading each position
    // keeps the outline synchronized with the layout and Flickable scrolling.
    function positionIn(item: Item, ancestor: Item): point {
        let x = 0
        let y = 0
        for (let node = item; node && node !== ancestor; node = node.parent) {
            x += node.x
            y += node.y
        }
        return Qt.point(x, y)
    }

    function revealActiveTarget(): void {
        if (activeTarget)
            revealTarget(activeTarget)
    }

    function goTo(index: int): void {
        stepIndex = index
        showStep(step.page, step.automation ?? false)
        Qt.callLater(revealActiveTarget)
        Qt.callLater(focusPrimary)
    }

    function focusPrimary(): void {
        if (visible)
            proceed.forceActiveFocus(Qt.OtherFocusReason)
    }

    function start(): void {
        offer = false
        goTo(0)
    }

    function finish(): void {
        offer = false
        stepIndex = -1
        dismissed()
    }

    Item {
        id: highlightBounds
        parent: guide.highlightLayer
        visible: !!guide.activeTarget
        clip: true
        readonly property point origin: guide.insideViewport
            ? guide.positionIn(guide.viewport, guide.highlightLayer.parent) : Qt.point(0, 0)
        readonly property point targetOffset:
            guide.positionIn(guide.activeTarget, guide.highlightLayer.parent)
        x: origin.x
        y: origin.y
        width: guide.insideViewport ? guide.viewport.width : guide.highlightLayer.width
        height: guide.insideViewport ? guide.viewport.height : guide.highlightLayer.height

        Rectangle {
            objectName: "tutorialHighlight"
            x: highlightBounds.targetOffset.x - highlightBounds.x - 3
            y: highlightBounds.targetOffset.y - highlightBounds.y - 3
            width: (guide.activeTarget?.width ?? 0) + 6
            height: (guide.activeTarget?.height ?? 0) + 6
            radius: 5
            color: "transparent"
            border.width: 3
            border.color: guide.theme.accent
            Accessible.ignored: true
        }
    }

    contentItem: ColumnLayout {
        spacing: 5

        Label {
            Layout.fillWidth: true
            text: guide.active ? qsTr("%1 z %2 · %3")
                .arg(guide.stepIndex + 1).arg(guide.steps.length).arg(guide.step.title)
                : qsTr("Pierwsze uruchomienie ZAP Radio")
            font.bold: true
            font.pixelSize: 16
            color: guide.theme.ink
            wrapMode: Text.Wrap
            Accessible.role: Accessible.Heading
        }

        Label {
            id: instruction
            Layout.fillWidth: true
            text: guide.active
                ? (guide.automationEnabled && guide.step.operatingText
                   ? guide.step.operatingText : guide.step.text)
                : qsTr("Samouczek pokaże, jak przygotować muzykę i bezpiecznie włączyć emisję. Możesz do niego wrócić z menu bocznego.")
            color: guide.theme.ink
            wrapMode: Text.Wrap
        }

        Flow {
            Layout.fillWidth: true
            spacing: 6

            ActionButton {
                objectName: "tutorialBack"
                theme: guide.theme
                text: qsTr("Wstecz")
                visible: guide.active
                enabled: guide.stepIndex > 0
                onClicked: guide.goTo(guide.stepIndex - 1)
            }
            ActionButton {
                id: proceed
                objectName: "tutorialNext"
                theme: guide.theme
                primaryAction: true
                text: !guide.active ? qsTr("Rozpocznij samouczek")
                    : guide.stepIndex + 1 === guide.steps.length ? qsTr("Gotowe") : qsTr("Dalej")
                Accessible.description: instruction.text
                onClicked: {
                    if (!guide.active)
                        guide.start()
                    else if (guide.stepIndex + 1 === guide.steps.length)
                        guide.finish()
                    else
                        guide.goTo(guide.stepIndex + 1)
                }
            }
            ActionButton {
                objectName: "tutorialShowStep"
                theme: guide.theme
                visible: guide.active && guide.page !== guide.step.page
                text: qsTr("Pokaż na ekranie")
                onClicked: guide.goTo(guide.stepIndex)
            }
            ActionButton {
                objectName: "tutorialExit"
                theme: guide.theme
                text: guide.active ? qsTr("Zakończ samouczek") : qsTr("Pomiń")
                onClicked: guide.finish()
            }
        }
    }
}

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls

Item {
    id: view
    required property Theme theme
    required property var samples
    required property string state
    required property real played
    required property real cutoff
    implicitHeight: 76
    Accessible.name: qsTr("Przebieg amplitudy bieżącego utworu")
    Accessible.description: qsTr("Skala dopasowana do szczytu tego utworu.")
    onSamplesChanged: plot.requestPaint()
    onPlayedChanged: plot.requestPaint()
    onCutoffChanged: plot.requestPaint()
    Connections {
        target: view.theme
        function onDarkChanged() { plot.requestPaint() }
    }

    Rectangle {
        anchors.fill: parent
        color: view.theme.well
        border.color: view.theme.separator
        radius: 5
    }
    Canvas {
        id: plot
        anchors.fill: parent
        anchors.margins: 5
        visible: view.state === "ready"
        onVisibleChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            const center = height / 2
            const bins = view.samples.length / 2
            if (bins === 0)
                return
            if (view.cutoff >= 0) {
                ctx.fillStyle = Qt.rgba(view.theme.warning.r, view.theme.warning.g,
                                        view.theme.warning.b, 0.15)
                ctx.fillRect(view.cutoff * width, 0, width * (1 - view.cutoff), height)
            }
            ctx.strokeStyle = view.theme.border
            ctx.beginPath()
            ctx.moveTo(0, center)
            ctx.lineTo(width, center)
            ctx.stroke()
            let peak = 8192
            for (const sample of view.samples)
                peak = Math.max(peak, Math.abs(sample))
            const scale = 0.84 * center / peak
            ctx.lineWidth = Math.max(1, width / bins * 0.62)
            ctx.lineCap = "round"
            for (let bin = 0; bin < bins; bin++) {
                const fraction = (bin + 0.5) / bins
                const x = fraction * width
                const low = view.samples[bin * 2] * scale
                const high = view.samples[bin * 2 + 1] * scale
                ctx.strokeStyle = fraction < view.played ? view.theme.accent : view.theme.secondaryInk
                ctx.beginPath()
                ctx.moveTo(x, center - high)
                ctx.lineTo(x, center - low + 0.5)
                ctx.stroke()
            }
            function mark(fraction, color) {
                const x = Math.min(width - 1, fraction * width)
                ctx.fillStyle = color
                ctx.fillRect(x, 0, 2, height)
            }
            if (view.played >= 0)
                mark(view.played, view.theme.ink)
            if (view.cutoff >= 0) {
                ctx.fillStyle = view.theme.warning
                const x = Math.min(width - 1, view.cutoff * width)
                for (let y = 0; y < height; y += 7)
                    ctx.fillRect(x, y, 2, 4)
            }
        }
    }
    Label {
        anchors.centerIn: parent
        visible: view.state !== "ready"
        color: view.theme.secondaryInk
        text: view.state === "processing" ? qsTr("Odczyt przebiegu…")
              : view.state === "unavailable" ? qsTr("Przebieg niedostępny")
              : qsTr("Brak bieżącego utworu")
    }
}

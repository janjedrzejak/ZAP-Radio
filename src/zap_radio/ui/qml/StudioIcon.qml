pragma ComponentBehavior: Bound

import QtQuick

Canvas {
    id: icon
    required property int shape
    required property color ink
    implicitWidth: 20
    implicitHeight: 20
    Accessible.ignored: true
    onInkChanged: requestPaint()
    onShapeChanged: requestPaint()
    onPaint: {
        const c = getContext("2d")
        c.reset()
        c.scale(width / 24, height / 24)
        c.strokeStyle = ink
        c.lineWidth = 1.65
        c.lineCap = "round"
        c.lineJoin = "round"
        function line(points) {
            c.moveTo(points[0], points[1])
            for (let i = 2; i < points.length; i += 2)
                c.lineTo(points[i], points[i + 1])
        }
        c.beginPath()
        switch (shape) {
        case 0:
            line([2, 11, 12, 3, 22, 11])
            line([5, 9, 5, 21, 10, 21, 10, 15, 14, 15, 14, 21, 19, 21, 19, 9])
            break
        case 1:
            c.rect(3, 6, 18, 15)
            line([7, 3, 7, 8])
            line([17, 3, 17, 8])
            line([3, 11, 21, 11])
            line([7, 15, 11, 15])
            break
        case 2:
            line([9, 18, 9, 6, 21, 3, 21, 15])
            line([9, 10, 21, 7])
            c.moveTo(9, 18)
            c.ellipse(3, 16, 6, 4)
            c.moveTo(21, 15)
            c.ellipse(15, 13, 6, 4)
            break
        case 3:
            line([3, 5, 8, 5, 8, 3, 8, 7, 8, 5, 21, 5])
            line([3, 12, 16, 12, 16, 10, 16, 14, 16, 12, 21, 12])
            line([3, 19, 10, 19, 10, 17, 10, 21, 10, 19, 21, 19])
            break
        case 4:
            c.rect(5, 3, 14, 18)
            line([8, 8, 16, 8])
            line([8, 12, 16, 12])
            line([8, 16, 14, 16])
            break
        case 5:
            c.arc(12, 12, 4, 0, Math.PI * 2)
            line([8, 3, 9, 6, 15, 6, 16, 3, 21, 7, 19, 10, 19, 14,
                  21, 17, 16, 21, 15, 18, 9, 18, 8, 21, 3, 17, 5, 14,
                  5, 10, 3, 7, 8, 3])
            break
        }
        c.stroke()
    }
}

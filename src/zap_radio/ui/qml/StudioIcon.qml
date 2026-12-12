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
        case 6:
            c.arc(12, 12, 9.5, 0, Math.PI * 2)
            line([12, 5, 12, 12, 16, 14])
            break
        case 7:
            line([4, 3, 20, 3])
            line([4, 21, 20, 21])
            line([6, 3, 6, 6, 12, 12, 18, 18, 18, 21])
            line([18, 3, 18, 6, 12, 12, 6, 18, 6, 21])
            break
        case 8:
            line([7, 4, 21, 12, 7, 20, 7, 4])
            break
        case 9:
        case 10:
            line([3, 9, 7, 9, 12, 5, 12, 19, 7, 15, 3, 15, 3, 9])
            if (shape === 9) {
                c.moveTo(15, 8)
                c.quadraticCurveTo(20, 12, 15, 16)
                c.moveTo(18, 5)
                c.quadraticCurveTo(25, 12, 18, 19)
            } else {
                line([16, 9, 22, 15])
                line([22, 9, 16, 15])
            }
            break
        case 11:
            line([12, 2, 20, 6, 20, 12, 17, 18, 12, 22, 7, 18, 4, 12, 4, 6, 12, 2])
            line([8, 12, 11, 15, 16, 9])
            break
        case 12:
            line([2, 12, 5, 12, 5, 8, 5, 16])
            line([9, 5, 9, 19])
            line([13, 2, 13, 22])
            line([17, 6, 17, 18])
            line([21, 9, 21, 15])
            break
        case 13:
            c.arc(12, 8, 2, 0, 2 * Math.PI)
            line([12, 11, 12, 22])
            c.moveTo(8, 4)
            c.quadraticCurveTo(4, 8, 8, 12)
            c.moveTo(16, 4)
            c.quadraticCurveTo(20, 8, 16, 12)
            c.moveTo(5, 1)
            c.quadraticCurveTo(0, 8, 5, 15)
            c.moveTo(19, 1)
            c.quadraticCurveTo(24, 8, 19, 15)
            break
        case 14:
            line([12, 3, 22, 20, 2, 20, 12, 3])
            line([12, 9, 12, 14])
            line([12, 17, 12, 17.2])
            break
        case 15:
            line([2, 7, 12, 2, 22, 7, 12, 12, 2, 7])
            line([2, 12, 12, 17, 22, 12])
            line([2, 17, 12, 22, 22, 17])
            break
        case 16:
            c.arc(12, 12, 9, 0, Math.PI * 2)
            line([8, 12, 11, 15, 17, 8])
            break
        case 17:
            c.ellipse(4, 2, 16, 6)
            line([4, 5, 4, 18])
            line([20, 5, 20, 18])
            c.moveTo(4, 12)
            c.bezierCurveTo(4, 16, 20, 16, 20, 12)
            c.moveTo(4, 18)
            c.bezierCurveTo(4, 22, 20, 22, 20, 18)
            break
        case 18:
            line([1, 13, 6, 13, 9, 5, 13, 20, 16, 10, 18, 13, 23, 13])
            break
        case 19:
            c.arc(12, 12, 9, -Math.PI / 3, 4 * Math.PI / 3)
            line([12, 2, 12, 12])
            break
        case 20:
            c.rect(3, 3, 18, 13)
            line([12, 16, 12, 21])
            line([7, 21, 17, 21])
            break
        case 21:
            c.moveTo(4, 14)
            c.arc(12, 11, 8, Math.PI, 0)
            line([4, 11, 4, 18, 8, 18, 8, 12, 4, 12])
            line([20, 11, 20, 18, 16, 18, 16, 12, 20, 12])
            break
        case 22:
            line([3, 19, 3, 15])
            line([8, 19, 8, 11])
            line([13, 19, 13, 7])
            line([18, 19, 18, 3])
            break
        case 23:
            c.moveTo(16, 9)
            c.arc(10, 10, 6, 0, Math.PI * 2)
            line([15, 15, 21, 21])
            break
        case 24:
            c.rect(5, 5, 14, 14)
            break
        case 25:
            line([12, 4, 12, 20])
            line([4, 12, 20, 12])
            break
        case 26:
            line([4, 15, 15, 4, 20, 9, 9, 20, 4, 20, 4, 15])
            line([12, 7, 17, 12])
            break
        case 27:
            line([4, 6, 20, 6])
            line([9, 6, 9, 3, 15, 3, 15, 6])
            line([6, 6, 7, 21, 17, 21, 18, 6])
            line([10, 10, 10, 17])
            line([14, 10, 14, 17])
            break
        }
        c.stroke()
    }
}

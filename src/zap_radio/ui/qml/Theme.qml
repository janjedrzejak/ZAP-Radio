import QtQuick

QtObject {
    required property bool dark
    readonly property color primary: "#32618D"
    readonly property color navy: "#152B43"
    readonly property color neutral: "#858585"
    readonly property color background: dark ? "#111E2E" : "#F3F6FA"
    readonly property color surface: dark ? "#1C3047" : "#FFFFFF"
    readonly property color border: dark ? "#405873" : "#CFDAE6"
    readonly property color ink: dark ? "#F6F9FC" : navy
    readonly property color secondaryInk: dark ? "#CCD9E7" : "#435974"
    readonly property color tagFill: dark ? "#294963" : "#E4EFFA"
    readonly property color tagInk: dark ? "#E3F0FB" : "#203F60"
    readonly property color good: dark ? "#9CE8BB" : "#17633F"
    readonly property color danger: dark ? "#FFB9BB" : "#9E2130"
    readonly property color stopButton: "#B42435"
}

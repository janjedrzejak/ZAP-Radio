import QtQuick

QtObject {
    required property bool dark
    readonly property color primary: dark ? "#007B83" : "#126675"
    readonly property color navy: "#152B43"
    readonly property color rail: dark ? "#101927" : "#E8EFF6"
    readonly property color accent: dark ? "#00D4C7" : "#006C73"
    readonly property color warning: dark ? "#EFB45B" : "#805000"
    readonly property color number: dark ? "#D5FBF9" : "#134C59"
    readonly property color background: dark ? "#0C121C" : "#F3F6FA"
    readonly property color surface: dark ? "#151F2D" : "#FFFFFF"
    readonly property color border: dark ? "#31455B" : "#CFDAE6"
    readonly property color ink: dark ? "#EAF0F7" : navy
    readonly property color secondaryInk: dark ? "#A9BDD0" : "#435974"
    readonly property color tagFill: dark ? "#294963" : "#E4EFFA"
    readonly property color tagInk: dark ? "#E3F0FB" : "#203F60"
    readonly property color good: dark ? "#52D6A9" : "#17633F"
    readonly property color danger: dark ? "#FFB9BB" : "#9E2130"
    readonly property color stopButton: "#B8263B"
}

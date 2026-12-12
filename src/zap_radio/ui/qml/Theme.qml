import QtQuick

QtObject {
    required property bool dark
    readonly property color primary: dark ? "#007B83" : "#126675"
    readonly property color navy: "#152B43"
    readonly property color rail: dark ? "#081827" : "#E8EFF6"
    readonly property color chrome: dark ? "#0B2437" : "#E1EFF6"
    readonly property color stage: dark ? "#081522" : "#EDF4F8"
    readonly property color panelTop: dark ? "#16354B" : "#FFFFFF"
    readonly property color panel: dark ? "#0B2031" : "#F2F8FC"
    readonly property color well: dark ? "#081927" : "#F7FBFE"
    readonly property color wellBottom: dark ? "#06131F" : "#EAF3F8"
    readonly property color outline: dark ? "#3D627C" : "#ADC3D1"
    readonly property color separator: dark ? "#233E53" : "#C7D8E4"
    readonly property color actionTop: dark ? "#147F9F" : "#127584"
    readonly property color actionBottom: dark ? "#07516A" : "#0F5260"
    readonly property color controlTop: dark ? "#203E56" : "#FFFFFF"
    readonly property color controlBottom: dark ? "#10293D" : "#E3F0F6"
    readonly property color accent: dark ? "#41DDEB" : "#006C73"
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
    readonly property color stopShade: "#881627"
}

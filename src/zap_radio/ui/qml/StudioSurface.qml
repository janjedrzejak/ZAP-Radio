import QtQuick

Rectangle {
    id: surface
    required property Theme theme
    property bool accented: false
    property bool inset: false

    radius: 8
    color: inset ? theme.well : theme.panel
    border.color: accented ? theme.accent : theme.outline
    gradient: Gradient {
        GradientStop { position: 0; color: surface.inset ? surface.theme.well : surface.theme.panelTop }
        GradientStop { position: 1; color: surface.inset ? surface.theme.wellBottom : surface.theme.panel }
    }
}

import QtQuick
// Every light of the open device as something to point at, press and hear.
Item {
    id: root
    property real mm: 1
    property var covered: []        // lights to outline
    signal pressed(int light, bool more, real x, real y)
    Accessible.role: Accessible.Grouping; Accessible.name: "Lights of " + D.page.name
    Repeater {
        model: D.spotsOfPage
        Item {
            id: spot
            required property var modelData
            readonly property bool on: root.covered.indexOf(modelData.light) >= 0
            x: (modelData.x + .7) * root.mm; y: (modelData.y + .7) * root.mm; width: (modelData.w - 1.4) * root.mm; height: (modelData.h - 1.4) * root.mm
            Accessible.role: Accessible.Button; Accessible.name: modelData.name; Accessible.selected: on
            Accessible.onPressAction: root.pressed(modelData.light, false, modelData.x + modelData.w / 2, modelData.y + modelData.h / 2)
            Rectangle { anchors.fill: parent; radius: 3 * root.mm; color: tap.pressed ? "#38ffffff" : "transparent"; border.width: spot.on || over.hovered ? 1.8 : 0; border.color: spot.on ? "white" : "#a0ffffff" }
            HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
            TapHandler { id: tap; acceptedModifiers: Qt.KeyboardModifierMask; gesturePolicy: TapHandler.ReleaseWithinBounds
                onTapped: root.pressed(spot.modelData.light, (point.modifiers & (Qt.ShiftModifier | Qt.ControlModifier)) !== 0, spot.modelData.x + spot.modelData.w / 2, spot.modelData.y + spot.modelData.h / 2) }
        }
    }
}

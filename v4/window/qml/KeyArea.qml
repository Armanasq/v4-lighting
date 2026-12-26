import QtQuick
// Every light of the open device as something to point at, press and hear.
Item {
    id: root
    property real mm: 1
    property var covered: []        // lights to outline
    property var marks: []          // for each light a word, shown by a color and a sign too
    property bool acts: true        // false where what lies above handles the mouse, so that it can also drag a frame
    signal pressed(int light, bool more, real x, real y)
    Accessible.role: Accessible.Grouping; Accessible.name: "Lights of " + D.page.name
    Repeater {
        model: D.spotsOfPage
        Item {
            id: spot
            required property var modelData
            readonly property bool on: root.covered.indexOf(modelData.light) >= 0
            readonly property string mark: root.marks[modelData.light] || ""
            readonly property bool wrong: mark === "stuck" || mark === "chatters"
            x: (modelData.x + .7) * root.mm; y: (modelData.y + .7) * root.mm; width: (modelData.w - 1.4) * root.mm; height: (modelData.h - 1.4) * root.mm
            Accessible.role: Accessible.Button; Accessible.name: modelData.name + (mark ? ", " + mark : ""); Accessible.selected: on
            Accessible.onPressAction: root.pressed(modelData.light, false, modelData.x + modelData.w / 2, modelData.y + modelData.h / 2)
            Rectangle { visible: spot.mark !== ""; anchors.fill: parent; radius: 3 * root.mm; color: spot.wrong || spot.mark === "down now" ? "#40ffc46b" : "#1effdf9e"; border.width: spot.mark === "down now" ? 3.6 * root.mm : 1.5; border.color: spot.wrong ? T.warn : T.lamp }
            Loader { active: spot.wrong || spot.mark === "arrived"; anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 2; sourceComponent: Icon { size: Math.min(14, 8 * root.mm); name: spot.wrong ? "triangle-alert" : "check"; ink: spot.wrong ? T.warn : T.lamp } }
            Rectangle { anchors.fill: parent; radius: 3 * root.mm; color: tap.pressed ? "#38ffffff" : "transparent"; border.width: spot.on || over.hovered ? 1.8 : 0; border.color: spot.on ? "white" : "#a0ffffff" }
            HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
            TapHandler { id: tap; enabled: root.acts; acceptedModifiers: Qt.KeyboardModifierMask; gesturePolicy: TapHandler.ReleaseWithinBounds
                onTapped: root.pressed(spot.modelData.light, (point.modifiers & (Qt.ShiftModifier | Qt.ControlModifier)) !== 0, spot.modelData.x + spot.modelData.w / 2, spot.modelData.y + spot.modelData.h / 2) }
        }
    }
}

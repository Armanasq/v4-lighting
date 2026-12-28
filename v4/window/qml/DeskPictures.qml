import QtQuick
// The frames of the pictures on the desk: move, turn and pull them. All places come from W in mm; page turns them into pixels.
Item {
    id: root
    required property var page
    readonly property var one: J.one
    property string what: ""            // move, turn or pull, while the mouse does it
    readonly property bool pulling: what !== "" || hand.pressed
    readonly property string help: one.id < 0 ? "Choose a picture on the right, and it lies here under the lights" : "Drag it to move it, a side or corner to size it. Arrow keys move it by 1 mm, with Shift by 10"
    function way(e) { const by = e.modifiers & Qt.ShiftModifier ? 10 : 1, to = {[Qt.Key_Left]: [-by, 0], [Qt.Key_Right]: [by, 0], [Qt.Key_Up]: [0, -by], [Qt.Key_Down]: [0, by]}[e.key]; return e.modifiers & Qt.ControlModifier ? undefined : to }
    function to(item, e) { const at = item.mapToItem(root, e.x, e.y); J.drag(page.mx(at.x), page.my(at.y), (e.modifiers & Qt.ShiftModifier) !== 0) }
    function grab(item, e, kind, handle) { const at = item.mapToItem(root, e.x, e.y); what = kind; J.grab(kind, page.mx(at.x), page.my(at.y), handle) }
    function drop() { what = ""; J.drop() }
    focus: true
    Keys.onPressed: e => {
        const to = way(e)
        if (to && one.id >= 0) J.nudge(-1, to[0], to[1])
        else if (e.key === Qt.Key_Delete && one.id >= 0) J.remove()
        else if (!page.moveView(e)) return
        e.accepted = true
    }
    Item {   // nothing of it over the panels
        id: stage
        x: page.stage.x; y: page.stage.y; width: page.stage.width; height: page.stage.height; clip: true
        MouseArea {
            id: hand
            property string hit: ""     // view or, once a picture is under the mouse, picture
            property point from
            property point first
            anchors.fill: parent; acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
            onPressed: e => {
                root.forceActiveFocus(Qt.MouseFocusReason)
                from = Qt.point(e.x, e.y); first = page.mid
                const id = e.button === Qt.LeftButton ? J.at(page.mx(e.x + stage.x), page.my(e.y + stage.y)) : -1
                hit = id < 0 ? "view" : "picture"
                if (id >= 0 && id !== root.one.id) J.choose(id)
            }
            onPositionChanged: e => {
                const dx = e.x - from.x, dy = e.y - from.y
                if (hit === "view") { page.fitted = ""; page.mid = Qt.point(first.x - dx / page.s, first.y - dy / page.s) }
                else if (root.what) root.to(hand, e)
                else if (Math.hypot(dx, dy) > 4) root.grab(hand, {x: from.x, y: from.y}, "move", -1)
            }
            onReleased: root.drop()
            onCanceled: root.drop()
            onWheel: e => page.zoom(Math.pow(1.0018, e.angleDelta.y), e.x + stage.x, e.y + stage.y)
        }
        Item {
            id: frame
            visible: root.one.id >= 0
            readonly property var one: root.one.id >= 0 ? root.one : {x: 0, y: 0, width: 1, height: 1, angle: 0}
            x: page.px(one.x) - stage.x - width / 2; y: page.py(one.y) - stage.y - height / 2; width: one.width * page.s; height: one.height * page.s; rotation: one.angle
            Rectangle { anchors.fill: parent; anchors.margins: -1; color: "transparent"; border.width: root.activeFocus ? 3 : 2; border.color: T.lamp }
            Rectangle { anchors.fill: parent; anchors.margins: -2; color: "transparent"; border.width: 1; border.color: "#b0101217" }
            Rectangle { x: parent.width / 2 - 1; y: -24; width: 2; height: 24; color: T.lamp }
            component Grip: MouseArea {
                id: grip
                property string name
                property string kind: "pull"
                property int handle: -1
                width: 24; height: 24; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; preventStealing: true; activeFocusOnTab: true
                Accessible.role: Accessible.Button; Accessible.focusable: true; Accessible.name: name + " of " + (root.one.name || "")
                onPressed: e => { forceActiveFocus(Qt.MouseFocusReason); root.grab(grip, e, kind, handle) }
                onPositionChanged: e => { if (pressed) root.to(grip, e) }
                onReleased: root.drop()
                onCanceled: root.drop()
            }
            Repeater {
                model: J.handles
                Grip {
                    required property var modelData
                    required property int index
                    name: modelData.name; handle: index; x: (modelData.a + 1) / 2 * frame.width - 12; y: (modelData.b + 1) / 2 * frame.height - 12
                    Keys.onPressed: e => { const to = root.way(e); if (to) { J.nudge(index, to[0], to[1]); e.accepted = true } }
                    Rectangle { anchors.centerIn: parent; width: 10; height: 10; radius: 2; color: parent.activeFocus || parent.containsMouse ? "#ffffff" : T.lamp; border.width: parent.activeFocus ? 2 : 1; border.color: parent.activeFocus ? T.lamp : "#101217" }
                }
            }
            Grip {
                name: "Turn"; kind: "turn"; x: frame.width / 2 - 12; y: -46
                Keys.onPressed: e => { const by = {[Qt.Key_Left]: -1, [Qt.Key_Down]: -1, [Qt.Key_Right]: 1, [Qt.Key_Up]: 1}[e.key]; if (by && !(e.modifiers & Qt.ControlModifier)) { J.setNumber("angle", "" + (root.one.angle + by * (e.modifiers & Qt.ShiftModifier ? 15 : 1))); e.accepted = true } }
                Rectangle { anchors.fill: parent; anchors.margins: -1; radius: 13; color: "#e6101217"; border.width: parent.activeFocus ? 3 : 2; border.color: T.lamp; Icon { anchors.centerIn: parent; name: "rotate-cw"; size: 14; ink: T.lamp } }
            }
        }
    }
}

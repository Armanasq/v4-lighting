import QtQuick
// Choosing nodes of the net: one by one, with a frame, with a brush or by keyboard.
Item {
    id: root
    required property var page
    property bool painting: false
    readonly property bool pulling: hand.pressed
    focus: true; activeFocusOnTab: visible
    Accessible.role: Accessible.Grouping; Accessible.focusable: true; Accessible.name: G.nodeSays; Accessible.description: (L.light ? "Its color now is " + L.light + ". " : "") + "Arrow keys go from node to node, Space chooses, Shift with an arrow adds"
    Keys.onPressed: e => {
        const way = {[Qt.Key_Left]: [-1, 0], [Qt.Key_Right]: [1, 0], [Qt.Key_Up]: [0, -1], [Qt.Key_Down]: [0, 1]}[e.key]
        if (way) G.goNode(way[0], way[1], (e.modifiers & Qt.ShiftModifier) !== 0)
        else if (e.key === Qt.Key_Space) G.toggleNode()
        else if (!page.moveView(e)) return
        e.accepted = true
    }
    Item {
        id: stage
        x: page.stage.x; y: page.stage.y; width: page.stage.width; height: page.stage.height; clip: true
        Canvas {
            id: marks
            readonly property var mesh: G.mesh
            readonly property var choice: G.choice
            readonly property real s: page.s
            readonly property real side: Math.max(5, Math.min(14, mesh.apart * s * .7))
            x: page.px(mesh.xs[0]) - 10 - stage.x; y: page.py(mesh.ys[0]) - 10 - stage.y; width: K.space.width * s + 20; height: K.space.depth * s + 20
            onChoiceChanged: requestPaint()
            onSChanged: requestPaint()
            onPaint: {
                const c = getContext("2d"), xs = mesh.xs, ys = mesh.ys, n = xs.length
                const at = i => [10 + (xs[i % n] - xs[0]) * s, 10 + (ys[Math.floor(i / n)] - ys[0]) * s]
                c.reset(); c.lineWidth = 2; c.strokeStyle = "#ffffff"; c.fillStyle = "rgba(255,223,158,.35)"
                for (const i of choice.nodes) { const p = at(i); c.fillRect(p[0] - side / 2, p[1] - side / 2, side, side); c.strokeRect(p[0] - side / 2, p[1] - side / 2, side, side) }
                if (choice.at >= 0) { const p = at(choice.at); c.strokeStyle = "#ffdf9e"; c.beginPath(); c.arc(p[0], p[1], 9, 0, 7); c.stroke() }
            }
        }
    }
    MouseArea {
        id: hand
        property string what: ""       // brush, frame, view or, until the mouse has moved, ""
        property point from
        property point last
        property point first
        x: stage.x; y: stage.y; width: stage.width; height: stage.height; acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton; cursorShape: Qt.CrossCursor
        function across(at) { return page.mx(at + x) }
        function down(at) { return page.my(at + y) }
        function paint(e) { G.brush(across(last.x), down(last.y), across(e.x), down(e.y), (e.modifiers & Qt.ShiftModifier) !== 0); last = Qt.point(e.x, e.y) }
        onPressed: e => {
            from = last = Qt.point(e.x, e.y); first = page.mid; what = ""
            root.forceActiveFocus(Qt.MouseFocusReason)
            if (e.button !== Qt.LeftButton) { what = "view"; page.fitted = "" } else if (root.painting) { what = "brush"; paint(e) }
        }
        onPositionChanged: e => {
            if (what === "" && Math.hypot(e.x - from.x, e.y - from.y) > 4) what = "frame"
            if (what === "brush") paint(e)
            else if (what === "view") page.mid = Qt.point(first.x - (e.x - from.x) / page.s, first.y - (e.y - from.y) / page.s)
        }
        onReleased: e => {
            const more = (e.modifiers & Qt.ShiftModifier) !== 0
            if (what === "frame") G.pickFrame(across(from.x), down(from.y), across(e.x), down(e.y), more)
            else if (what === "") G.pick(across(e.x), down(e.y), more)
            what = ""
        }
        onCanceled: what = ""
        onWheel: e => page.zoom(Math.pow(1.0018, e.angleDelta.y), e.x + x, e.y + y)
        Rectangle {
            visible: hand.what === "frame"; color: "#26ffdf9e"; border.width: 1; border.color: T.lamp
            x: Math.min(hand.mouseX, hand.from.x); y: Math.min(hand.mouseY, hand.from.y); width: Math.abs(hand.mouseX - hand.from.x); height: Math.abs(hand.mouseY - hand.from.y)
        }
    }
}

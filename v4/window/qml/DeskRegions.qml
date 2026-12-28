import QtQuick
import QtQuick.Shapes
// The regions of the desk over its picture: draw, move, turn and pull them. All places come from G in mm; page turns them into pixels.
Item {
    id: root
    required property var page
    readonly property bool pulling: hand.pressed
    readonly property var one: G.one
    readonly property bool drawing: G.tool !== "arrow"
    function px(x) { return page.px(x) }
    function py(y) { return page.py(y) }
    function key(e) {   // whether it was one of these. Rows of the list use it too
        const far = (e.modifiers & Qt.ShiftModifier) !== 0, way = {[Qt.Key_Left]: [-1, 0], [Qt.Key_Right]: [1, 0], [Qt.Key_Up]: [0, -1], [Qt.Key_Down]: [0, 1]}[e.key]
        if (e.modifiers & Qt.ControlModifier) return false
        if (G.tool === "polygon" && (e.key === Qt.Key_Return || e.key === Qt.Key_Enter)) G.close()
        else if (G.tool === "polygon" && e.key === Qt.Key_Backspace) G.undot()
        else if (way && root.one.name && !hand.pressed) G.nudge(way[0], way[1], far)
        else if (e.key === Qt.Key_Delete && root.one.name) { G.remove(); Qt.callLater(root.refocus) }
        else return false
        return true
    }
    function refocus() { const at = handles.itemAt(one.corner >= 0 ? one.corner : -1); (at || root).forceActiveFocus() }   // another number of handles makes all of them anew
    focus: true
    Keys.onPressed: e => { e.accepted = key(e) || page.moveView(e) }
    Item {   // nothing of it over the panels
        id: stage
        x: page.stage.x; y: page.stage.y; width: page.stage.width; height: page.stage.height; clip: true
        Item {
            x: -stage.x; y: -stage.y; width: root.width; height: root.height
            Canvas {   // the net: one small picture instead of an item for each node. A node with a light is a ring, one without a dot
                id: net
                readonly property var mesh: G.mesh
                readonly property real step: mesh.apart * page.s
                readonly property bool main: G.tab === "mesh"
                visible: (mesh.shown || main) && !L.shown && step >= 4; x: root.px(mesh.xs[0]) - 5; y: root.py(mesh.ys[0]) - 5
                width: K.space.width * page.s + 10; height: K.space.depth * page.s + 10
                onMeshChanged: requestPaint()
                onStepChanged: requestPaint()
                onMainChanged: requestPaint()
                onPaint: {
                    const c = getContext("2d"), s = page.s, xs = mesh.xs, ys = mesh.ys, far = xs.length - 1, low = ys.length - 1, r = main && step > 11 ? 3.5 : 2
                    c.reset()
                    c.fillStyle = main ? "rgba(255,255,255,.09)" : "rgba(255,255,255,.055)"
                    for (const x of xs) c.fillRect(5 + (x - xs[0]) * s - .5, 5, 1, (ys[low] - ys[0]) * s)
                    for (const y of ys) c.fillRect(5, 5 + (y - ys[0]) * s - .5, (xs[far] - xs[0]) * s, 1)
                    c.fillStyle = main ? "rgba(255,255,255,.5)" : "rgba(255,255,255,.34)"
                    for (const x of xs) for (const y of ys) c.fillRect(5 + (x - xs[0]) * s - 1, 5 + (y - ys[0]) * s - 1, 2, 2)
                    if (!main) return
                    c.strokeStyle = "#ffdf9e"; c.fillStyle = "#101217"; c.lineWidth = 1.5
                    for (const i of mesh.lit) { c.beginPath(); c.arc(5 + (xs[i % (far + 1)] - xs[0]) * s, 5 + (ys[Math.floor(i / (far + 1))] - ys[0]) * s, r, 0, 7); c.fill(); c.stroke() }
                }
            }
            Repeater {
                model: G.list.length
                Shape {
                    id: shape
                    required property int index
                    property var one: G.list[index] || one
                    visible: one.shown; anchors.fill: parent; preferredRendererType: Shape.CurveRenderer; z: one.chosen ? 1 : 0; opacity: G.tab === "mesh" ? .5 : 1
                    ShapePath {
                        strokeWidth: shape.one.chosen ? 2.5 : 1.5; strokeColor: shape.one.chosen ? T.lamp : shape.one.color; joinStyle: ShapePath.MiterJoin
                        fillColor: Qt.alpha(shape.one.color, shape.one.chosen ? .26 : G.pointed === shape.one.name ? .22 : .16)
                        PathPolyline { path: shape.one.outline.concat([shape.one.outline[0]]).map(p => Qt.point(root.px(p[0]), root.py(p[1]))) }
                    }
                }
            }
            Shape {   // a polygon on its way
                visible: G.points.length > 0; anchors.fill: parent; preferredRendererType: Shape.CurveRenderer; z: 2
                ShapePath {
                    strokeWidth: 2; strokeColor: T.lamp; fillColor: "#1affdf9e"
                    PathPolyline { path: { const all = G.points; return all.map(p => Qt.point(root.px(p[0]), root.py(p[1]))).concat(all.length ? [Qt.point(hand.mouseX + stage.x, hand.mouseY + stage.y)] : []) } }
                }
            }
            Repeater {
                model: G.points.length
                Rectangle { required property int index; readonly property var at: G.points[index] || [0, 0]; z: 3; x: root.px(at[0]) - 5; y: root.py(at[1]) - 5; width: 10; height: 10; radius: index ? 0 : 5; color: index ? T.lamp : "#101217"; border.width: 2; border.color: T.lamp }
            }
            Repeater {   // names, unless a region is too small for one
                model: G.list.length
                Item {
                    id: tag
                    required property int index
                    property var one: G.list[index] || one
                    readonly property real high: root.py(Math.min(...one.outline.map(p => p[1])))
                    readonly property real low: root.py(Math.max(...one.outline.map(p => p[1])))
                    visible: one.shown; z: one.chosen ? 4 : 2; width: name.implicitWidth + 22; height: 26
                    x: Math.max(stage.x + 6, Math.min(root.px(one.x) - width / 2, stage.x + stage.width - width - 6))
                    y: Math.max(stage.y + 62, Math.min(low - high < 90 ? low + 10 : high + 14, stage.y + stage.height - 130))
                    Rectangle { anchors.fill: parent; radius: 13; color: "#f0101217"; border.width: tag.one.chosen ? 2 : 1; border.color: tag.one.chosen ? T.lamp : tag.one.color }
                    Txt { id: name; anchors.centerIn: parent; text: tag.one.name; size: 14; strong: true; color: tag.one.chosen ? T.lamp : T.text }
                }
            }
        }
    }
    component Way: Item {   // how long the desk is
        property string text
        property bool upright: false
        Rectangle { width: parent.upright ? 1 : parent.width; height: parent.upright ? parent.height : 1; color: T.muted }
        Rectangle { x: parent.upright ? -4 : 0; y: parent.upright ? 0 : -4; width: parent.upright ? 9 : 1; height: parent.upright ? 1 : 9; color: T.muted }
        Rectangle { x: parent.upright ? -4 : parent.width - 1; y: parent.upright ? parent.height - 1 : -4; width: parent.upright ? 9 : 1; height: parent.upright ? 1 : 9; color: T.muted }
        Rectangle { anchors.centerIn: parent; width: far.implicitWidth + 16; height: 20; rotation: parent.upright ? -90 : 0; color: T.ground
            Txt { id: far; anchors.centerIn: parent; size: 14; color: T.muted; text: parent.parent.text } }
    }
    readonly property real edgeX: px(-K.space.width / 2)
    readonly property real edgeY: py(-K.space.depth / 2)
    Way { visible: width > 90 && root.edgeX > page.stage.x && y > page.stage.y + 62; x: root.edgeX; y: root.edgeY - 18; width: K.space.width * page.s; height: 1; text: K.space.texts.width + " " + K.unit }
    Way { visible: height > 90 && x > page.stage.x + 8; upright: true; x: root.edgeX - 18; y: root.edgeY; width: 1; height: K.space.depth * page.s; text: K.space.texts.depth + " " + K.unit }
    MouseArea {
        id: hand
        property string what: ""            // draw, dot, move, turn, pull, view or, until the mouse has moved, ""
        property int handle: -1             // under the mouse
        property string hit: ""
        property point from
        property point first
        readonly property bool turning: turner.visible && Math.hypot(mouseX + stage.x - turner.x - 13, mouseY + stage.y - turner.y - 13) < 16
        readonly property real reach: 7 / page.s
        function u(e) { return page.mx(e.x + x) }
        function v(e) { return page.my(e.y + y) }
        visible: G.tab === "regions"; x: stage.x; y: stage.y; width: stage.width; height: stage.height; hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
        cursorShape: what === "view" ? Qt.ClosedHandCursor : root.drawing ? Qt.CrossCursor : turning || handle >= 0 || what === "pull" || what === "turn" ? Qt.PointingHandCursor : G.pointed ? Qt.SizeAllCursor : Qt.ArrowCursor
        onPressed: e => {
            from = Qt.point(e.x, e.y); first = page.mid; what = ""; hit = ""
            root.forceActiveFocus(Qt.MouseFocusReason)
            if (e.button !== Qt.LeftButton) { what = "view"; page.fitted = ""; return }
            if (G.tool === "polygon") { what = "dot"; return }
            if (root.drawing) { what = "draw"; G.grab("draw", u(e), v(e), -1); return }
            handle = G.handleAt(u(e), v(e), 11 / page.s)
            if (turning) { what = "turn"; G.grab("turn", u(e), v(e), -1) }
            else if (handle >= 0) { what = "pull"; G.grab("pull", u(e), v(e), handle) }
            else { hit = G.at(u(e), v(e)); if (hit !== root.one.name) G.choose(hit); else G.chooseHandle(-1) }
        }
        onPositionChanged: e => {
            if (!pressed) { handle = G.handleAt(u(e), v(e), 11 / page.s); G.point(root.drawing ? "" : G.at(u(e), v(e))); return }
            const dx = e.x - from.x, dy = e.y - from.y
            if (what === "" && Math.hypot(dx, dy) > 4) { if (hit) { what = "move"; G.grab("move", page.mx(from.x + x), page.my(from.y + y), -1) } else { what = "view"; page.fitted = "" } }
            if (what === "view") page.mid = Qt.point(first.x - dx / page.s, first.y - dy / page.s)
            else if (what && what !== "dot") G.drag(u(e), v(e), reach, (e.modifiers & Qt.ShiftModifier) !== 0)
        }
        onReleased: e => {
            if (what === "dot") G.dot(u(e), v(e), reach, (e.modifiers & Qt.ShiftModifier) !== 0)
            else if (what && what !== "view") G.drop()
            what = ""; handle = -1
        }
        onCanceled: { G.cancel(); what = "" }
        onExited: G.point("")
        onWheel: e => page.zoom(Math.pow(1.0018, e.angleDelta.y), e.x + x, e.y + y)
    }
    Repeater {   // what can be pulled. Seen and reached by keyboard here, pulled by the mouse area, as this list changes under it
        id: handles
        model: G.tool === "arrow" && hand.what !== "move" && hand.what !== "turn" ? root.one.handles.length : 0
        Item {
            id: spot
            required property int index
            property var one: root.one.handles[index] || one
            readonly property bool extra: one.kind === "add"
            readonly property bool held: root.one.corner === index || activeFocus || hand.handle === index
            x: root.px(one.x) - 12; y: root.py(one.y) - 12; width: 24; height: 24
            visible: x > stage.x - 12 && x < stage.x + stage.width - 12
            activeFocusOnTab: true
            onActiveFocusChanged: if (activeFocus) G.chooseHandle(extra ? -1 : index)
            Keys.onPressed: e => { if (extra && [Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space].indexOf(e.key) >= 0) { e.accepted = true; Qt.callLater(root.refocus); G.addCorner(index - root.one.corners) } }   // the rest goes up to root
            Accessible.role: Accessible.Button; Accessible.focusable: true
            Accessible.name: one.says + " of " + root.one.name + (extra ? "" : ", " + Math.round(one.x) + ", " + Math.round(one.y) + " mm")
            Rectangle {
                anchors.centerIn: parent; width: spot.extra ? 12 : 10; height: width; radius: spot.extra ? 6 : 2; rotation: spot.extra ? 0 : root.one.angle
                color: spot.held ? "#ffffff" : spot.extra ? "#d9101217" : T.lamp; border.width: spot.held ? 2 : 1; border.color: spot.held || spot.extra ? T.lamp : "#101217"
                Rectangle { visible: spot.extra; anchors.centerIn: parent; width: 6; height: 1; color: spot.held ? T.lampInk : T.lamp }
                Rectangle { visible: spot.extra; anchors.centerIn: parent; width: 1; height: 6; color: spot.held ? T.lampInk : T.lamp }
            }
        }
    }
    Rectangle {
        id: turner
        readonly property real way: root.one.name ? root.one.angle * Math.PI / 180 : 0
        readonly property real up: root.one.name ? root.one.depth * page.s / 2 + 28 : 0
        visible: root.one.name !== "" && G.tool === "arrow" && hand.what !== "move" && hand.what !== "pull" && y > stage.y + 50; width: 26; height: 26; radius: 13; color: "#e6101217"; border.width: 2; border.color: T.lamp
        x: root.one.name ? root.px(root.one.x) + Math.sin(way) * up - 13 : 0; y: root.one.name ? root.py(root.one.y) - Math.cos(way) * up - 13 : 0
        Icon { anchors.centerIn: parent; name: "rotate-cw"; size: 14; ink: T.lamp }
    }
}

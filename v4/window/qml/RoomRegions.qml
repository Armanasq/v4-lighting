import QtQuick
import QtQuick.Shapes
// The regions of the room and its net over the picture. V does all the counting in mm; page turns places of the room into pixels.
Item {
    id: root
    required property var page
    readonly property var one: V.one
    readonly property bool main: V.tab === "regions"
    readonly property bool drawing: V.tool !== "arrow"
    property bool framing: false     // the net: pull a frame instead of turning the view
    function key(e) {   // whether it was one of these. Rows of the list use it too
        const far = (e.modifiers & Qt.ShiftModifier) !== 0, turn = Math.round(page.yaw / 90) * 90 * Math.PI / 180
        const way = {[Qt.Key_Left]: [-1, 0, 0], [Qt.Key_Right]: [1, 0, 0], [Qt.Key_Up]: [0, -1, 0], [Qt.Key_Down]: [0, 1, 0], [Qt.Key_PageUp]: [0, 0, 1], [Qt.Key_PageDown]: [0, 0, -1]}[e.key]
        const to = way && [Math.round(way[0] * Math.cos(turn) + way[1] * Math.sin(turn)), Math.round(-way[0] * Math.sin(turn) + way[1] * Math.cos(turn)), way[2]]   // as seen from here
        if (e.modifiers & Qt.ControlModifier) return false
        if (V.tab === "mesh") {
            if (to) V.go(to[0], to[1], to[2], far)
            else if (e.key === Qt.Key_Space) V.toggleNode()
            else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) V.surround()
            else return false
            return true
        }
        if (V.tool === "polygon" && (e.key === Qt.Key_Return || e.key === Qt.Key_Enter)) V.close()
        else if (V.tool === "polygon" && e.key === Qt.Key_Backspace) V.undot()
        else if (to && one.name && !hand.pressed) V.shift(to[0], to[1], to[2], far)
        else if (e.key === Qt.Key_Delete && one.name) { V.remove(); Qt.callLater(root.refocus) }
        else return false
        return true
    }
    function refocus() { (one.corner >= 0 && handles.itemAt(one.corner) || root).forceActiveFocus() }
    function help() {
        if (V.tab === "mesh") return framing ? "Pull a frame. It takes all nodes seen in it, however far away. Shift adds" : "Click nodes, with Shift for more. By keyboard: arrows, Page Up and Down, Space"
        return V.tool === "polygon" ? V.points.length > 2 ? "Click the first corner or press Enter to close it" : "Click on the floor where the corners go. Backspace takes the last one back" :
               drawing ? "Hold the button down and pull the shape open on the floor. Escape stops" :
               !one.name ? V.list.length ? "Click a region to change it, or draw another one" : "Choose a shape above and draw a region on the floor, or press + for one in the middle" :
               "Arrows, Page Up and Down move " + (one.grasped ? "this handle" : "it") + " by 1 mm, Shift by a mesh step"
    }
    function tool(name) { V.setTool(name); if (name !== "arrow" && page.tilt < 20) page.look("above") }   // the floor has to be seen
    focus: visible   // hidden, it would take the keys from the room whenever that gets them
    Keys.onPressed: e => { e.accepted = key(e) || page.viewKey(e) }
    // Lines and faces, cut off just in front of the eye
    function cut(places) {
        const near = 30, found = [], eye = page.eye, back = page.axes.back, far = places.map(p => eye.minus(p).dotProduct(back))
        for (let i = 0; i < places.length; i++) {
            const j = (i + 1) % places.length, a = far[i] >= near, b = far[j] >= near
            if (a) found.push(page.seen(places[i]))
            if (a !== b) found.push(page.seen(places[i].plus(places[j].minus(places[i]).times((near - far[i]) / (far[j] - far[i])))))
        }
        return found
    }
    function turnsRight(p) { let sum = 0; for (let i = 0; i < p.length; i++) { const q = p[(i + 1) % p.length]; sum += p[i].x * q.y - q.x * p[i].y } return sum >= 0 }
    function body(ring, low, high) {   // {faces, edges} of an upright body in the picture
        const n = ring.length, floor = ring.map(p => Qt.vector3d(p[0], p[1], low)), roof = ring.map(p => Qt.vector3d(p[0], p[1], high)), every = n > 24 ? 12 : 1
        const faces = [cut(floor), cut(roof)], edges = faces.map(f => f.concat(f.slice(0, 1)))
        for (let i = 0; i < n; i++) {
            faces.push(cut([floor[i], floor[(i + 1) % n], roof[(i + 1) % n], roof[i]]))
            if (i % every === 0) edges.push(cut([floor[i], roof[i]]))
        }
        // All of them the same way around, so that together they are one shape and not brighter where they lie behind each other
        return {faces: faces.filter(f => f.length > 2).map(f => { const g = turnsRight(f) ? f : f.slice().reverse(); return g.concat(g.slice(0, 1)) }), edges: edges.filter(f => f.length > 1)}
    }
    component Dimensions: Item {      // how wide, deep and high something is, at the sides turned to the eye
        id: sizes
        property vector3d middle      // of its lower side
        property var size             // mm
        property real angle: 0
        property color ink: T.text
        property bool strong: true
        readonly property var sides: {
            const a = angle * Math.PI / 180, u = Qt.vector3d(Math.cos(a), Math.sin(a), 0), v = Qt.vector3d(-Math.sin(a), Math.cos(a), 0), to = root.page.eye.minus(middle)
            const right = to.dotProduct(u) < 0 ? -.5 : .5, front = to.dotProduct(v) < 0 ? -.5 : .5, w = u.times(size[0]), d = v.times(size[1])
            const beside = middle.plus(w.times(right)).plus(d.times(-front)), other = middle.plus(w.times(-right)).plus(d.times(front)), tall = Qt.vector3d(0, 0, size[2] / 2)
            const edge = root.page.seen(beside).x > root.page.seen(other).x ? beside : other
            return [[middle.plus(d.times(front)), size[0], "wide"], [middle.plus(w.times(right)), size[1], "deep"], [edge.plus(tall), size[2], "high"]]
        }
        Repeater {
            model: 3
            Rectangle {
                required property int index
                readonly property var side: sizes.sides[index]
                readonly property point at: root.page.seen(side[0])
                x: Math.max(4, Math.min(at.x - width / 2 + (index === 2 ? width / 2 + 10 : 0), root.width - width - 4)); y: at.y + (index === 2 ? -height / 2 : 6); width: text.implicitWidth + 12; height: 21; radius: 5; color: "#c0101217"
                Txt { id: text; anchors.centerIn: parent; size: 13; strong: sizes.strong; color: sizes.ink; text: V.text(parent.side[1]) + " " + K.unit
                    Accessible.role: Accessible.StaticText; Accessible.name: text + " " + parent.side[2] }
            }
        }
    }
    Repeater {
        model: V.list.length
        Shape {
            id: shape
            required property int index
            property var one: V.list[index] || one
            readonly property var body: visible ? root.body(one.outline, one.low, one.high) : {faces: [], edges: []}
            visible: one.shown; anchors.fill: parent; preferredRendererType: Shape.CurveRenderer; z: one.chosen ? 1 : 0; opacity: root.main ? 1 : .4
            ShapePath { strokeWidth: -1; fillRule: ShapePath.WindingFill; fillColor: Qt.alpha(shape.one.color, shape.one.chosen ? .2 : V.pointed === shape.one.name ? .17 : .11)
                PathMultiline { paths: shape.body.faces } }
            ShapePath { strokeWidth: shape.one.chosen ? 2.2 : 1.4; strokeColor: shape.one.chosen ? T.lamp : shape.one.color; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; capStyle: ShapePath.RoundCap
                PathMultiline { paths: shape.body.edges } }
        }
    }
    Dimensions { visible: !root.one.name; middle: Qt.vector3d(0, 0, 0); size: [R.space.width, R.space.depth, R.space.height]; ink: T.muted; strong: false }
    Dimensions { visible: root.main && root.one.name !== ""; middle: root.one.name ? Qt.vector3d(root.one.x, root.one.y, root.one.z) : Qt.vector3d(0, 0, 0); size: root.one.name ? [root.one.width, root.one.depth, root.one.height] : [1, 1, 1]; angle: root.one.angle || 0; z: 3 }
    Shape {   // a polygon on its way
        visible: V.points.length > 0; anchors.fill: parent; preferredRendererType: Shape.CurveRenderer; z: 2
        ShapePath {
            strokeWidth: 2; strokeColor: T.lamp; fillColor: "#1affdf9e"
            PathPolyline { path: { const all = V.points; return all.map(p => root.page.seen(Qt.vector3d(p[0], p[1], 0))).concat(all.length ? [Qt.point(hand.mouseX, hand.mouseY)] : []) } }
        }
    }
    Repeater {
        model: V.points.length
        Rectangle { required property int index; readonly property var at: V.points[index] || [0, 0]; readonly property point place: root.page.seen(Qt.vector3d(at[0], at[1], 0))
            z: 3; x: place.x - 5; y: place.y - 5; width: 10; height: 10; radius: index ? 0 : 5; color: index ? T.lamp : "#101217"; border.width: 2; border.color: T.lamp }
    }
    MouseArea {
        id: hand
        property string what: ""            // draw, dot, frame, orbit, pan or, until the mouse has moved, ""
        property point from
        property point last
        function u(e) { return e.x - width / 2 }
        function v(e) { return e.y - height / 2 }
        anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
        cursorShape: what === "orbit" || what === "pan" ? Qt.ClosedHandCursor : root.main && root.drawing || root.framing && !root.main ? Qt.CrossCursor : V.pointed ? Qt.PointingHandCursor : Qt.OpenHandCursor
        onPressed: e => {
            from = last = Qt.point(e.x, e.y); what = ""
            root.forceActiveFocus(Qt.MouseFocusReason); root.page.tell()
            if (e.button !== Qt.LeftButton || !root.drawing || !root.main) return
            if (V.tool === "polygon") what = "dot"; else { what = "draw"; V.grab("draw", u(e), v(e), -1) }
        }
        onPositionChanged: e => {
            if (!pressed) { if (root.main) { root.page.tell(); V.point(root.drawing ? "" : V.at(u(e), v(e))) } return }
            if (!what && Math.hypot(e.x - from.x, e.y - from.y) > 4) what = !(pressedButtons & Qt.LeftButton) ? "pan" : root.framing && !root.main ? "frame" : "orbit"
            if (what === "draw") V.drag(u(e), v(e), 9, (e.modifiers & Qt.AltModifier) !== 0)
            else if (what === "orbit") root.page.orbit(e.x - last.x, e.y - last.y)
            else if (what === "pan") root.page.pan(e.x - last.x, e.y - last.y)
            last = Qt.point(e.x, e.y)
        }
        onReleased: e => {
            const more = (e.modifiers & (Qt.ShiftModifier | Qt.ControlModifier)) !== 0
            if (what === "draw") V.drop()
            else if (what === "dot") V.dot(u(e), v(e), 9, (e.modifiers & Qt.AltModifier) !== 0)
            else if (what === "frame") V.pickFrame(from.x - width / 2, from.y - height / 2, u(e), v(e), more)
            else if (!what && e.button === Qt.LeftButton) { if (root.main) V.choose(V.at(u(e), v(e))); else V.pick(u(e), v(e), more) }
            what = ""
        }
        onCanceled: { V.cancel(); what = "" }
        onExited: V.point("")
        onWheel: e => root.page.zoom(Math.pow(1.0015, e.angleDelta.y))
        Rectangle {
            visible: hand.what === "frame"; color: "#26ffdf9e"; border.width: 1; border.color: T.lamp
            x: Math.min(hand.mouseX, hand.from.x); y: Math.min(hand.mouseY, hand.from.y); width: Math.abs(hand.mouseX - hand.from.x); height: Math.abs(hand.mouseY - hand.from.y)
        }
    }
    Repeater {   // names. A click chooses, also where another region is around it
        model: V.list.length
        Item {
            id: tag
            required property int index
            property var one: V.list[index] || one
            readonly property point at: root.page.seen(Qt.vector3d(one.x, one.y, one.high))
            visible: one.shown && root.main; z: one.chosen ? 4 : 2; width: name.implicitWidth + 22; height: 26
            x: Math.max(6, Math.min(at.x - width / 2, root.width - width - 6)); y: Math.max(56, Math.min(at.y - 40, root.height - 130))
            Rectangle { anchors.fill: parent; radius: 13; color: "#f0101217"; border.width: tag.one.chosen ? 2 : 1; border.color: tag.one.chosen ? T.lamp : tag.one.color }
            Txt { id: name; anchors.centerIn: parent; text: tag.one.name; size: 14; strong: true; color: tag.one.chosen ? T.lamp : T.text }
            TapHandler { enabled: !root.drawing; onTapped: { V.choose(tag.one.name); root.forceActiveFocus() } }
        }
    }
    component Grip: Item {              // something of the chosen region that can be pulled
        id: grip
        property string what: "pull"
        property int number: -1
        property point at
        property string say
        property int size: 24
        readonly property bool hot: pull.containsMouse || pull.pressed || activeFocus
        x: at.x - width / 2; y: at.y - height / 2; width: size; height: size; z: 5; activeFocusOnTab: true
        onActiveFocusChanged: if (activeFocus && V.tab === "regions") V.chooseHandle(number)
        Accessible.role: Accessible.Button; Accessible.focusable: true; Accessible.name: say
        MouseArea {
            id: pull
            anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; preventStealing: true
            function to(e) { const p = mapToItem(root, e.x, e.y); return Qt.point(p.x - root.width / 2, p.y - root.height / 2) }
            onPressed: e => { const p = to(e); grip.forceActiveFocus(Qt.MouseFocusReason); root.page.tell(); V.grab(grip.what, p.x, p.y, grip.number) }
            onPositionChanged: e => { if (pressed) { const p = to(e); V.drag(p.x, p.y, 9, (e.modifiers & Qt.AltModifier) !== 0) } }
            onReleased: V.drop()
            onCanceled: V.cancel()
        }
    }
    readonly property bool grips: main && one.name !== "" && !drawing
    Repeater {
        id: handles
        model: root.grips ? root.one.handles.length : 0
        Grip {
            required property int index
            property var place: root.one.handles[index] || place
            readonly property bool side: place.kind === "lower" || place.kind === "upper"
            number: index; at: root.page.seen(Qt.vector3d(place.x, place.y, place.z)); say: place.says + " of " + root.one.name
            Rectangle { anchors.centerIn: parent; width: parent.side ? 18 : 10; height: parent.side ? 8 : 10; radius: 2; color: parent.hot ? "white" : T.lamp; border.width: parent.hot ? 2 : 1; border.color: parent.hot ? T.lamp : "#101217" }
        }
    }
    // The middle, and an arrow along each axis
    readonly property vector3d middle: one.name ? Qt.vector3d(one.x, one.y, one.z + one.height / 2) : Qt.vector3d(0, 0, 0)
    readonly property real dot: page.eye.minus(middle).dotProduct(page.axes.back) / page.k   // mm that are one pixel there
    readonly property real arm: 64 * dot
    readonly property real rise: {   // that of the upward one, whose end must not lie on the upper handle or the name above that
        const p = page.seen(middle), q = page.seen(middle.plus(Qt.vector3d(0, 0, one.name ? one.height / 2 : 0))), half = Math.hypot(p.x - q.x, p.y - q.y)
        return half > 6 && half < 92 ? one.height / 2 * (half > 58 ? half - 28 : half + 54) / half : arm
    }
    Repeater {
        model: root.grips ? [["x", "X", "#ff8a7a", "Move to the right or left"], ["y", "Y", "#8ab4ff", "Move toward you or away"], ["z", "Z", "#9be07a", "Move up or down"]] : []
        Item {
            id: axis
            required property var modelData
            readonly property point from: root.page.seen(root.middle)
            readonly property point to: root.page.seen(root.middle.plus(Qt.vector3d(modelData[0] === "x" ? root.arm : 0, modelData[0] === "y" ? root.arm : 0, modelData[0] === "z" ? root.rise : 0)))
            readonly property real length: Math.hypot(to.x - from.x, to.y - from.y)
            visible: length > 22; z: 4; anchors.fill: parent   // one that points at the eye can't be pulled
            Rectangle { x: (axis.from.x + axis.to.x - axis.length) / 2; y: (axis.from.y + axis.to.y) / 2 - 1; width: axis.length; height: 2.5; antialiasing: true; color: axis.modelData[2]; rotation: Math.atan2(axis.to.y - axis.from.y, axis.to.x - axis.from.x) * 180 / Math.PI }
            Grip { what: axis.modelData[0]; at: axis.to; say: axis.modelData[3] + ": " + root.one.name
                Rectangle { anchors.centerIn: parent; width: 20; height: 20; radius: 10; color: parent.hot ? axis.modelData[2] : "#101217"; border.width: 2; border.color: axis.modelData[2] }
                Txt { anchors.centerIn: parent; size: 13; strong: true; text: axis.modelData[1]; color: parent.hot ? T.lampInk : axis.modelData[2] } }
        }
    }
    Grip { visible: root.grips; what: "move"; at: root.page.seen(root.middle); say: "Move " + root.one.name; z: 6
        Rectangle { anchors.centerIn: parent; width: 22; height: 22; radius: 5; color: parent.hot ? "white" : T.lamp; border.width: 1; border.color: "#101217" }
        Icon { anchors.centerIn: parent; name: "move"; size: 15; ink: T.lampInk } }
    Grip {
        readonly property real way: (root.one.angle || 0) * Math.PI / 180
        readonly property real off: {   // behind the region, and as far as it takes to lie beside the other handles
            if (!root.one.name) return 0
            const others = [[0, 0, 0], [root.arm, 0, 0], [0, root.arm, 0], [0, 0, root.rise]].map(p => root.page.seen(root.middle.plus(Qt.vector3d(...p))))
            let far = root.one.depth / 2 + root.dot * 32
            for (let i = 0; i < 12; i++, far += root.dot * 8) {
                const p = root.page.seen(Qt.vector3d(root.one.x + Math.sin(way) * far, root.one.y - Math.cos(way) * far, root.one.z))
                if (others.every(o => Math.hypot(o.x - p.x, o.y - p.y) > 30)) break
            }
            return far
        }
        visible: root.grips; what: "turn"; at: root.one.name ? root.page.seen(Qt.vector3d(root.one.x + Math.sin(way) * off, root.one.y - Math.cos(way) * off, root.one.z)) : Qt.point(0, 0); say: "Turn " + root.one.name
        Rectangle { anchors.centerIn: parent; width: 24; height: 24; radius: 12; color: parent.hot ? T.lamp : "#e6101217"; border.width: 2; border.color: T.lamp }
        Icon { anchors.centerIn: parent; name: "rotate-cw"; size: 14; ink: parent.hot ? T.lampInk : T.lamp }
    }
}

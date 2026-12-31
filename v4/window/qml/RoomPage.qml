import QtQuick
import QtQuick3D
// The room in three dimensions, with the light that the devices give at this moment. Places are mm as in core/room.py:
// x right, y toward the user, z up; only the 3D scene itself counts x right, y up, z toward the user.
Item {
    id: root
    readonly property string tab: V.tab    // layout, mesh, regions or preview
    readonly property bool layout: tab === "layout"
    readonly property bool preview: tab === "preview"   // the room and nothing else
    readonly property bool editing: tab === "mesh" || tab === "regions"
    readonly property real before: preview ? 0 : 276
    readonly property real after: preview ? 0 : 316
    readonly property real foot: tab === "regions" ? height - layers.height - 16 : height   // the lower end of the picture
    readonly property real low: L.on && editing && view.width <= 700 ? 42 : 0   // no space for the spacing in the first line
    function sign(kind) { return {monitor: "monitor", bulb: "lightbulb", "light panel": "layout-grid", speakers: "volume-2"}[kind] || "thing-" + kind.replace(" ", "-") }
    onTabChanged: { pointed = ""; if (!layout && N.on) N.show(false); (editing ? zones : stage).forceActiveFocus(); if (seenFrom) look(seenFrom) }
    function tell() { V.see(eye, axes.right, axes.up, axes.back, k) }   // from where V is looked at
    function regionKey(e) { return zones.key(e) }
    function viewKey(e) {            // whether it was one of these
        const way = {[Qt.Key_Left]: [-1, 0], [Qt.Key_Right]: [1, 0], [Qt.Key_Up]: [0, -1], [Qt.Key_Down]: [0, 1]}[e.key], far = e.modifiers & Qt.ShiftModifier ? 100 : 10
        if (way) orbit(way[0] * far * 2, way[1] * far * 2)
        else if (e.key >= Qt.Key_1 && e.key <= Qt.Key_4) look(["free", "above", "front", "side"][e.key - Qt.Key_1])
        else if (e.key === Qt.Key_Plus || e.key === Qt.Key_Equal) zoom(1.25)
        else if (e.key === Qt.Key_Minus) zoom(.8)
        else if (e.key === Qt.Key_0) look("free")
        else return false
        return true
    }
    property real yaw: 35            // the eye goes around `middle`, 0 is the user's side
    property real tilt: 28           // above the floor
    property real away: 8000
    property vector3d middle: Qt.vector3d(0, 0, 0)
    property string seenFrom: "free" // above, front, side, free, or "" once the view was moved
    property string pointed: ""
    property real work: .16          // the work light, only in this picture
    readonly property var one: R.one
    readonly property real opening: Math.tan(20 * Math.PI / 180)
    readonly property real k: view.height / 2 / opening
    readonly property var axes: {
        const a = yaw * Math.PI / 180, t = tilt * Math.PI / 180, s = Math.sin(a), c = Math.cos(a), u = Math.sin(t), v = Math.cos(t)
        return {right: Qt.vector3d(c, -s, 0), up: Qt.vector3d(-s * u, -c * u, v), back: Qt.vector3d(s * v, c * v, u)}
    }
    readonly property vector3d eye: middle.plus(axes.back.times(away))
    function scene(x, y, z) { return Qt.vector3d(x, z, y) }
    function seen(p) {               // where a place of the room is in the picture
        const v = p.minus(eye), far = Math.max(1, -v.dotProduct(axes.back))
        return Qt.point(view.width / 2 + v.dotProduct(axes.right) * k / far, view.height / 2 - v.dotProduct(axes.up) * k / far)
    }
    function sight(x, y) { return axes.back.times(-k).plus(axes.right.times(x - view.width / 2)).plus(axes.up.times(view.height / 2 - y)) }
    function drag(x, y, free) { const way = sight(x, y); R.drag(eye.x, eye.y, eye.z, way.x, way.y, way.z, free ? 0 : 9 * away / k) }
    function on(p) {                 // a place in the chosen thing, from the middle of its bottom, in the room
        const a = one.angle * Math.PI / 180
        return Qt.vector3d(one.x + p.x * Math.cos(a) - p.y * Math.sin(a), one.y + p.x * Math.sin(a) + p.y * Math.cos(a), one.z + p.z)
    }
    function look(from) {
        const to = {free: [35, 28], above: [0, 89.9], front: [0, 9], side: [90, 9]}[from], s = R.space
        const a = to[0] * Math.PI / 180, t = to[1] * Math.PI / 180
        const right = [Math.cos(a), -Math.sin(a), 0], up = [-Math.sin(a) * Math.sin(t), -Math.cos(a) * Math.sin(t), Math.cos(t)], back = [Math.sin(a) * Math.cos(t), Math.cos(a) * Math.cos(t), Math.sin(t)]
        const low = 100, half = [view.width / 2 - 24, (view.height - 62 - low) / 2], m = [0, 0, s.height / 2], dot = (p, v) => p[0] * v[0] + p[1] * v[1] + p[2] * v[2]
        // The corners of the room, but not the upper end of two walls that are not drawn, unless nodes are there, and those of everything in it.
        const ends = [[-1, -1, 0], [1, -1, 0], [-1, 1, 0], [1, 1, 0], [-1, -1, 1], [1, -1, 1], [-1, 1, 1], [1, 1, 1]]
        const points = ends.filter(c => L.shown || root.editing || !(c[2] && c[0] * back[0] > -.01 && c[1] * back[1] > -.01)).map(c => [c[0] * s.width / 2, c[1] * s.depth / 2, c[2] * s.height])
        const things = R.things, around = N.around
        for (const o of things) for (const c of ends) {
            const b = o.angle * Math.PI / 180, u = c[0] * o.size[0] / 2, v = c[1] * o.size[1] / 2
            points.push([o.x + u * Math.cos(b) - v * Math.sin(b), o.y + u * Math.sin(b) + v * Math.cos(b), o.z + c[2] * o.size[2]])
        }
        if (N.on && around.length) points.splice(0, points.length, ...around)
        let far = 2 * Math.max(s.width, s.depth, s.height)
        for (let n = 0; n < 6 && view.width > 200; n++) {   // as near as all corners allow, and in the middle of the picture
            const x = [], y = []
            for (const c of points) {
                const p = [c[0] - m[0], c[1] - m[1], c[2] - m[2]], z = Math.max(1, far - dot(p, back))
                x.push(dot(p, right) * k / z); y.push(dot(p, up) * k / z)
            }
            const box = [Math.min(...x), Math.max(...x), Math.min(...y), Math.max(...y)]
            for (let i = 0; i < 3; i++) m[i] += ((box[0] + box[1]) * right[i] + (box[2] + box[3] + 62 - low) * up[i]) / 2 * far / k
            far *= Math.max((box[1] - box[0]) / 2 / half[0], (box[3] - box[2]) / 2 / half[1])
        }
        const turn = ((to[0] - yaw + 540) % 360 + 360) % 360 - 180
        fly.stop()
        fly.yaw = yaw + turn; fly.tilt = to[1]; fly.away = far; fly.middle = Qt.vector3d(m[0], m[1], m[2])
        seenFrom = from
        if (view.width > 0 && shown) fly.start(); else { yaw = fly.yaw; tilt = fly.tilt; away = far; middle = fly.middle }
    }
    property bool shown: false
    function orbit(dx, dy) { fly.stop(); seenFrom = ""; yaw -= dx * .3; tilt = Math.max(1, Math.min(89.9, tilt + dy * .3)) }
    function pan(dx, dy) { fly.stop(); seenFrom = ""; middle = middle.minus(axes.right.times(dx * away / k)).plus(axes.up.times(dy * away / k)) }
    function zoom(by) { fly.stop(); seenFrom = ""; away = Math.max(400, Math.min(60000, away / by)) }
    readonly property var placed: { const things = R.things, all = {}; for (const t of things) all[t.id] = t; return all }
    function hold() { stage.forceActiveFocus(Qt.MouseFocusReason) }   // the keys are for what the mouse has taken
    function inside(x, y) { return x >= 0 && y >= 0 && x <= view.width && y <= view.height }
    ParallelAnimation {              // by time, however many pictures there are
        id: fly
        property real yaw; property real tilt; property real away; property vector3d middle
        NumberAnimation { target: root; property: "yaw"; to: fly.yaw; duration: 320; easing.type: Easing.InOutCubic }
        NumberAnimation { target: root; property: "tilt"; to: fly.tilt; duration: 320; easing.type: Easing.InOutCubic }
        NumberAnimation { target: root; property: "away"; to: fly.away; duration: 320; easing.type: Easing.InOutCubic }
        Vector3dAnimation { target: root; property: "middle"; to: fly.middle; duration: 320; easing.type: Easing.InOutCubic }
    }
    Component.onCompleted: { R.built(root); R.enter(); look("free"); shown = true; stage.forceActiveFocus() }
    property bool over               // its materials keep the light of R for ever otherwise, and R would then belong to a scene that is gone
    Component.onDestruction: { over = true; R.drop(); R.leave(); if (L.place === "room") L.place = "" }   // the next page may be there already
    Connections { target: L; property bool was: false; function onChanged() { if (L.shown !== was) { was = L.shown; if (root.seenFrom && !N.on) root.look(root.seenFrom) } } }
    Binding { target: L; property: "place"; value: root.Window.visibility === Window.Hidden || root.Window.visibility === Window.Minimized ? "" : "room" }

    component Surface: CustomMaterial {
        property TextureInput falling: TextureInput { texture: Texture { textureData: root.over ? null : R.falling; minFilter: Texture.Linear; magFilter: Texture.Linear; mipFilter: Texture.None } }
        property TextureInput glowing: TextureInput { texture: Texture { textureData: root.over ? null : R.glowing; minFilter: Texture.Nearest; magFilter: Texture.Nearest; mipFilter: Texture.None } }
        property real gain: 1.25
        property real work: root.work
        property real strength: 1
        shadingMode: CustomMaterial.Unshaded
        vertexShader: "../shaders/room.vert"; fragmentShader: "../shaders/room.frag"
    }
    Surface { id: surface }
    Surface { id: behind; gain: .3; work: root.work * .5 }       // walls behind lit nodes, which would look dark before bright ones
    Surface { id: glass; gain: L.shown ? .3 : 1.25; strength: V.strength; sourceBlend: CustomMaterial.SrcAlpha; destinationBlend: CustomMaterial.OneMinusSrcAlpha }

    Rectangle { anchors.fill: parent; color: "#08090b" }
    FocusScope {
        id: stage
        x: root.before; y: 60; width: root.width - root.before - root.after; height: root.foot - 60; clip: true
        onWidthChanged: if (root.seenFrom) root.look(root.seenFrom)
        onHeightChanged: if (root.seenFrom) root.look(root.seenFrom)
        activeFocusOnTab: true
        Accessible.role: Accessible.Graphic; Accessible.name: "The room" + (root.one.id ? ". Chosen: " + root.one.says : ""); Accessible.focusable: true
        Keys.onPressed: e => {
            const far = e.modifiers & Qt.ShiftModifier ? 100 : 10, some = R.choice !== "" && root.layout, turn = Math.round(root.yaw / 90) * 90 * Math.PI / 180
            const way = {[Qt.Key_Left]: [-1, 0], [Qt.Key_Right]: [1, 0], [Qt.Key_Up]: [0, -1], [Qt.Key_Down]: [0, 1]}[e.key]
            if (e.modifiers & Qt.ControlModifier) { if (e.key !== Qt.Key_D || !some) return; R.copy() }
            else if (way && some) R.nudge(Math.round(way[0] * Math.cos(turn) + way[1] * Math.sin(turn)) * far, Math.round(-way[0] * Math.sin(turn) + way[1] * Math.cos(turn)) * far, 0)
            else if ((e.key === Qt.Key_PageUp || e.key === Qt.Key_PageDown) && some) R.nudge(0, 0, e.key === Qt.Key_PageUp ? far : -far)
            else if (e.text === "[" && some) R.turn(-5)
            else if (e.text === "]" && some) R.turn(5)
            else if (e.key === Qt.Key_R && some) R.turn(far > 10 ? -90 : 90)
            else if ((e.key === Qt.Key_Delete || e.key === Qt.Key_Backspace) && some) R.remove()
            else if (!root.viewKey(e)) return
            e.accepted = true
        }
        View3D {
            id: view
            anchors.fill: parent
            camera: camera
            environment: SceneEnvironment {   // Qt's own tone mapping and glow cost more than all the rest of the picture
                backgroundMode: SceneEnvironment.Color; clearColor: "#0a0b0e"
                antialiasingMode: SceneEnvironment.MSAA; antialiasingQuality: SceneEnvironment.High; tonemapMode: SceneEnvironment.TonemapModeNone
            }
            Node {
                position: root.scene(root.middle.x, root.middle.y, root.middle.z); eulerRotation: Qt.vector3d(-root.tilt, root.yaw, 0)
                PerspectiveCamera { id: camera; z: root.away; fieldOfView: 40; clipNear: Math.max(20, root.away / 60); clipFar: root.away + 40000 }
            }
            RoomNodes { id: net; screen: Qt.vector2d(view.width, view.height) }
            Model { geometry: R.sides; materials: N.on || root.editing ? net.walls : L.shown ? behind : surface }   // seen only from inside
            Repeater3D {
                // One model for each thing for as long as it is there. A count would make all of them anew with every new thing,
                // and Qt does not draw a shape again that is let go of and taken up at once.
                model: ListModel {
                    id: standing
                    readonly property var things: root.placed
                    function follow() {
                        const there = {}
                        for (let i = count - 1; i >= 0; --i) { if (things[get(i).which]) there[get(i).which] = true; else remove(i) }
                        for (const id in things) if (!there[id]) append({which: id})
                    }
                    onThingsChanged: follow()
                    Component.onCompleted: follow()
                }
                Model {
                    required property string which
                    property var thing: root.placed[which] || thing
                    readonly property vector3d there: Qt.vector3d(thing.x, thing.y, thing.z)
                    geometry: R.shape(thing.id); materials: N.on ? net.things : (root.editing || L.shown) && V.strength < 1 ? glass : surface
                    position: root.scene(thing.x, thing.y, thing.z); eulerRotation.y: -thing.angle
                    // What hangs on a wall that is not drawn is not drawn either, unless it is the one being changed.
                    visible: !(root.editing && V.hidden.indexOf(thing.id) >= 0) && (thing.chosen || !thing.faces.length || (root.eye.x - thing.x) * thing.faces[0] + (root.eye.y - thing.y) * thing.faces[1] > 0)
                }
            }
            Model { visible: !!root.one.id && !root.one.fixed; geometry: R.around; materials: surface; position: root.one.id ? root.scene(root.one.x, root.one.y, root.one.z) : Qt.vector3d(0, 0, 0); eulerRotation.y: root.one.id ? -root.one.angle : 0 }
            Repeater3D {   // what a thing is lined up with, on the floor
                model: R.guides.length
                Model {
                    required property int index
                    readonly property var line: R.guides[index] || [0, 0]
                    source: "#Cube"; castsShadows: false
                    position: line[0] === 0 ? root.scene(line[1], 0, 4) : root.scene(0, line[1], 4)
                    scale: line[0] === 0 ? Qt.vector3d(.06, .02, R.space.depth / 100) : Qt.vector3d(R.space.width / 100, .02, .06)
                    materials: PrincipledMaterial { lighting: PrincipledMaterial.NoLighting; baseColor: T.lamp }
                }
            }
        }
        MouseArea {
            id: hand
            property string hit: ""
            property string what: ""     // move, orbit or pan, once the mouse has moved
            property int by: 0           // the button that began it. Another one does nothing until it is up
            property point from
            property point last
            property vector3d grip
            visible: !root.editing; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
            cursorShape: root.preview && !what ? Qt.CrossCursor : what === "pan" || what === "orbit" ? Qt.ClosedHandCursor : root.pointed ? Qt.SizeAllCursor : Qt.OpenHandCursor
            function under(e) { const way = root.sight(e.x, e.y), h = R.at(root.eye.x, root.eye.y, root.eye.z, way.x, way.y, way.z, 12 * root.away / root.k); if (h.id) grip = Qt.vector3d(h.point[0], h.point[1], h.point[2]); return h.id }
            onPressed: e => {
                if (by) return
                by = e.button
                stage.forceActiveFocus(Qt.MouseFocusReason)
                from = last = Qt.point(e.x, e.y); what = ""
                hit = e.button === Qt.LeftButton && root.layout ? under(e) : ""
                if (hit) R.select(hit)
            }
            onPositionChanged: e => {
                if (!pressed) { root.pointed = root.layout ? under(e) : ""; return }
                if (!what && Math.hypot(e.x - from.x, e.y - from.y) > 4) {
                    what = hit ? "move" : by === Qt.LeftButton ? "orbit" : "pan"
                    if (hit) R.grab(hit, grip.x, grip.y, grip.z)
                }
                if (what === "move") root.drag(e.x, e.y, e.modifiers & Qt.AltModifier)
                else if (what === "orbit") root.orbit(e.x - last.x, e.y - last.y)
                else if (what === "pan") root.pan(e.x - last.x, e.y - last.y)
                last = Qt.point(e.x, e.y)
            }
            onReleased: e => {
                if (e.button !== by) return
                by = 0
                if (what === "move") R.drop()
                else if (!what && e.button === Qt.LeftButton && root.preview) { mark.at = Qt.point(e.x, e.y); ring.restart(); if (under(e)) N.press(grip.x, grip.y, grip.z); else { const way = root.sight(e.x, e.y); N.reach(root.eye.x, root.eye.y, root.eye.z, way.x, way.y, way.z) } }
                else if (!what && e.button === Qt.LeftButton) { if (hit && R.press(hit, grip.x, grip.y)) { mark.at = Qt.point(e.x, e.y); ring.restart() } else { if (!hit) R.select(""); if (N.on) { const way = root.sight(e.x, e.y); hit ? N.press(grip.x, grip.y, grip.z) : N.reach(root.eye.x, root.eye.y, root.eye.z, way.x, way.y, way.z) } } }
                what = ""
            }
            onCanceled: { R.drop(); what = ""; by = 0 }
            onDoubleClicked: e => { const t = R.things.find(t => t.id === hit); if (t && t.kind === "desk") window.go("desk") }
            onExited: root.pointed = ""
            onWheel: e => root.zoom(Math.pow(1.0015, e.angleDelta.y))
        }
        Repeater {   // where the strips on it start and end. Their names point away from each other, so that they don't hide each other or a handle
            readonly property bool still: root.layout && !N.on && hand.what !== "orbit" && hand.what !== "pan"
            readonly property var tips: still && R.things.length ? R.tips(root.pointed || R.choice) : []
            id: strips
            model: strips.tips.length
            Item {
                id: tip
                required property int index
                property var end: strips.tips[index] || end
                readonly property color ink: end.first ? T.lampInk : T.lamp
                readonly property var other: strips.tips[index ^ 1] || end   // they come in pairs, the end and the start
                readonly property point place: root.seen(Qt.vector3d(end.x, end.y, end.z))
                readonly property point beyond: { const p = root.seen(Qt.vector3d(other.x, other.y, other.z)); return Qt.point(p.x - place.x, p.y - place.y) }
                // The name, moved away from those before it which it would hide
                readonly property rect plain: Qt.rect((beyond.x || end.first - .5) > 0 ? 14 - plate.width : 0, (beyond.y || end.first - .5) > 0 ? -31 : 19, plate.width, 26)
                readonly property real lies: {
                    let y = place.y + plain.y
                    for (let round = 0; round < index; round++) for (let i = 0; i < index; i++) {
                        const o = strips.itemAt(i)
                        if (o && place.x + plain.x < o.place.x + o.plain.x + o.plain.width + 4 && o.place.x + o.plain.x < place.x + plain.x + plain.width + 4 && Math.abs(y - o.lies) < 28) y = o.lies + (plain.y < 0 ? -28 : 28)
                    }
                    return y
                }
                x: place.x - 7; y: place.y - 7; width: 14; height: 14
                Rectangle { anchors.fill: parent; radius: 7; color: tip.end.first ? T.lamp : "#101217"; border.width: 3; border.color: tip.end.first ? "#101217" : T.lamp }
                Rectangle {
                    id: plate
                    x: tip.plain.x; y: tip.lies - tip.place.y; width: word.implicitWidth + 20; height: 26; radius: 13; color: tip.end.first ? T.lamp : "#f0101217"; border.width: 1; border.color: T.lamp
                    Txt { id: word; anchors.centerIn: parent; size: 14; strong: true; color: tip.ink; text: (tip.end.first ? "Start" : "End") + (strips.tips.length > 2 ? " of " + tip.end.device : "") }
                }
                Accessible.role: Accessible.StaticText; Accessible.name: (end.first ? "Start of " : "End of ") + end.device
            }
        }
        RoomPoints { page: root; anchors.fill: parent }
        Repeater {   // handles of what is chosen
            model: !root.one.id || root.one.fixed || hand.what || N.on || !root.layout ? [] : (root.one.wall ? [] : ["turn"]).concat(["wide", "deep", "tall"])
            Item {
                id: knob
                required property string modelData
                readonly property var size: root.one.size || [0, 0, 0]
                readonly property vector3d there: root.one.id ? root.on(modelData === "turn" ? Qt.vector3d(0, -size[1] / 2 - 26 * root.away / root.k, 0) : modelData === "wide" ? Qt.vector3d(size[0] / 2, 0, size[2] / 2)
                                                                       : modelData === "deep" ? Qt.vector3d(0, size[1] / 2, size[2] / 2) : Qt.vector3d(0, 0, size[2])) : Qt.vector3d(0, 0, 0)
                readonly property point place: root.seen(there)
                readonly property string says: ({turn: "", wide: "Width ", deep: "Depth ", tall: "Height "})[modelData] + (root.one.texts || {})[modelData === "turn" ? "angle" : modelData] + (modelData === "turn" ? "°" : " " + K.unit)
                x: place.x - 14; y: place.y - 14; width: 28; height: 28; z: pull.containsMouse || pull.pressed || activeFocus ? 1 : 0
                activeFocusOnTab: true
                property real value: modelData === "turn" ? root.one.angle || 0 : size[["wide", "deep", "tall"].indexOf(modelData)]   // a slider for screen readers
                property real minimumValue: 0
                property real maximumValue: modelData === "turn" ? 360 : 20000
                Keys.onPressed: e => {
                    const way = (e.key === Qt.Key_Right || e.key === Qt.Key_Up) - (e.key === Qt.Key_Left || e.key === Qt.Key_Down), far = e.modifiers & Qt.ShiftModifier
                    if (!way || e.modifiers & Qt.ControlModifier) return
                    if (modelData === "turn") R.turn(way * (far ? 15 : 1)); else R.grow(modelData, way * (far ? 100 : 10))
                    e.accepted = true
                }
                Accessible.role: Accessible.Slider; Accessible.focusable: true; Accessible.description: says; Accessible.name: "Drag to change the " + ({turn: "angle", wide: "width", deep: "depth", tall: "height"})[modelData]
                Rectangle {
                    anchors.centerIn: parent; width: knob.modelData === "turn" ? 26 : 16; height: width; radius: knob.modelData === "turn" ? 13 : 4
                    color: pull.containsMouse || pull.pressed ? T.lamp : "#e6101217"; border.width: 2; border.color: T.lamp
                    Icon { visible: knob.modelData === "turn"; anchors.centerIn: parent; name: "rotate-cw"; size: 14; ink: pull.containsMouse || pull.pressed ? T.lampInk : T.lamp }
                    Rectangle { visible: knob.activeFocus; anchors.fill: parent; anchors.margins: -5; radius: parent.radius + 5; color: "transparent"; border.width: 2; border.color: "white" }
                }
                Rectangle {   // how large it is, beside what is pulled
                    visible: pull.containsMouse || pull.pressed || knob.activeFocus
                    x: knob.place.x + 34 + width > stage.width ? -width - 6 : 34; y: 1; width: number.implicitWidth + 20; height: 26; radius: 13; color: "#f0101217"; border.width: 1; border.color: T.lamp
                    Txt { id: number; anchors.centerIn: parent; size: 14; strong: true; color: T.lamp; text: knob.says }
                }
                MouseArea {
                    id: pull
                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; preventStealing: true
                    onPressed: e => { const p = mapToItem(view, e.x, e.y); root.hold(); R.grabHandle(knob.modelData); root.drag(p.x, p.y); R.taken() }
                    onPositionChanged: e => { if (pressed) { const p = mapToItem(view, e.x, e.y); root.drag(p.x, p.y, e.modifiers & Qt.AltModifier) } }
                    onReleased: R.drop()
                    onCanceled: R.drop()
                }
            }
        }
        Repeater {   // names, of what is chosen and what the mouse points at
            model: R.things.length
            Item {
                id: tag
                required property int index
                property var thing: R.things[index] || thing
                visible: (thing.chosen && !N.on || root.pointed === thing.id) && hand.what !== "orbit" && hand.what !== "pan"
                readonly property point place: visible ? root.seen(Qt.vector3d(thing.x, thing.y, thing.z)) : Qt.point(0, 0)
                width: words.implicitWidth + 20; height: 28
                x: Math.max(6, Math.min(place.x - width / 2, stage.width - width - 6)); y: Math.max(64, Math.min(place.y + 16, stage.height - 96))
                Rectangle { anchors.fill: parent; radius: 8; color: "#f0101217"; border.width: 1; border.color: tag.thing.chosen ? T.lamp : "#40ffffff" }
                Row {
                    id: words
                    anchors.centerIn: parent; spacing: 8
                    Txt { text: tag.thing.name; size: 14; strong: true }
                    Txt { visible: tag.thing.chosen; text: tag.thing.where; size: 14; color: T.muted }
                }
            }
        }
        Rectangle {
            id: mark
            property point at
            property real size: 10
            opacity: 0; width: size; height: size; radius: size / 2; x: at.x - size / 2; y: at.y - size / 2; color: "transparent"; border.width: 2; border.color: "white"
            ParallelAnimation { id: ring
                NumberAnimation { target: mark; property: "size"; from: 8; to: 30; duration: 280 }
                NumberAnimation { target: mark; property: "opacity"; from: .9; to: 0; duration: 280 } }
        }
        HoverHandler { enabled: L.on; onHoveredChanged: tell(); onPointChanged: tell(); function tell() { const p = point.position; root.tell(); if (hovered && p.y > 60) L.over(p.x - view.width / 2, p.y - view.height / 2, 12); else L.over(0, 0, -1) } }
        Rectangle {
            visible: L.shown && !root.editing; x: parent.width - width - 8; y: 60; width: fader.width + 24; height: 34; radius: 9; color: "#d90b0c0f"; border.width: 1; border.color: "#40ffffff"
            Row { id: fader; x: 12; height: parent.height; spacing: 10
                Txt { height: 34; size: 14; color: T.muted; text: "Things" }
                Fader { width: 100; from: .1; to: 1; value: V.strength; say: "How clearly things are drawn"; tip: say; onChanged: v => V.setStrength(v) } }
        }
        RoomRegions { id: zones; page: root; anchors.fill: parent; visible: root.editing }
        NetSays { anchors.fill: parent; line: (V.alone.kind && root.editing ? 104 : 60) + root.low; at: n => root.seen(Qt.vector3d(n.x, n.y, n.z)) }
        Rectangle {   // what is shown alone
            visible: root.editing && V.alone.kind !== ""; x: 8; y: 60 + root.low; width: only.implicitWidth + 20; height: 36; radius: 9; color: "#f0101217"; border.width: 1; border.color: T.lamp
            Row { id: only; x: 14; height: parent.height; spacing: 6
                Txt { height: parent.height; size: 14; text: "Only " + V.alone.name + " is shown"; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Btn { width: 30; height: 30; anchors.verticalCenter: parent.verticalCenter; flat: true; sign: "x"; iconSize: 16; hint: "Show everything again"; onClicked: V.isolate(V.alone.kind, V.alone.which) } }
        }
        Row {
            x: parent.width - width - 8; y: parent.height - 92; spacing: 6
            Btn { sign: "zoom-out"; hint: "Smaller"; onClicked: root.zoom(.8) }
            Btn { sign: "zoom-in"; hint: "Larger"; onClicked: root.zoom(1.25) }
            Segment { height: 36; pad: 12; value: root.seenFrom; onPicked: n => root.look(n)
                options: [{name: "free", label: "Perspective"}, {name: "above", label: "Top"}, {name: "front", label: "Front"}, {name: "side", label: "Side"}] }
        }
        Row {
            id: bar
            x: 8; y: 16; spacing: 8
            Segment { height: 36; pad: 12; value: root.tab; options: [{name: "layout", label: "Layout"}, {name: "mesh", label: "Mesh"}, {name: "regions", label: "Regions"}, {name: "preview", label: "Preview"}]; onPicked: n => V.setTab(n) }
            Btn { id: simulate; sign: "net"; text: view.width > 700 ? "Simulate" : ""; hint: text ? "Shows on the mesh what the lights show now" : "Simulate"; checkable: true; checked: L.on; onClicked: { if (N.on) { N.show(false); root.look(root.seenFrom || "free") } L.toggle() } }
            Item { visible: apart.visible && !root.low; width: 88; height: 36 }
            Row {
                visible: root.tab === "regions"; spacing: 4; leftPadding: 8
                Repeater {
                    model: [["arrow", "mouse-pointer-2", "Choose, move and pull regions"], ["box", "draw-box", "Draw a box on the floor"], ["ellipse", "draw-ellipse", "Draw a round one on the floor"], ["polygon", "draw-polygon", "Draw one corner by corner on the floor"]]
                    Btn { required property var modelData; sign: modelData[1]; hint: modelData[2]; checked: V.tool === modelData[0]; onClicked: zones.tool(modelData[0]) }
                }
            }
            Row {
                visible: root.tab === "mesh"; spacing: 4; leftPadding: 8
                Btn { sign: "mouse-pointer-2"; hint: "Choose nodes one by one"; checked: !zones.framing; onClicked: zones.framing = false }
                Btn { sign: "square-dashed"; hint: "Choose nodes with a frame"; checked: zones.framing; onClicked: zones.framing = true }
            }
            Btn { visible: root.layout; sign: "activity"; text: view.width > 640 ? "Points and waves" : ""; hint: text ? "Every light at its place, and how waves get there" : "Points and waves"; checkable: true; checked: N.on; onClicked: { if (checked && L.on) L.toggle(); N.show(checked); root.look(root.seenFrom || "free") } }
        }
        Rectangle { visible: apart.visible; anchors.fill: apart; radius: 8; color: "#101217" }
        Field { id: apart; visible: L.on; x: bar.x + simulate.x + (root.low ? 0 : simulate.width + bar.spacing); y: bar.y + root.low; width: 88; height: 36; say: "Distance between nodes"; value: V.mesh.number; unit: K.unit; onEntered: t => V.setSpacing(t) }
        NothingHere { visible: root.layout && !K.things.length; anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - height - 104; brief: true }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - 46; width: said.implicitWidth + 28; height: 34; radius: 17; color: "#d90b0c0f"; border.width: 1; border.color: "#40ffffff"
            Row {
                id: said
                anchors.centerIn: parent; spacing: 10
                Txt { height: 34; size: 14; color: D.message && D.messageIsTrouble ? T.warn : T.muted
                    text: D.message || (root.editing ? zones.help() : root.preview ? "Click anywhere to start a wave, drag to look around" : N.on ? (K.calm ? "This profile does not answer clicks" : N.says) : hand.what === "move" || R.pulling ? "Escape puts it back" + (K.snap ? ". With Alt it does not snap" : "") : R.choice ? "Arrow keys move it by 1 cm, with Shift by 10" : "Drag a thing to move it, the empty room to look around" + (view.width > 640 ? ". The right button shifts the view" : "")) }
                Btn { visible: N.on && K.calm && !D.message; anchors.verticalCenter: parent.verticalCenter; height: 26; size: 14; text: "Add waves"; hint: "Water over " + K.calm; onClicked: K.addWaves() }
            }
        }
    }
    Rectangle { visible: !root.preview; y: 60; width: root.before - 12; height: root.height - 60; color: "#e60b0c0f" }
    DeskLayers { id: layers; visible: root.tab === "regions"; regions: V; x: root.before + 4; width: root.width - root.before - root.after - 8; height: Math.min(wanted, Math.max(108, root.height * .27)); y: root.height - height - 16 }
    RoomScene { visible: root.editing; page: root; x: 16; y: 74; width: root.before - 36; height: root.height - 90 }
    RoomList { id: list; visible: root.layout; page: root; view: view; x: 24; y: 76; width: root.before - 36; height: root.height - 88 }
    Panel { id: side; visible: !root.preview; x: root.width - 300; y: 74; width: 284; height: root.height - 90 }
    Loader { active: root.editing; anchors.fill: side; anchors.margins: 16; anchors.rightMargin: 8; sourceComponent: root.tab === "mesh" ? mesh : V.one.name ? zone : none
        Component { id: mesh; DeskMesh { regions: V } }
        Component { id: zone; DeskRegion { regions: V } }
        Component { id: none; Column { spacing: 9
            Txt { text: "Regions"; size: 19; strong: true; height: 26 }
            Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "A region is a part of the room in which an effect of its own shows. Which lights lie in it follows from where they stand, so it stays right when you move things." }
            Btn { height: 34; size: 14; sign: "plus"; iconSize: 16; text: "Add a region"; hint: "One in the middle of the room"; onClicked: V.add() } } }
    }
    RoomSide { visible: root.layout; page: root; anchors.fill: side; anchors.margins: 16; anchors.rightMargin: 8 }
}

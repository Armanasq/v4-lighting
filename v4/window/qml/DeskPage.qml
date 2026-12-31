import QtQuick
import QtQuick.Effects
// The desk and what is around it from above, to scale, with the lights as they are now. A click starts a wave there.
Item {
    id: root
    readonly property bool layout: G.tab === "layout"
    readonly property bool preview: G.tab === "preview"   // the desk and nothing else
    readonly property real before: preview ? 0 : 276
    readonly property real after: preview ? 0 : 316
    readonly property rect stage: Qt.rect(before, 60, width - before - after, foot - 60)
    readonly property real foot: tab === "regions" ? height - layers.height - 16 : height   // the lower end of the picture
    readonly property bool tight: stage.width < 560   // the tools of the first line would reach under the panel
    readonly property real low: L.on && editing && stage.width <= 700 ? 42 : 0   // no space for the spacing in the first line
    property point mid: Qt.point(0, 0)     // the point of the desk in the middle of the stage, mm
    property real s: 1                     // pixels per millimetre
    property string fitted: K.space.room && K.things.some(t => beside(t)) ? "room" : "desk"   // "" once the user has zoomed or moved the view
    readonly property bool walls: K.space.room
    onWallsChanged: show(walls ? "room" : "desk")
    property string held: ""               // the device that has the keyboard
    property string pointed: ""
    readonly property bool editing: G.tab === "regions" || G.tab === "mesh"    // instead of the devices
    readonly property bool laying: G.tab === "pictures"    // these lie below the devices, which are half see-through then
    readonly property string tab: G.tab
    onTabChanged: { held = ""; pointed = ""; fit(); (tab === "regions" ? over : tab === "mesh" ? nodes : laying ? laid : view).forceActiveFocus() }
    readonly property string next: !layout ? "" : (K.things.find(t => !t.placed) || {id: ""}).id   // one new device after the other asks for its place
    function px(x) { return stage.x + stage.width / 2 + (x - mid.x) * s }
    function py(y) { return stage.y + stage.height / 2 + (y - mid.y) * s }
    function mx(x) { return (x - stage.x - stage.width / 2) / s + mid.x }
    function my(y) { return (y - stage.y - stage.height / 2) / s + mid.y }
    function thing(id) { return K.things.find(t => t.id === id) || null }
    function seen(id) { return !editing || G.hidden.indexOf(id) < 0 }
    function beside(t) { return Math.abs(t.x) - t.across > K.space.width / 2 || Math.abs(t.y) - t.down > K.space.depth / 2 }
    readonly property bool pulling: hand.pressed || turner.pulling || marks.item !== null && marks.item.pulling || over.pulling || nodes.pulling || laid.pulling
    property bool late: false              // to be fitted once the mouse has let go: until then its way must keep its scale
    onPullingChanged: if (!pulling && late) Qt.callLater(fit)
    function fit() {
        late = pulling
        if (pulling || !fitted || !(stage.width > 100 && stage.height > 200)) return
        const d = K.space, w = d.box, all = K.things
        let box = fitted === "room" ? w.slice() : [-d.width / 2, -d.depth / 2, d.width / 2, d.depth / 2]
        if (fitted === "desk") for (const t of all) if (!t.far && (!beside(t) || Math.max(t.across - d.width / 2, t.down - d.depth / 2) < 0 && Math.abs(t.x) < d.width / 2 + 500 && Math.abs(t.y) < d.depth / 2 + 500))   // what somebody dropped just beside it too
            box = [Math.min(box[0], t.x - t.across), Math.min(box[1], t.y - t.down), Math.max(box[2], t.x + t.across), Math.max(box[3], t.y + t.down)]
        s = Math.min((stage.width - (editing ? 110 : 40)) / (box[2] - box[0]), (stage.height - 190) / (box[3] - box[1]))
        mid = Qt.point((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    }
    function zoom(by, x, y) {
        const a = mx(x), b = my(y)
        fitted = ""; s = Math.min(6, Math.max(.03, s * by))
        mid = Qt.point(a - (x - stage.x - stage.width / 2) / s, b - (y - stage.y - stage.height / 2) / s)
    }
    function help() {
        const one = G.one
        if (tab === "mesh") return nodes.painting ? "Paint over the nodes. With Shift the brush takes them away" : "Click nodes or pull a frame. Shift adds. By keyboard: arrows and Space"
        return G.tool === "polygon" ? G.points.length > 2 ? "Click the first corner or press Enter to close it" : "Click where the corners go. Backspace takes the last one back" :
               G.tool !== "arrow" ? "Hold the button down and pull the shape open. Escape stops" :
               !one.name ? G.list.length ? "Click a region to change it, or draw another one" : "Choose a shape above and draw a region over a part of the desk" :
               one.corner >= 0 ? "Arrow keys move this corner by 1 mm, with Shift by one step of the mesh. Delete removes it" : "Arrow keys move it by 1 mm, with Shift by one step of the mesh. Delete removes it"
    }
    readonly property string hint: {          // of what the user holds or has chosen
        if (hand.slipping) return "Pull it farther to take it off " + hand.tied
        if (hand.what === "move" || marks.item && marks.item.pulling) return K.snap ? "Escape puts it back. With Alt it does not snap" : "Escape puts it back"
        if (turner.help) return turner.help
        if (!K.ids.length) return "Click anywhere to start a wave, drag a device to move it"
        return marks.item ? "Drag its ends and corners to change its way, or all of it to move it" : "Arrow keys move it by 1 mm, with Shift by 10"
    }
    function show(what) { fitted = what; fit() }
    function wave(x, y) { if (K.press(x, y)) { mark.at = Qt.point(x, y); ring.restart() } }
    function moveView(e) {   // whether it was one of these keys
        const way = {[Qt.Key_Left]: [-1, 0], [Qt.Key_Right]: [1, 0], [Qt.Key_Up]: [0, -1], [Qt.Key_Down]: [0, 1]}[e.key]
        if (way) { fitted = ""; mid = Qt.point(mid.x + way[0] * 40 / s, mid.y + way[1] * 40 / s) }
        else if (e.key === Qt.Key_Plus || e.key === Qt.Key_Equal) zoom(1.25, px(mid.x), py(mid.y))
        else if (e.key === Qt.Key_Minus) zoom(.8, px(mid.x), py(mid.y))
        else if (e.key === Qt.Key_0) show(K.space.room ? "room" : "desk")
        else return false
        return true
    }
    onStageChanged: fit()
    onEditingChanged: fit()   // it changes after the tab, and with it the margin
    Component.onCompleted: fit()
    Connections { target: K; function onChanged() { root.fit() } }
    Rectangle { anchors.fill: parent; color: "#08090b" }
    Item {
        id: view
        anchors.fill: parent; focus: true
        Keys.onPressed: e => {
            if (root.pulling) { e.accepted = true; return }   // the mouse has hold of something
            const far = e.modifiers & Qt.ShiftModifier ? 10 : 1, way = {[Qt.Key_Left]: [-1, 0], [Qt.Key_Right]: [1, 0], [Qt.Key_Up]: [0, -1], [Qt.Key_Down]: [0, 1]}[e.key]
            if (e.modifiers & Qt.ControlModifier) { if (e.key !== Qt.Key_A) return; const all = K.things; K.select(all.map(t => t.id), "only"); e.accepted = true; return }
            if (root.held && K.ids.indexOf(root.held) < 0 && (way || "[]Rr".indexOf(e.text) >= 0 && e.text)) K.select([root.held], "only")
            const some = K.ids.length > 0
            if (way && some) K.nudge(way[0] * far, way[1] * far)
            else if (e.text === "[" && some) K.turn(-1)
            else if (e.text === "]" && some) K.turn(1)
            else if (e.key === Qt.Key_R && some) K.turn(far > 1 ? -90 : 90)
            else if (e.key === Qt.Key_Space && root.held) K.select([root.held], "toggle")
            else if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter) && root.held) { const t = root.thing(root.held); root.wave(t.x, t.y) }
            else if (!root.moveView(e)) return
            e.accepted = true
        }
        Rectangle {   // the room; without one, nothing is said about walls
            objectName: "walls from above"
            visible: K.space.room; x: root.px(K.space.walls[0]) - 4; y: root.py(K.space.walls[1]) - 4
            width: (K.space.walls[2] - K.space.walls[0]) * root.s + 8; height: (K.space.walls[3] - K.space.walls[1]) * root.s + 8
            transform: Rotation { origin.x: 4 - K.space.walls[0] * root.s; origin.y: 4 - K.space.walls[1] * root.s; angle: K.space.turn }   // around the middle of the desk
            color: "#0f1114"; border.width: 4; border.color: "#4a4f5a"
        }
        RectangularShadow { anchors.fill: table; radius: 8; blur: 50; offset.y: 14; color: "#c0000000" }
        Rectangle {
            id: table; objectName: "desk from above"
            x: root.px(-K.space.width / 2); y: root.py(-K.space.depth / 2); width: K.space.width * root.s; height: K.space.depth * root.s; radius: Math.min(8, 14 * root.s)
            border.width: 1; border.color: "#3a3e47"
            gradient: Gradient { GradientStop { position: 0; color: "#1c1e23" } GradientStop { position: 1; color: "#141519" } }
        }
        Repeater {   // pictures, as large as their frames
            model: root.laying ? J.list.length : 0
            Item {
                id: lies
                required property int index
                property var one: J.list[index] || one
                visible: one.on; x: root.px(one.x) - width / 2; y: root.py(one.y) - height / 2; width: one.width * root.s; height: one.height * root.s; rotation: one.angle; clip: true
                Image { anchors.fill: parent; source: lies.one.source; opacity: Math.min(1, .4 + .6 * lies.one.light); fillMode: lies.one.fit === "stretch" ? Image.Stretch : lies.one.fit === "cover" ? Image.PreserveAspectCrop : Image.PreserveAspectFit }
            }
        }
        Repeater {   // light on the desk and the floor, below all devices, and all of it while nodes show their own
            model: K.things.length
            Loader {
                id: spill
                required property int index
                property var thing: K.things[index] || thing
                active: thing.on && (!thing.onPad || L.on) && root.seen(thing.id); x: root.px(thing.x); y: root.py(thing.y); rotation: thing.angle; opacity: root.laying ? .6 * G.strength : root.editing && !L.on ? G.strength : 1
                sourceComponent: thing.line.length ? tape : flat
                Component { id: tape; Item { StripView { thing: spill.thing; mm: root.s; body: false } } }
                Component { id: flat; Item { DeviceView { anchors.centerIn: parent; number: spill.thing.number; wide: shape ? spill.thing.width / shape.width : 1; high: shape ? spill.thing.height / shape.height : 1; glow: .8; body: false; mm: root.s; thin: 0 } } }
            }
        }
        DeskNet { page: root }
        Repeater {   // a number, as a new list would end a drag
            id: holds
            model: K.things.length
            Item {
                id: hold
                required property int index
                property var thing: K.things[index] || thing
                readonly property bool strip: thing.line.length > 0
                readonly property bool small: !strip && Math.max(thing.width, thing.height) * root.s < 16   // still to be seen and hit
                readonly property bool shown: thing.chosen || root.pointed === thing.id
                x: root.px(thing.x) - width / 2; y: root.py(thing.y) - height / 2; z: thing.level
                width: Math.max(thing.width * root.s, small ? 16 : 0); height: Math.max(thing.height * root.s, small ? 16 : 0); rotation: thing.angle
                visible: root.seen(thing.id); opacity: root.laying ? .6 * G.strength : root.editing && !L.on ? G.strength : 1; activeFocusOnTab: root.layout
                onActiveFocusChanged: if (activeFocus) root.held = thing.id; else if (root.held === thing.id) root.held = ""
                Accessible.role: Accessible.Button; Accessible.name: thing.says; Accessible.focusable: true; Accessible.selected: thing.chosen
                Accessible.onPressAction: K.select([thing.id], "only")
                DeviceView {
                    visible: !hold.strip; anchors.centerIn: parent; number: hold.thing.number; wide: shape && !hold.small ? hold.thing.width / shape.width : 1; high: shape && !hold.small ? hold.thing.height / shape.height : 1; glow: hold.thing.on && hold.thing.onPad && !L.on ? .8 : 0; raised: !L.on; clear: L.on ? 1 - G.strength : 0; fill: .14; thin: 3
                    mm: hold.small ? 16 / Math.max(hold.thing.width, hold.thing.height) : root.s
                }
                Rectangle { visible: L.on && !hold.strip; anchors.fill: parent; radius: 6; color: "transparent"; border.width: 1; border.color: "#70ffffff" }
                Loader { active: hold.strip; x: hold.width / 2; y: hold.height / 2; sourceComponent: StripView { thing: hold.thing; mm: root.s } }
                Rectangle {
                    visible: !hold.strip && (hold.shown || hold.activeFocus); anchors.fill: parent; anchors.margins: -4; radius: 10; color: "transparent"
                    border.width: hold.thing.chosen || hold.activeFocus ? 2 : 1; border.color: hold.thing.chosen ? T.lamp : "#c0ffffff"
                }
                Repeater {   // the ends and corners of a strip
                    model: hold.strip && (hold.shown || hold.activeFocus) && !(hold.thing.chosen && K.one.ends && K.one.ends.edge) ? hold.thing.line.length : 0   // on an edge its corners are those of the desk, and Start and End are above
                    Rectangle {
                        required property int index
                        readonly property var at: hold.thing.line[index] || [0, 0]
                        x: hold.width / 2 + at[0] * root.s - 5; y: hold.height / 2 + at[1] * root.s - 5; width: 10; height: 10; radius: index ? 2 : 5
                        color: "#101217"; border.width: 2; border.color: hold.thing.chosen ? T.lamp : "#c0ffffff"
                    }
                }
            }
        }
    }
    Repeater {   // what a device is lined up with
        model: K.guides
        Rectangle {
            required property var modelData
            readonly property bool upright: modelData[0] === 0
            x: upright ? root.px(modelData[1]) : root.stage.x; y: upright ? root.stage.y : root.py(modelData[1])
            width: upright ? 1 : root.stage.width; height: upright ? root.stage.height : 1; color: T.lamp; opacity: .8
        }
    }
    MouseArea {
        id: hand
        property string what: ""            // move, frame, view or, until the mouse has moved, ""
        property int by: 0                  // the button that began it. Another one does nothing until it is up
        property string hit: ""
        readonly property string tied: hit === K.one.id && K.one.ends ? K.one.ends.edge ? "its edge" : Y.now.way === "place" ? "its place" : "" : ""   // a strip does not come off these by a small slip
        property bool slipping: false        // it is pulled, but not yet far enough
        property point from
        property point first
        visible: root.layout; x: root.stage.x; y: root.stage.y; width: root.stage.width; height: root.stage.height; hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
        cursorShape: what === "view" ? Qt.ClosedHandCursor : root.pointed ? Qt.SizeAllCursor : Qt.CrossCursor
        function under(e) { return K.at(root.mx(e.x + x), root.my(e.y + y), 6 / root.s) }
        onPressed: e => {
            if (by) return
            by = e.button; from = Qt.point(e.x, e.y); first = root.mid; what = ""
            hit = under(e)
            if (e.button !== Qt.LeftButton) { what = "view"; root.fitted = ""; return }
            if (!hit) { view.forceActiveFocus(); return }
            if (e.modifiers & (Qt.ShiftModifier | Qt.ControlModifier)) K.select([hit], "toggle")
            else if (K.ids.indexOf(hit) < 0) K.select([hit], "only")
            holds.itemAt(K.things.findIndex(t => t.id === hit)).forceActiveFocus(Qt.MouseFocusReason)
        }
        onPositionChanged: e => {
            if (!pressed) { root.pointed = under(e); return }
            const dx = e.x - from.x, dy = e.y - from.y
            if (what === "" && Math.hypot(dx, dy) > (tied ? 40 : 4)) { what = hit ? "move" : "frame"; if (hit) K.grab() }
            slipping = what === "" && tied !== "" && Math.hypot(dx, dy) > 4
            if (what === "view") root.mid = Qt.point(first.x - dx / root.s, first.y - dy / root.s)
            else if (what === "move") K.drag(dx / root.s, dy / root.s, e.modifiers & Qt.AltModifier ? 0 : 7 / root.s)
        }
        onReleased: e => {
            if (e.button !== by) return
            by = 0; slipping = false
            const a = root.mx(Math.min(e.x, from.x) + x), b = root.my(Math.min(e.y, from.y) + y), more = (e.modifiers & (Qt.ShiftModifier | Qt.ControlModifier)) !== 0
            if (what === "move") K.drop()
            else if (what === "frame") K.frame(a, b, Math.abs(e.x - from.x) / root.s, Math.abs(e.y - from.y) / root.s, more)
            else if (what === "" && !more) { if (hit) K.select([hit], "only"); root.wave(root.mx(e.x + x), root.my(e.y + y)) }
            what = ""
        }
        onCanceled: { K.drop(); what = ""; by = 0; slipping = false }
        onExited: root.pointed = ""
        onWheel: e => root.zoom(Math.pow(1.0018, e.angleDelta.y), e.x + x, e.y + y)
        Rectangle {
            visible: hand.what === "frame"; color: "#26ffdf9e"; border.width: 1; border.color: T.lamp
            x: Math.min(hand.mouseX, hand.from.x); y: Math.min(hand.mouseY, hand.from.y); width: Math.abs(hand.mouseX - hand.from.x); height: Math.abs(hand.mouseY - hand.from.y)
        }
    }
    Rectangle {   // where the wave starts. The wave itself is only shown by the lights
        id: mark
        property point at
        property real size: 10
        opacity: 0; width: size; height: size; radius: size / 2; x: root.px(at.x) - size / 2; y: root.py(at.y) - size / 2; color: "transparent"; border.width: 2; border.color: "white"
        ParallelAnimation { id: ring
            NumberAnimation { target: mark; property: "size"; from: 8; to: 30; duration: 280 }
            NumberAnimation { target: mark; property: "opacity"; from: .9; to: 0; duration: 280 } }
    }
    Rectangle {   // turns what was chosen last, as far as the pointer goes around its middle, so it may be taken anywhere on it
        id: turner
        objectName: "turn handle"
        readonly property var thing: K.ids.length ? root.thing(K.ids[K.ids.length - 1]) : null
        readonly property real way: thing ? thing.angle * Math.PI / 180 : 0
        readonly property real across: Math.sin(way)
        readonly property real down: -Math.cos(way)
        readonly property rect within: Qt.rect(root.stage.x + 20, root.stage.y + 66, root.stage.width - 40, root.height - root.stage.y - 178)   // not under the first line, the buttons or the help
        readonly property real far: thing ? thing.height * root.s / 2 + 26 : 0
        function room(at, by, low, high) { return by > .001 ? (high - at) / by : by < -.001 ? (low - at) / by : 1e6 }   // from here to the edge of the picture
        function free(to) { return thing ? Math.min(room(root.px(thing.x), to * across, within.x, within.x + within.width), room(root.py(thing.y), to * down, within.y, within.y + within.height)) : 0 }
        property int taken: 0   // where it was when it was taken: it must not change under the mouse
        readonly property bool hollow: thing !== null && thing.line.length > 2   // a strip with corners: its lights lie around its middle, and the handle must not lie on them
        readonly property int facing: taken || (free(1) >= (hollow ? far : Math.min(far, 30)) || free(1) >= free(-1) ? 1 : -1)   // above the device, or below it where there is no room
        readonly property real up: Math.max(20, Math.min(far, hollow && free(facing) < far ? 40 : 1e6, free(facing)))
        readonly property alias pulling: grip.pressed
        readonly property string degrees: thing ? +thing.angle.toFixed(1) + "" : ""
        readonly property string help: !visible ? "" : grip.pressed || grip.containsMouse ? (K.snap ? "Turns in steps of 15°. Hold Alt for any angle" : "Turns by any angle. Hold Shift for steps of 15°") : activeFocus ? "Arrow keys turn it by 1°, with Shift by 15°" : ""
        visible: root.layout && thing !== null && hand.what !== "move" && !(marks.item && marks.item.pulling) && !(K.one.ends && K.one.ends.edge) && Y.now.way !== "place"; width: 26; height: 26; radius: 13; color: "#e6101217"; border.width: 2; border.color: T.lamp; z: 2
        x: thing ? Math.max(within.x, Math.min(root.px(thing.x) + across * facing * up, within.x + within.width)) - 13 : 0   // inside, also when its middle is not
        y: thing ? Math.max(within.y, Math.min(root.py(thing.y) + down * facing * up, within.y + within.height)) - 13 : 0
        activeFocusOnTab: true   // with Tab; a click leaves the keys with the desk, where arrows move and [ ] R turn
        // A slider for screen readers, which read "value" and the limits
        property real value: thing ? thing.angle : 0
        property real minimumValue: 0
        property real maximumValue: 360
        property real stepSize: 1
        Accessible.role: Accessible.Slider; Accessible.focusable: true; Accessible.name: thing ? "Turn " + thing.name + ", " + degrees + " degrees" : "Turn"
        Accessible.onIncreaseAction: K.turn(1); Accessible.onDecreaseAction: K.turn(-1)
        Keys.onPressed: e => {
            const way = e.key === Qt.Key_Right || e.key === Qt.Key_Up ? 1 : e.key === Qt.Key_Left || e.key === Qt.Key_Down ? -1 : 0
            if (!way || e.modifiers & Qt.ControlModifier) return
            K.turn(way * (e.modifiers & Qt.ShiftModifier ? 15 : 1)); e.accepted = true
        }
        Icon { anchors.centerIn: parent; name: "rotate-cw"; size: 14; ink: T.lamp }
        Rectangle { visible: turner.activeFocus; anchors.fill: parent; anchors.margins: -4; radius: 17; color: "transparent"; border.width: 2; border.color: "white" }
        Rectangle {   // the angle, beside the handle
            visible: grip.pressed || turner.activeFocus
            x: turner.x + 34 + width > root.stage.x + root.stage.width ? -width - 8 : 34; y: 0; width: number.implicitWidth + 20; height: 26; radius: 13; color: "#f0101217"; border.width: 1; border.color: T.lamp
            Txt { id: number; objectName: "turn angle"; anchors.centerIn: parent; size: 14; strong: true; color: T.lamp; text: turner.degrees + "°" }
        }
        MouseArea {
            id: grip
            property point from
            property bool moved: false
            anchors.fill: parent; anchors.margins: -3; hoverEnabled: true; preventStealing: true; cursorShape: Qt.PointingHandCursor
            function let_go() { K.drop(); turner.taken = 0 }
            onPressed: e => {
                from = mapToItem(root, e.x, e.y); moved = false; turner.taken = turner.facing
                view.forceActiveFocus(Qt.MouseFocusReason); K.grabTurn(root.mx(from.x), root.my(from.y))
            }
            onPositionChanged: e => {
                if (!pressed) return
                const p = mapToItem(root, e.x, e.y)
                if (moved || Math.hypot(p.x - from.x, p.y - from.y) > 3) { moved = true; K.aim(root.mx(p.x), root.my(p.y), (e.modifiers & Qt.ShiftModifier) !== 0, (e.modifiers & Qt.AltModifier) !== 0) }
            }
            onReleased: let_go()
            onCanceled: let_go()
        }
    }
    Repeater {   // names, upright whatever the device does
        model: K.things.length
        Item {
            id: tag
            required property int index
            property var thing: K.things[index] || thing
            readonly property string asked: root.pointed || root.held       // one name at a time, as they cover each other. That of a strip with marks would cover its corners
            readonly property bool named: asked ? asked === thing.id && !(marks.active && thing.chosen) : thing.chosen && K.ids.length === 1 && !marks.active
            visible: (named || root.next === thing.id && !asked && K.ids.length !== 1 || !thing.on) && root.layout && hand.what !== "view"
            width: inner.implicitWidth + 20; height: 28
            x: Math.max(root.stage.x + 6, Math.min(root.px(thing.x) - width / 2, root.stage.x + root.stage.width - width - 6))
            readonly property real plain: Math.max(root.stage.y + 60, Math.min(root.py(thing.y + thing.down) + (turner.thing && turner.thing.id === thing.id && turner.down * turner.facing > .5 ? 46 : 9), root.height - 126))
            readonly property bool hides: turner.thing !== null && turner.visible && turner.thing.id === thing.id && turner.x < x + width && turner.x + 26 > x && turner.y < plain + 28 && turner.y + 26 > plain   // the handle of what is out of the picture
            y: !hides ? plain : turner.y + 60 < root.height - 98 ? turner.y + 34 : turner.y - 36; z: named ? 1 : 0
            Rectangle { anchors.fill: parent; radius: 8; color: "#f0101217"; border.width: 1; border.color: tag.thing.placed ? "#40ffffff" : T.lamp }
            Row {
                id: inner
                anchors.centerIn: parent; spacing: 8
                Txt { text: tag.thing.name; size: 14; strong: true }
                Txt { visible: tag.named && tag.thing.placed; text: tag.thing.where; size: 14; color: T.muted }
                Txt { visible: !tag.thing.on; text: "Off"; size: 14; color: T.warn }
                Txt { visible: !tag.thing.placed; text: "Place me"; size: 14; strong: true; color: T.lamp }
            }
        }
    }
    Loader { id: marks   // the ends of the one strip that is chosen
        readonly property rect within: Qt.rect(root.stage.x + 6, root.stage.y + 54, root.stage.width - 12, root.stage.height - 108)   // for their names
        active: K.ids.length === 1 && turner.thing !== null && turner.thing.line.length > 0 && hand.what !== "move"; anchors.fill: parent
        sourceComponent: !turner.thing || ["screen", "place"].indexOf(turner.thing.way) >= 0 ? null : turner.thing.way ? parts : ends
        Component { id: parts; PartMarks { s: root.s; origin: Qt.point(root.px(0), root.py(0)); bounds: marks.within } }
        Component { id: ends; EndMarks { thing: turner.thing; shun: turner.visible ? Qt.point(turner.x + 13, turner.y + 13) : null; s: root.s; origin: Qt.point(root.px(0), root.py(0)); bounds: marks.within } }
    }
    DeskRegions { id: over; anchors.fill: parent; page: root; visible: root.editing }
    DeskPictures { id: laid; anchors.fill: parent; page: root; visible: root.laying }
    DeskNodes { id: nodes; anchors.fill: parent; page: root; visible: root.tab === "mesh" }
    MouseArea { visible: root.preview; x: root.stage.x; y: root.stage.y; width: root.stage.width; height: root.stage.height; cursorShape: Qt.CrossCursor; onClicked: e => root.wave(root.mx(e.x + x), root.my(e.y + y)); onWheel: e => root.zoom(Math.pow(1.0018, e.angleDelta.y), e.x + x, e.y + y) }
    Rectangle {   // what is shown alone
        visible: root.editing && G.alone.kind !== ""; x: root.stage.x + 8; y: 120 + root.low; width: only.implicitWidth + 20; height: 36; radius: 9; color: "#f0101217"; border.width: 1; border.color: T.lamp
        Row { id: only; x: 14; height: parent.height; spacing: 6
            Txt { height: parent.height; size: 14; text: "Only " + G.alone.name + " is shown"; Accessible.role: Accessible.StaticText; Accessible.name: text }
            Btn { width: 30; height: 30; anchors.verticalCenter: parent.verticalCenter; flat: true; sign: "x"; iconSize: 16; hint: "Show everything again"; onClicked: G.isolate(G.alone.kind, G.alone.which) } }
    }
    HoverHandler { enabled: L.on; onHoveredChanged: tell(); onPointChanged: tell(); function tell() { const p = point.position, s = root.stage; if (hovered && p.x > s.x && p.x < s.x + s.width && p.y > s.y + 60 && p.y < root.foot) L.over(root.mx(p.x), root.my(p.y), Math.min(12 / root.s, G.mesh.apart * .5)); else L.over(0, 0, -1) } }
    NetSays { x: root.stage.x; width: root.stage.width; height: root.foot; line: (G.alone.kind && root.editing ? 164 : 120) + root.low; at: n => Qt.point(root.px(n.x) - x, root.py(n.y)) }
    Binding { target: L; property: "place"; value: root.Window.visibility === Window.Hidden || root.Window.visibility === Window.Minimized ? "" : "desk" }
    Component.onDestruction: { K.drop(); if (L.place === "desk") L.place = "" }   // the next page may be there already, by a key while the mouse held something
    Row {
        id: bar
        x: root.stage.x + 8; y: 76; spacing: 8
        Segment { height: 36; pad: root.tight ? 8 : 12; value: G.tab; options: [{name: "layout", label: "Layout"}, {name: "mesh", label: "Mesh"}, {name: "regions", label: "Regions"}, {name: "pictures", label: "Pictures"}, {name: "preview", label: "Preview"}]; onPicked: n => G.setTab(n) }
        Btn { id: simulate; sign: "net"; text: root.stage.width > 640 ? "Simulate" : ""; hint: text ? "Shows on the mesh what the lights show now" : "Simulate"; checkable: true; checked: L.on; onClicked: L.toggle() }
        Item { visible: apart.visible && !root.low; width: 88; height: 36 }
        Row {
            visible: root.tab === "regions"; spacing: 4; leftPadding: root.tight ? 0 : 8
            Repeater {
                model: [["arrow", "mouse-pointer-2", "Choose, move and pull regions"], ["box", "draw-box", "Draw a rectangle"], ["ellipse", "draw-ellipse", "Draw an ellipse"], ["polygon", "draw-polygon", "Draw a polygon, corner by corner"]]
                Btn { required property var modelData; sign: modelData[1]; hint: modelData[2]; checked: G.tool === modelData[0]; onClicked: G.setTool(modelData[0]) }
            }
        }
        Row {
            visible: root.tab === "mesh"; spacing: 4; leftPadding: root.tight ? 0 : 8
            Btn { sign: "mouse-pointer-2"; hint: "Choose nodes one by one or with a frame"; checked: !nodes.painting; onClicked: nodes.painting = false }
            Btn { sign: "pencil"; hint: "Choose nodes with a brush"; checked: nodes.painting; onClicked: nodes.painting = true }
        }
    }
    Rectangle { visible: apart.visible; anchors.fill: apart; radius: 8; color: "#101217" }
    Field { id: apart; visible: L.on; x: bar.x + simulate.x + (root.low ? 0 : simulate.width + bar.spacing); y: bar.y + root.low; width: 88; height: 36; say: "Distance between nodes"; value: G.mesh.number; unit: K.unit; onEntered: t => G.setSpacing(t) }
    Row {
        x: root.stage.x + root.stage.width - width - 8; y: root.foot - 92; spacing: 6
        Btn { sign: "zoom-out"; hint: "Smaller"; onClicked: root.zoom(.8, root.px(root.mid.x), root.py(root.mid.y)) }
        Btn { sign: "zoom-in"; hint: "Larger"; onClicked: root.zoom(1.25, root.px(root.mid.x), root.py(root.mid.y)) }
        Btn { text: "Whole desk"; size: 14; hint: "Show all of the desk"; checked: K.space.room && root.fitted === "desk"; onClicked: root.show("desk") }
        Btn { text: "With the walls"; size: 14; hint: "Show everything around the desk too"; visible: K.space.room; checked: root.fitted === "room"; onClicked: root.show("room") }
    }
    NothingHere { visible: root.layout && !K.things.length; x: root.stage.x + (root.stage.width - width) / 2; y: root.stage.y + (root.stage.height - height) / 2; later: "Everything that is found comes to lie here by itself. The size of the desk can be entered already." }
    Item {   // how long things are
        id: scale
        readonly property real unit: ({mm: 1, cm: 10})[K.unit] || 25.4
        readonly property real span: [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000].find(n => n * unit * root.s >= 54) || 0
        x: root.stage.x + 8; y: root.foot - 84; width: span * unit * root.s; height: 24
        Rectangle { y: 19; width: parent.width; height: 2; color: T.muted }
        Rectangle { y: 14; width: 2; height: 7; color: T.muted } Rectangle { x: parent.width - 2; y: 14; width: 2; height: 7; color: T.muted }
        Txt { x: 6; height: 16; size: 13; color: T.muted; text: scale.span + " " + K.unit }
    }
    Rectangle {   // one line of help, or what went wrong
        readonly property bool calm: root.layout && K.calm !== "" && !D.message && !K.ids.length && !root.pulling
        x: root.stage.x + (root.stage.width - width) / 2; y: root.foot - 46; width: said.implicitWidth + 28; height: 34; radius: 17; color: "#d90b0c0f"; border.width: 1; border.color: "#40ffffff"
        Row {
            id: said
            anchors.centerIn: parent; spacing: 10
            Txt { objectName: "help line"; height: 34; size: 14; color: D.message && D.messageIsTrouble ? T.warn : T.muted
                text: D.message || (parent.parent.calm ? "This profile does not answer clicks" : root.preview ? "Click anywhere to start a wave" : root.editing ? root.help() : root.laying ? laid.help : root.hint) }
            Btn { visible: parent.parent.calm; anchors.verticalCenter: parent.verticalCenter; height: 26; size: 14; text: "Add waves"; hint: "Water over " + K.calm; onClicked: K.addWaves() }
        }
    }
    Rectangle { visible: !root.preview; y: 60; width: root.before - 12; height: root.height - 60; color: "#e60b0c0f" }
    DeskList { visible: !root.preview; picture: view; keys: e => over.key(e); x: 16; y: 74; width: root.before - 36; height: root.height - 90 }
    DeskLayers { id: layers; visible: root.tab === "regions"; x: root.stage.x + 4; width: root.stage.width - 8; height: Math.min(wanted, Math.max(108, root.height * .27)); y: root.height - height - 16 }
    Panel { id: side; visible: !root.preview; x: root.width - 300; y: 74; width: 284; height: root.height - 90 }
    DeskSide { visible: !root.preview && !region.active; anchors.fill: side; anchors.margins: 16; anchors.rightMargin: 8 }
    Loader { id: region; active: root.laying || root.tab === "mesh" || root.tab === "regions" && G.one.name !== ""; anchors.fill: side; anchors.margins: 16; anchors.rightMargin: 8; sourceComponent: root.laying ? lay : root.tab === "mesh" ? net : zone
        Component { id: zone; DeskRegion {} }
        Component { id: lay; DeskPicture {} }
        Component { id: net; DeskMesh {} } }
}

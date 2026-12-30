import QtQuick
// A strip as it lies, large and lit as it is now: on the desk from above, or behind a monitor or at a ready-made place from the front. Its start and end can be dragged here.
// Its corners can be used while it is `placing`; else the page chooses lights on it, whose places it gets from `spots`.
Item {
    id: root
    property string which                  // its id
    property bool placing: false
    property var covered: []               // lights to mark
    readonly property var one: K.one       // held, as each question to the desk is answered anew
    readonly property var space: K.space
    readonly property var thing: one.id === which ? K.things.find(t => t.id === which) || null : null
    readonly property bool front: thing !== null && (thing.way === "screen" || thing.way === "place")
    readonly property string caption: front ? Y.now.caption || "Seen from the front" : walls ? "Your room from above" : "Your desk from above"
    readonly property bool walls: space.room === true && (one.ends || {}).edge === "room"
    readonly property var laid: {          // how a small picture shows it: {thing, frame that has to be in sight, body round which it lies, x, y, across, down, angle}, or null for a plain bar
        const none = {x: 0, y: 0, across: 0, down: 0, angle: 0}, now = front ? Y.now : null
        if (!thing) return null
        if (now) return now.view ? Object.assign(none, {thing: now.view, frame: [now.wide || 1, now.high || 1], body: now.thing}) : null
        if (["under", "desk"].includes((one.ends || {}).edge)) return {thing: thing, frame: [space.width, space.depth], body: {x: -space.width / 2, y: -space.depth / 2, wide: space.width, high: space.depth}, x: thing.x, y: thing.y, across: thing.across, down: thing.down, angle: thing.angle}
        return thing.runs.length > 1 ? Object.assign(none, {thing: thing, frame: [0, 0], across: thing.across, down: thing.down, angle: thing.angle}) : null
    }
    readonly property var box: thing ? [Math.max(space.width / 2, Math.abs(thing.x) + thing.across), Math.max(space.depth / 2, Math.abs(thing.y) + thing.down)] : [1, 1]
    property real kept: 0                  // the scale while a corner is pulled: a strip that grows under the mouse must not shrink its picture
    readonly property real s: kept || Math.max(.001, Math.min((width - 130) / 2 / box[0], (height - 84) / 2 / box[1]))
    readonly property var pieces: {        // [{light, x, y, long, angle}], the middle of each light in this picture
        const seen = front ? Y.now.view : thing, picture = shown.item
        if (!seen || !seen.runs || front && !(picture && picture.origin)) return []
        const by = front ? picture.s : s, at = front ? picture.origin : Qt.point(width / 2 + thing.x * s, height / 2 + thing.y * s), turn = front ? 0 : thing.angle * Math.PI / 180, c = Math.cos(turn), n = Math.sin(turn), found = []
        for (const run of seen.runs) {
            const lights = run.to - run.from, dx = run.b[0] - run.a[0], dy = run.b[1] - run.a[1]
            for (let i = Math.max(0, Math.ceil(run.from - .5)); lights > 0 && i + .5 < run.to && i < thing.count; i++) {
                const share = (i + .5 - run.from) / lights, x = run.a[0] + dx * share, y = run.a[1] + dy * share
                found.push({light: i, x: at.x + (x * c - y * n) * by, y: at.y + (x * n + y * c) * by, long: Math.hypot(dx, dy) / lights * by, angle: Math.atan2(dy, dx) + turn})
            }
        }
        return found
    }
    readonly property real thick: thing ? Math.max(5, thing.tape * s) : 5
    readonly property var spots: pieces.map(p => {   // a frame around each, large enough to hit
        const w = Math.max(14, Math.abs(Math.cos(p.angle)) * p.long + 8), h = Math.max(14, Math.abs(Math.sin(p.angle)) * p.long + 8)
        return {light: p.light, x: p.x - w / 2, y: p.y - h / 2, w: w, h: h}
    })
    clip: true
    onWhichChanged: K.select([which], "only")
    Rectangle {
        readonly property var walls: space.box || [0, 0, 0, 0]
        visible: root.walls; x: root.width / 2 + walls[0] * root.s; y: root.height / 2 + walls[1] * root.s; width: (walls[2] - walls[0]) * root.s; height: (walls[3] - walls[1]) * root.s
        color: "#0fffffff"; border.width: 2; border.color: "#4a4f5a"
    }
    Rectangle {
        visible: !root.front; objectName: "desk from above"; anchors.centerIn: parent; width: space.width * root.s; height: space.depth * root.s; radius: 6; border.width: 1; border.color: "#4a4f5a"
        gradient: Gradient { GradientStop { position: 0; color: "#23262d" } GradientStop { position: 1; color: "#17191e" } }
    }
    Loader {
        id: shown
        active: root.thing !== null; anchors.fill: parent
        sourceComponent: root.front ? screen : above
        Component { id: screen; StripFront { placing: root.placing; caption: false } }
        Component { id: above; Item {
            Item { x: root.width / 2 + root.thing.x * root.s; y: root.height / 2 + root.thing.y * root.s; rotation: root.thing.angle
                StripView { thing: root.thing; mm: root.s; body: false }
                StripView { thing: root.thing; mm: root.s } }
        } }
    }
    Repeater {   // each light for a screen reader, with a line on both sides of those that are chosen
        model: root.placing ? 0 : root.pieces.length
        Item {
            id: piece
            required property int index
            readonly property var one: root.pieces[index] || {light: -1, x: 0, y: 0, long: 0, angle: 0}
            readonly property bool on: root.covered.indexOf(one.light) >= 0
            x: one.x - width / 2; y: one.y - height / 2; width: Math.max(1, one.long); height: root.thick + 10; rotation: one.angle * 180 / Math.PI
            Accessible.role: Accessible.Button; Accessible.name: "Light " + (one.light + 1); Accessible.selected: on; Accessible.onPressAction: D.pick(one.light, false, false)
            Rectangle { visible: piece.on; width: parent.width + .5; height: 2; color: "white" }
            Rectangle { visible: piece.on; width: parent.width + .5; height: 2; y: parent.height - 2; color: "white" }
        }
    }
    Loader {
        active: root.thing !== null && !root.front; anchors.fill: parent
        sourceComponent: Item {
            PartMarks { visible: root.placing && root.thing.way === "segments"; onPullingChanged: root.kept = pulling ? root.s : 0; Component.onDestruction: root.kept = 0; anchors.fill: parent; s: root.s; origin: Qt.point(root.width / 2, root.height / 2) }
            EndMarks { visible: root.thing.way === ""; places: root.placing; anchors.fill: parent; thing: root.thing; s: root.s; origin: Qt.point(root.width / 2, root.height / 2); bounds: Qt.rect(4, 4, root.width - 8, root.height - 8) }
        }
    }
}

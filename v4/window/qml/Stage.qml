import QtQuick
import QtQuick.Effects
// All of the setup in one picture, lit as it is now: the desk from above with what lies on it, behind it each monitor with a strip from the front, and beside them the strips elsewhere in
// the room. A click on a device opens it. Nothing can be moved here, which is what the page Desk is for.
Item {
    id: root
    property string pointed                       // the device under the mouse, here or in a list beside this
    property int row: 0                           // of the colors, 0 the live one
    property Item like: null                      // another one of these with the same devices, whose answers of the desk are used: for small pictures
    readonly property real rim: like ? 12 : 40
    signal opened(string id)
    property var ids: []                          // of the devices to show
    readonly property var things: { if (like) return like.things; const all = K.things; return all.filter(t => ids.indexOf(t.id) >= 0) }   // held, as each question to the desk is answered anew
    readonly property var space: like ? like.space : K.space
    property var behind: []                       // of those that stand back
    property var away: []                         // of those that can't be reached: they are drawn without light
    property real under: 0                        // left free below
    property bool plain                           // no ground of its own
    property real aside: 0                        // covered by something at the right: the light goes on below it
    readonly property var lies: { if (like) return like.lies; const now = Y.now, found = {}; for (const t of things) if (t.line.length) found[t.id] = Y.lying(t.id); return found }   // Y.now: asked again after each change
    readonly property var flat: things.filter(t => !upright(t))
    readonly property var screens: things.filter(t => t.way === "screen")
    readonly property var far: things.filter(t => t.way !== "screen" && upright(t))
    function shines(t) { return t.on === true && !away.includes(t.id) }
    function upright(t) { return t.way === "screen" || t.way === "place" && t.far }
    readonly property real wall: screens.length || far.length ? 500 : 0      // mm of the wall behind the desk that are in the picture
    readonly property var box: {                  // [left, back, right, front] of the desk that is in the picture: only what is used, so that a keyboard alone is large
        const w = space.width / 2, d = space.depth / 2
        let b = null
        for (const t of [...flat, ...screens.map(t => ({x: t.x, y: -d, across: 340, down: 0}))]) {
            const one = [t.x - t.across, t.y - t.down, t.x + t.across, t.y + t.down]
            b = b ? [Math.min(b[0], one[0]), Math.min(b[1], one[1]), Math.max(b[2], one[2]), Math.max(b[3], one[3])] : one
        }
        if (!b || wall) b = b ? [b[0], -d, b[2], Math.max(b[3], 0)] : [-w, -d, w, d]
        if (b[2] - b[0] > .55 * space.width && !(like && !wall)) b = [Math.min(b[0], -w), b[1], Math.max(b[2], w), b[3]]   // the most of the desk: then all of it
        const wide = Math.max(620, b[2] - b[0] + (like && !wall ? 60 : 160)), mid = (b[0] + b[2]) / 2
        return [mid - wide / 2, b[1] - (wall ? 0 : 70), mid + wide / 2, b[3] + 70]
    }
    readonly property real room: width - aside
    readonly property real s: Math.max(.05, Math.min((room - rim) / (box[2] - box[0]), (height - under - rim) / (box[3] - box[1] + wall)))
    readonly property real x0: room / 2 - (box[0] + box[2]) / 2 * s                          // where the middle of the desk is
    readonly property real y0: (height - under) / 2 - (box[1] - wall + box[3]) / 2 * s
    readonly property real back: y0 - space.depth / 2 * s                                      // the edge of the desk behind
    clip: true
    Accessible.ignored: like !== null; Accessible.role: Accessible.Graphic; Accessible.name: "Your desk with all lights as they are now"
    Rectangle { visible: !root.plain; anchors.fill: parent; gradient: Gradient { GradientStop { position: 0; color: "#0d0f13" } GradientStop { position: 1; color: "#060709" } } }
    component Thing: Item {        // dimmed while another one is pointed at
        property var t: ({id: ""})
        opacity: (root.pointed ? root.pointed !== t.id : root.behind.includes(t.id)) ? .3 : 1; Behavior on opacity { NumberAnimation { duration: 180 } }
    }
    component Laid: Thing {
        x: root.x0 + t.x * root.s; y: root.y0 + t.y * root.s; rotation: t.angle || 0
    }
    Repeater {   // the light of strips below the desk and beside it
        model: root.flat.length
        Laid { required property int index; t: root.flat[index] || t; visible: root.shines(t) && t.line.length > 0; 
            Loader { active: parent.visible; sourceComponent: Item { StripView { row: root.row; thing: root.flat[index] || {runs: []}; mm: root.s; body: false } StripView { row: root.row; thing: root.flat[index] || {runs: []}; mm: root.s } } } }
    }
    RectangularShadow { visible: !root.like; anchors.fill: table; radius: 10; blur: 60; offset.y: 16; color: "#b0000000" }
    Rectangle {
        id: table; visible: !root.like || root.wall > 0   // in small and without a wall only what lies on it
        x: root.x0 - width / 2; y: root.back; width: root.space.width * root.s; height: root.space.depth * root.s; radius: 8; border.width: 1; border.color: "#3a3e47"
        gradient: Gradient { GradientStop { position: 0; color: "#d824272e" } GradientStop { position: 1; color: "#e8161a1f" } }
    }
    Repeater {
        model: root.screens.length
        Thing { id: stands
            required property int index
            t: root.screens[index] || t
            width: 1400 * root.s; height: 900 * root.s; x: root.x0 + (t.x || 0) * root.s - width / 2; y: root.back + 30 * root.s - height / 2 - tall / 2
            readonly property var how: (root.lies[t.id] || {}).frame ? root.lies[t.id] : {frame: [600, 340]}   // nobody knows yet how one lies that was just taken away
            readonly property real tall: how.frame[1] * 1.13 * root.s
            Portrait { anchors.fill: parent; lying: stands.how.thing ? stands.how : null; number: stands.t.number || 0; most: root.s; aside: 0; glow: root.shines(stands.t) ? .95 : 0; row: root.shines(stands.t) ? root.row : -1 }
        }
    }
    Repeater {   // elsewhere in the room: one after the other beside the monitors, first at the left
        model: root.far.length
        Thing { id: hangs
            required property int index
            t: root.far[index] || t
            readonly property real free: root.room / 2 - (root.screens.length ? 400 * root.s : 0)
            readonly property int row: Math.floor(index / 2)
            width: Math.min(250, free - 24) / (Math.floor((root.far.length - 1) / 2) + 1); height: Math.max(90, root.back - 36)
            x: index % 2 ? root.room - 16 - (row + 1) * width : 16 + row * width; y: 12
            Portrait { anchors.fill: parent; lying: (root.lies[hangs.t.id] || {}).thing ? root.lies[hangs.t.id] : null; number: hangs.t.number || 0; aside: 30; glow: root.shines(hangs.t) && (!root.like || lying) ? .95 : 0; row: root.shines(hangs.t) ? root.row : -1 }
        }
    }
    Repeater {
        id: here
        model: root.flat.length
        Laid { id: laid; required property int index
            t: root.flat[index] || t; z: 1 + (t.level || 0) / 1000
            readonly property bool strip: !!t.line && t.line.length > 0
            Loader { active: laid.strip; opacity: (root.lies[laid.t.id] || {}).below ? .3 : 1; sourceComponent: StripView { thing: laid.t; mm: root.s; row: root.shines(laid.t) ? root.row : -1 } }   // below the desk it only shines through a little
            DeviceView { visible: !laid.strip; anchors.centerIn: parent; number: laid.t.number || 0; row: root.shines(laid.t) ? root.row : -1; glow: root.shines(laid.t) && !root.like ? .85 : 0; raised: !root.like; legend: root.like ? 0 : 1; fill: !root.like ? .1 : shape && shape.kind === "mousepad" ? .3 : .62; mm: root.s; wide: shape ? laid.t.width / shape.width : 1; high: shape ? laid.t.height / shape.height : 1 }
            Rectangle { visible: !laid.strip && root.pointed === laid.t.id; anchors.centerIn: parent; width: (laid.t.width || 0) * root.s + 10; height: (laid.t.height || 0) * root.s + 10; radius: 10; color: "transparent"; border.width: 1; border.color: "#c0ffffff" }
        }
    }
    function find(x, y) {      // from the front to the back
        for (let i = 0; i < screens.length; i++) { const t = screens[i], f = (lies[t.id] || {}).frame || [0, 0], tall = f[1] * s, low = back + 30 * s; if (Math.abs(x - x0 - t.x * s) < f[0] * s / 2 + 12 && y < low && y > low - tall * 1.13 - 12) return t.id }
        if (y < back) for (let i = 0; i < far.length; i++) { const wide = Math.min(250, room / 2 - (screens.length ? 400 * s : 0) - 24) / (Math.floor((far.length - 1) / 2) + 1), row = Math.floor(i / 2), left = i % 2 ? room - 16 - (row + 1) * wide : 16 + row * wide; if (x > left && x < left + wide) return far[i].id }
        const id = K.at((x - x0) / s, (y - y0) / s, 8 / s)
        return flat.some(t => t.id === id) ? id : ""
    }
    MouseArea {
        enabled: !root.like; visible: enabled; anchors.fill: parent; hoverEnabled: true; cursorShape: root.pointed ? Qt.PointingHandCursor : Qt.ArrowCursor
        onPositionChanged: e => root.pointed = root.find(e.x, e.y)
        onExited: root.pointed = ""
        onClicked: e => { const id = root.find(e.x, e.y); if (id) root.opened(id) }
    }
}

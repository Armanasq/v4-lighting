import QtQuick
// A device in small with one effect, one layer or one profile, as the engine really draws it.
Rectangle {
    id: root
    property string what
    property int number: 0
    property real calm: 0
    property int row_: 0
    property string held
    color: "#050608"; radius: 5; clip: true
    function follow() {
        const wanted = visible && what ? what : ""
        if (wanted === held) return
        if (held) D.release(held)
        held = wanted
        if (held) row_ = D.hold(held)
    }
    onWhatChanged: follow()
    onVisibleChanged: follow()
    Component.onCompleted: follow()
    Component.onDestruction: if (held) D.release(held)
    // A strip that lies around something is shown so, if it is the one that is chosen: then all is known of where it is
    readonly property var shape: D.shapes[number] || null
    readonly property var thing: shape && shape.kind === "strip" && K.one.count === 1 && K.one.id === shape.id ? K.things.find(t => t.id === shape.id) || null : null
    readonly property bool front: thing !== null && thing.way === "screen"
    readonly property bool edged: thing !== null && ["under", "desk"].includes((K.one.ends || {}).edge)
    readonly property bool lies: thing !== null && (front ? !!Y.now.view : edged || thing.runs.length > 1)
    Loader {
        active: root.lies; anchors.fill: parent
        sourceComponent: Item {
            id: picture
            readonly property var frame: root.front ? [Y.now.wide || 1, Y.now.high || 1] : root.edged ? [K.space.width, K.space.depth] : [0, 0]
            readonly property var at: root.edged ? root.thing : {x: 0, y: 0, across: root.front ? 0 : root.thing.across, down: root.front ? 0 : root.thing.down}
            readonly property real s: Math.min((width - 16) / Math.max(1, frame[0], 2 * (Math.abs(at.x) + at.across)), (height - 16) / Math.max(1, frame[1], 2 * (Math.abs(at.y) + at.down)))
            Rectangle { visible: picture.frame[0] > 0; anchors.centerIn: parent; width: picture.frame[0] * picture.s; height: picture.frame[1] * picture.s; radius: 2; color: "#15171c"; border.width: 1; border.color: "#343943" }
            StripView { visible: root.held !== ""; x: picture.width / 2 + picture.at.x * picture.s; y: picture.height / 2 + picture.at.y * picture.s; rotation: root.front ? 0 : root.thing.angle
                thing: root.front ? Y.now.view : root.thing; mm: picture.s; row: root.row_; opacity: 1 - .4 * root.calm }
        }
    }
    DeviceView {
        id: view
        visible: !root.lies
        anchors.centerIn: parent
        number: root.number; row: root.held ? root.row_ : -1; fill: .62; legend: 0; calm: root.calm
        mm: shape ? Math.min((root.width - 8) / shape.width, (root.height - 8) / shape.height) : 1
    }
}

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
    property Item whole: null  // a Stage: it is shown on all devices as they stand there
    property var lying: null   // of StripMap, for a strip: it is shown as it lies. Worked out once for all of these, as every question to the desk costs
    Loader {
        active: root.whole !== null; anchors.fill: parent
        sourceComponent: Stage { like: root.whole; row: root.held ? root.row_ : -1; plain: true; away: root.whole.away; opacity: 1 - .4 * root.calm }
    }
    Loader {
        active: root.lying !== null && !root.whole; anchors.fill: parent
        sourceComponent: Item {
            id: picture
            readonly property var laid: root.lying || {thing: {runs: [], first: 0, seen: 1, tape: 10}, frame: [0, 0], x: 0, y: 0, across: 0, down: 0, angle: 0}
            readonly property real s: Math.min((width - 16) / Math.max(1, laid.frame[0], 2 * (Math.abs(laid.x) + laid.across)), (height - 16) / Math.max(1, laid.frame[1], 2 * (Math.abs(laid.y) + laid.down)))
            Rectangle { readonly property var body: picture.laid.body || {}
                visible: body.wide > 0; x: picture.width / 2 + (body.x || 0) * picture.s; y: picture.height / 2 + (body.y || 0) * picture.s; width: (body.wide || 0) * picture.s; height: (body.high || 0) * picture.s; radius: 2; color: "#15171c"; border.width: 1; border.color: "#343943" }
            StripView { visible: root.held !== ""; x: picture.width / 2 + picture.laid.x * picture.s; y: picture.height / 2 + picture.laid.y * picture.s; rotation: picture.laid.angle
                thing: picture.laid.thing; mm: picture.s; row: root.row_; opacity: 1 - .4 * root.calm }
        }
    }
    DeviceView {
        id: view
        visible: root.lying === null && !root.whole
        anchors.centerIn: parent
        number: root.number; row: root.held ? root.row_ : -1; fill: .62; legend: 0; calm: root.calm
        mm: shape ? Math.min((root.width - 8) / shape.width, (root.height - 8) / shape.height) : 1
    }
}

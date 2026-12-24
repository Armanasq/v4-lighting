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
    DeviceView {
        id: view
        anchors.centerIn: parent
        number: root.number; row: root.held ? root.row_ : -1; fill: .62; legend: 0; calm: root.calm
        mm: shape ? Math.min((root.width - 8) / shape.width, (root.height - 8) / shape.height) : 1
    }
}

import QtQuick
// The whole place with the chosen screen saver, small and as seen from the chair: the wall, the pictures on the monitors, and what lies on the desk. All of it is worked out by X.
Item {
    id: root
    clip: true
    // The shaders of the chosen one, one after the other, as those of the small pictures: see SaverPage
    property int drawn: 0
    readonly property string plays: X.all.saver
    onPlaysChanged: drawn = 0
    Timer { running: X.world !== null && root.drawn < 2; repeat: true; interval: 1; onTriggered: root.drawn++ }
    readonly property var desk: X.desk
    readonly property var screens: X.screens
    readonly property real flat: .42                // the desk is seen from its front edge, so it looks shallow
    readonly property real above: screens.reduce((most, s) => Math.max(most, s[1] + s[3]), 380) + 112
    readonly property real below: desk[1] * flat + 58
    readonly property real mm: Math.min(width / (screens.reduce((most, s) => Math.max(most, 2 * Math.abs(s[0]), 2 * Math.abs(s[0] + s[2])), desk[0]) + 90), height / (above + below))
    readonly property real base: above * mm + (height - (above + below) * mm) / 2      // where the desk begins
    Rectangle { anchors.fill: parent; color: "#050608" }
    SaverPicture { visible: X.wall !== null; anchors.fill: parent; world: root.drawn > 1 ? X.wall : null; rect: Qt.vector4d(-root.width / 2 / root.mm, -(root.height - root.base) / root.mm, root.width / root.mm, root.height / root.mm) }
    Repeater {
        model: X.world ? root.screens.length : 0
        Item {
            id: monitor
            required property int index
            readonly property var at: root.screens[index] || [0, 0, 1, 1]
            x: root.width / 2 + at[0] * root.mm; y: root.base - (at[1] + at[3]) * root.mm; width: at[2] * root.mm; height: at[3] * root.mm
            Rectangle { x: parent.width / 2 - width / 2; y: parent.height; width: 26 * root.mm; height: monitor.at[1] * root.mm + 8; color: "#0b0c0f" }
            Rectangle { x: parent.width / 2 - width / 2; y: parent.height + monitor.at[1] * root.mm + 2; width: 210 * root.mm; height: 60 * root.mm * root.flat; radius: height / 2; color: "#0b0c0f" }
            Rectangle { anchors.fill: parent; anchors.margins: -Math.max(3, 8 * root.mm); radius: 4; color: "#0b0c0f"; border.width: 1; border.color: "#22ffffff" }
            SaverPicture { anchors.fill: parent; visible: monitor.index === 0 || X.all.screens === "all"; world: root.drawn > 0 ? X.world : null; rect: Qt.vector4d(...monitor.at) }
        }
    }
    Repeater {
        model: X.lying.length
        Item {
            id: thing
            required property int index
            readonly property var one: X.lying[index] || {number: -1, x: 0, y: 0, angle: 0}
            x: root.width / 2 + one.x * root.mm; y: root.base + (one.y + root.desk[1] / 2) * root.flat * root.mm
            transform: Scale { yScale: root.flat }
            DeviceView { x: -width / 2; y: -height / 2; rotation: thing.one.angle; number: thing.one.number; row: X.lights; mm: root.mm; legend: 0; fill: .55 }
        }
    }
    FrameAnimation { running: X.world !== null && root.visible && root.Window.visibility !== Window.Minimized && root.Window.visibility !== Window.Hidden; onTriggered: X.world.tick() }
}

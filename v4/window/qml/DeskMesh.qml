import QtQuick
// The net over the desk: how close its nodes are, and what can be made of the chosen ones.
Item {
    id: root
    property var regions: G          // or V, that of the room
    readonly property bool tall: regions.place === "room"
    readonly property var choice: regions.choice
    component Note: Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text }
    component Head: Txt { size: 14; color: T.muted; height: 24; verticalAlignment: Text.AlignBottom; Accessible.role: Accessible.Heading; Accessible.name: text }
    Scroll {
        anchors.fill: parent; contentHeight: all.height + 8
        Column {
            id: all
            width: root.width - 8; spacing: 9
            Txt { text: "Mesh"; size: 19; strong: true; height: 26 }
            Note { text: "To see and measure the " + regions.place + ", to snap to, and to choose places. Its spacing changes nothing about your effects: they are as fine with a wide one." }
            Field { width: parent.width; label: "Spacing"; say: "Spacing of the mesh"; value: root.regions.mesh.number; unit: K.unit; onEntered: t => root.regions.setSpacing(t) }
            Note { visible: root.regions.mesh.many === true; color: T.warn; text: visible ? root.regions.mesh.says : "" }
            Row { visible: root.regions.mesh.many !== true; spacing: 8
                Rectangle { width: 10; height: 10; radius: 5; color: "transparent"; border.width: 1.5; border.color: T.lamp; anchors.verticalCenter: parent.verticalCenter }
                Txt { height: 24; size: 14; text: root.regions.mesh.says; Accessible.role: Accessible.StaticText; Accessible.name: text } }
            Note { text: "A light counts for the node nearest to it, so most nodes have none. That is normal." }
            Head { text: "Chosen" }
            Note { color: T.text; text: root.choice.text }
            Flow { width: parent.width; spacing: 8
                Btn { height: 34; size: 14; primary: enabled; enabled: root.choice.nodes.length > 0; sign: "draw-polygon"; iconSize: 16; text: "Make a region"; hint: root.tall ? "One box around all chosen nodes" : "Around the chosen nodes, one for each part that hangs together"; onClicked: root.regions.surround() }
                Btn { height: 34; size: 14; text: "None"; hint: "Choose no node"; enabled: root.choice.nodes.length > 0; onClicked: root.regions.pickNone() }
                Btn { height: 34; size: 14; text: "All with a light"; onClicked: root.regions.pickLit() }
            }
            Head { visible: root.choice.devices.length > 0; text: "Lights there" }
            Repeater {
                model: root.choice.devices.length
                Item {
                    id: row
                    required property int index
                    property var known: root.choice.devices[index] || known
                    width: all.width; height: 36
                    Txt { width: parent.width - 78; height: 18; size: 14; strong: true; text: row.known.name; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 12 }
                    Txt { y: 18; width: parent.width - 78; height: 17; size: 13; color: T.muted; text: row.known.text }
                    Btn { anchors.right: parent.right; height: 32; size: 14; text: "Open"; hint: "Choose these lights on the page of " + row.known.name; onClicked: { const one = row.known; D.open(one.id); D.select(one.lights, "only") } }
                }
            }
        }
    }
}

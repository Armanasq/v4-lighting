import QtQuick
import QtQuick.Effects
// A device that is there but not lit, and why.
Item {
    id: root
    property var device
    // A shape that is only guessed is not drawn as if it were known.
    readonly property bool drawn: device.number >= 0 && (!device.assumed || device.kind.includes("keyboard"))
    function ask() { A.open(device.id); window.go("adding") }   // nothing is switched on before the user has read what can go wrong
    Panel { anchors.fill: parent }
    Item {
        id: picture
        x: 18; y: 18; width: root.width * .36; height: parent.height - 36
        DeviceView { visible: root.drawn; layer.enabled: true; layer.effect: MultiEffect { brightness: .16; contrast: .25 } anchors.centerIn: parent; number: Math.max(0, root.device.number); row: -1; mm: shape ? Math.min(picture.width / shape.width, picture.height / shape.height) : 1 }
        Rectangle {   // our own drawing, of nothing in particular: the app does not know the shape of this one
            visible: !root.drawn; anchors.centerIn: parent
            readonly property bool mouse: root.device.kind === "Mouse"
            width: mouse ? 86 : 132; height: mouse ? 146 : 90; radius: mouse ? 42 : 10; border.width: 1; border.color: "#5c626e"
            gradient: Gradient { GradientStop { position: 0; color: "#343944" } GradientStop { position: .55; color: "#1b1e25" } GradientStop { position: 1; color: "#101217" } }
            Rectangle { visible: parent.mouse; x: 42.5; y: 4; width: 1; height: 58; color: "#090a0c" }
            Rectangle { visible: parent.mouse; x: 4; y: 62; width: 78; height: 1; color: "#090a0c" }
            Rectangle { visible: parent.mouse; x: 37; y: 18; width: 12; height: 32; radius: 6; color: "#0a0b0e"; border.width: 1; border.color: T.line }
            Icon { visible: !parent.mouse; anchors.centerIn: parent; name: root.device.kind.includes("lights") || root.device.unchosen ? "lightbulb" : "usb"; size: 34; ink: T.muted }
        }
    }
    Btn { anchors.right: parent.right; anchors.margins: 8; y: 8; z: 1; width: 32; height: 32; flat: true; sign: "info"; iconSize: 17; hint: "What is known about " + root.device.name; onClicked: facts.show(root.device.id) }
    Btn { visible: root.device.trying; anchors.right: parent.right; anchors.rightMargin: 44; y: 8; z: 1; width: 32; height: 32; sign: "power"; iconSize: 17; checked: true; hint: "Switch " + root.device.name + " off" + root.device.back; onClicked: D.switchOn(root.device.id, false) }
    implicitHeight: Math.max(206, says.height + 36)
    Column {
        id: says
        x: root.width * .36 + 38; y: 20; width: parent.width - x - 16; spacing: 4
        Name { device: root.device; size: 19; wraps: true; width: parent.width - (root.device.trying ? 72 : 28) }
        Txt { text: root.device.kind + "  ·  " + root.device.link; size: 14; color: T.muted; width: parent.width }
        Item { width: 1; height: 4 }
        Row {
            spacing: 8
            readonly property bool fine: !!root.device.controller || root.device.unlit === true   // nothing is wrong
            Icon { name: parent.fine ? "info" : "triangle-alert"; ink: parent.fine ? T.muted : T.warn; size: 16; anchors.verticalCenter: parent.verticalCenter }
            Txt { text: root.device.controller ? "Managed by " + root.device.controller : root.device.unlit ? "Settings only" : "Not lit"; strong: true; color: parent.fine ? T.text : T.warn }
        }
        Txt { visible: !root.device.controller; text: root.device.note; size: 14; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 9; verticalAlignment: Text.AlignTop }
        Btn { visible: root.device.switch && !root.device.on; height: 32; size: 14; sign: "power"; iconSize: 16; text: "Switch on"; hint: "What that means for " + root.device.name; onClicked: root.ask() }
        Btn { visible: root.device.unlit === true; height: 32; size: 14; sign: "settings"; iconSize: 16; text: "Open"; hint: "What " + root.device.name + " keeps itself"; onClicked: D.open(root.device.id) }
        Btn { visible: root.device.fix !== ""; height: 32; size: 14; text: D.status.action; onClicked: D.fix() }
        Btn { visible: root.device.setup && root.device.fix === ""; height: 32; size: 14; text: "Try it"; hint: "What that means for " + root.device.name; onClicked: root.ask() }
        Btn { visible: root.device.unchosen; height: 32; size: 14; sign: "usb"; iconSize: 16; text: "Choose its port"; hint: "Choose the port of " + root.device.name + " again"; onClicked: { A.open("serial"); window.go("adding") } }
    }
}

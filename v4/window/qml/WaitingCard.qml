import QtQuick
import QtQuick.Effects
// A device that is there but not lit, why, and what helps: a row in the list of the page Gear.
Item {
    id: root
    property var device
    readonly property bool drawn: device.number >= 0 && (!device.assumed || device.kind.includes("keyboard"))   // a shape that is only guessed is not drawn as if it were known
    readonly property bool fine: !!device.controller || device.unlit === true   // nothing is wrong
    function ask() { A.open(device.id); window.go("adding") }   // nothing is switched on before the user has read what can go wrong
    HoverHandler { id: beside }
    height: Math.max(78, says.height + 22)
    Rectangle {
        x: 10; y: 9; width: 86; height: 60; radius: 8; color: "#07080a"; border.width: 1; border.color: "#24ffffff"; clip: true
        DeviceView { visible: root.drawn; layer.enabled: true; layer.effect: MultiEffect { brightness: .16; contrast: .25 } anchors.centerIn: parent; number: Math.max(0, root.device.number); row: -1; mm: shape ? Math.min(70 / shape.width, 44 / shape.height) : 1 }
        Icon { visible: !root.drawn; anchors.centerIn: parent; name: root.device.kind === "Mouse" ? "mouse" : root.device.kind.includes("eyboard") ? "keyboard" : root.device.kind.includes("ights") || root.device.unchosen ? "lightbulb" : "usb"; size: 26; ink: T.muted }
    }
    Row {
        id: tools
        anchors.right: parent.right; anchors.rightMargin: 8; y: 6; spacing: 4; z: 1
        Btn { visible: root.device.trying; width: 30; height: 28; sign: "power"; iconSize: 15; checked: true; hint: "Switch " + root.device.name + " off" + root.device.back; onClicked: D.switchOn(root.device.id, false) }
        Btn { width: 30; height: 28; flat: true; sign: "info"; iconSize: 16; hint: "What is known about " + root.device.name; onClicked: facts.show(root.device.id) }
    }
    Column {
        id: says
        x: 108; y: 8; width: parent.width - x - 14; spacing: 4
        Name { device: root.device; size: 17; wraps: true; plain: true; near: beside.hovered; width: parent.width - tools.width }
        Row { spacing: 8; visible: root.fine
            Icon { name: "info"; ink: T.muted; size: 15; anchors.verticalCenter: parent.verticalCenter }
            Txt { size: 14; strong: true; text: root.device.controller ? "Managed by " + root.device.controller : "Settings only" } }
        Txt { visible: !root.device.controller; text: root.device.note; size: 14; width: parent.width; wrapMode: Text.WordWrap; color: root.fine ? T.muted : T.text; Accessible.role: Accessible.StaticText; Accessible.name: text }
        Item { width: 1; height: 2; visible: act.visible }
        Row { id: act; spacing: 8; visible: children.length > 0
            Btn { visible: root.device.switch && !root.device.on; height: 32; size: 14; sign: "power"; iconSize: 16; text: "Switch on"; hint: "What that means for " + root.device.name; onClicked: root.ask() }
            Btn { visible: root.device.unlit === true; height: 32; size: 14; sign: "settings"; iconSize: 16; text: "Open"; hint: "What " + root.device.name + " keeps itself"; onClicked: D.open(root.device.id) }
            Btn { visible: root.device.fix !== ""; height: 32; size: 14; text: D.status.action; onClicked: D.fix() }
            Btn { visible: root.device.setup && root.device.fix === ""; height: 32; size: 14; text: "Try it"; hint: "What that means for " + root.device.name; onClicked: root.ask() }
            Btn { visible: root.device.unchosen; height: 32; size: 14; sign: "usb"; iconSize: 16; text: "Choose its port"; hint: "Choose the port of " + root.device.name + " again"; onClicked: { A.open("serial"); window.go("adding") } } }
    }
    Rectangle { x: 108; width: parent.width - x - 12; height: 1; y: parent.height - 1; color: "#14ffffff" }
}

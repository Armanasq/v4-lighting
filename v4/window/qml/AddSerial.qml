import QtQuick
// Light strips behind a serial port. No port is opened before the user has named it and pressed the button.
Scroll {
    id: root
    property bool wide
    readonly property var all: A.serial
    readonly property var none: ({id: "", name: "Choose the port"})
    property string port
    property string protocol: "adalight"
    property string speed: "115200"
    readonly property var chosen: all.ports.find(p => p.id === port) || none
    readonly property real half: wide ? (width - 10 - 16) / 2 : width - 10
    contentHeight: Math.max(left.height, right.y + right.height) + 8
    Item {
        id: left
        width: root.half; height: form.height + 28
        Panel { anchors.fill: parent }
        Column {
            id: form
            x: 18; y: 14; width: parent.width - 36; spacing: 8
            Txt { height: 26; size: 17; strong: true; text: "Strip on a serial port" }
            Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; Accessible.role: Accessible.StaticText; Accessible.name: text
                text: "Anything can be behind such a port, also a 3D printer or another machine, and colors sent there could set it off. Choose only the port of your strip." }
            Txt { visible: !root.all.ports.length; width: parent.width; wrapMode: Text.WordWrap; size: 14; text: "No free serial port was found. Plug the strip in and open this page again." }
            Choice { visible: root.all.ports.length > 0; width: parent.width; say: "Port"; options: root.all.ports.map(p => p.name); value: root.chosen.name; onPicked: name => root.port = root.all.ports.find(p => p.name === name).id }
            Item { visible: root.all.ports.length > 0; width: parent.width; height: 34
                Txt { width: 110; height: 34; size: 14; color: T.muted; text: "What it speaks" }
                Segment { x: 114; size: 14; pad: 11; value: root.protocol; options: [{name: "adalight", label: "Adalight"}, {name: "awa", label: "AWA"}, {name: "skydimo", label: "Skydimo"}]; onPicked: name => root.protocol = name } }
            Item { visible: root.all.ports.length > 0; width: parent.width; height: 36
                Txt { width: 110; height: 36; size: 14; color: T.muted; text: "Speed in baud" }
                Choice { x: 114; width: parent.width - x; say: "Speed in baud"; options: root.all.speeds; value: root.speed; onPicked: name => root.speed = name } }
            Entered { visible: root.all.ports.length > 0; id: count; label: "LEDs"; from: "60" }
            Entered { visible: root.all.ports.length > 0; id: name; label: "Name"; from: "LED strip" }
            Txt { visible: root.all.ports.length > 0; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "All three are what the program on the board was made with. The length of the strip is set on the desk or in the room. A board without a serial number of its own has to be chosen here again each time it was unplugged or the computer was off: until then nothing is sent to it." }
            Btn { visible: root.all.ports.length > 0; primary: true; enabled: root.chosen.id !== ""; text: "Light it"; hint: "From now on the colors go to this port"; onClicked: A.lightStrip(root.chosen.id, root.protocol, root.speed, count.text, name.text) }
        }
    }
    Item {
        id: right
        visible: root.all.strips.length > 0
        x: root.wide ? root.half + 16 : 0; y: root.wide ? 0 : left.height + 12; width: root.half; height: visible ? strips.height + 28 : 0
        Panel { anchors.fill: parent }
        Column {
            id: strips
            x: 18; y: 14; width: parent.width - 36; spacing: 8
            Txt { height: 26; size: 17; strong: true; text: "Your strips" }
            Repeater { model: root.all.strips.length
                Item { id: strip; required property int index; property var one: root.all.strips[index] || one; width: strips.width; height: 44 + (why.visible ? why.height : 0)
                    Txt { width: parent.width - 110; height: 24; strong: true; text: strip.one.name }
                    Txt { y: 22; width: parent.width - 110; height: 20; size: 13; color: T.muted; text: strip.one.about }
                    Toggle { anchors.right: parent.right; anchors.rightMargin: 48; y: 10; say: "Light " + strip.one.name; checked: strip.one.on; onToggled: { A.switchStrip(strip.index, checked); checked = Qt.binding(() => strip.one.on) } }
                    Btn { anchors.right: parent.right; y: 4; sign: "trash-2"; hint: "Remove " + strip.one.name; onClicked: A.removeStrip(strip.index) }
                    Txt { id: why; y: 44; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: strip.one.state === "Lit" ? T.muted : T.warn; text: strip.one.state; Accessible.role: Accessible.StaticText; Accessible.name: text } } }
        }
    }
}

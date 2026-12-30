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
    readonly property bool again: all.strips.some(s => s.again)   // then that comes first: the form beside it would make a second strip
    contentHeight: Math.max(left.y + left.height, right.y + right.height) + 8
    Item {
        id: left
        x: root.wide && root.again ? root.half + 16 : 0; y: root.wide || !root.again ? 0 : right.height + 12
        width: root.half; height: form.height + 28
        Panel { anchors.fill: parent }
        Column {
            id: form
            x: 18; y: 14; width: parent.width - 36; spacing: 8
            Txt { height: 26; size: 17; strong: true; text: "Strip on a serial port" }
            Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; Accessible.role: Accessible.StaticText; Accessible.name: text
                text: "Anything can be behind such a port, also a 3D printer or another machine, and colors sent there could set it off. Choose only the port of your strip." }
            Txt { visible: !root.all.ports.length; width: parent.width; wrapMode: Text.WordWrap; size: 14; text: "No free serial port was found. Plug the strip in, and its port appears here." }
            Choice { visible: root.all.ports.length > 0; width: parent.width; say: "Port"; options: root.all.ports.map(p => p.name); value: root.chosen.name; onPicked: name => root.port = root.all.ports.find(p => p.name === name).id }
            Item { visible: root.all.ports.length > 0; width: parent.width; height: 34
                Txt { width: 110; height: 34; size: 14; color: T.muted; text: "What it speaks" }
                Segment { x: 114; size: 14; pad: 11; value: root.protocol; options: [{name: "adalight", label: "Adalight"}, {name: "awa", label: "AWA"}, {name: "skydimo", label: "Skydimo"}, {name: "blinkytape", label: "BlinkyTape"}]; onPicked: name => root.protocol = name } }
            Item { visible: root.all.ports.length > 0; width: parent.width; height: 36
                Txt { width: 110; height: 36; size: 14; color: T.muted; text: "Speed in baud" }
                Choice { x: 114; width: parent.width - x; say: "Speed in baud"; options: root.all.speeds; value: root.speed; onPicked: name => root.speed = name } }
            Entered { visible: root.all.ports.length > 0; id: count; label: "LEDs"; from: "60" }
            Entered { visible: root.all.ports.length > 0; id: name; label: "Name"; from: "LED strip" }
            Txt { visible: root.all.ports.length > 0; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "What it speaks, the speed and the number of LEDs have to be as in the program on the board. After it was unplugged or the computer was off, a board without a serial number of its own waits in “Your strips” until you choose its port again: something else could be there by then." }
            Item { visible: root.all.ports.length > 0 && root.protocol === "adalight"; width: parent.width; height: ask.height
                Asking { id: ask; width: parent.width - 60 }
                Toggle { id: greets; anchors.right: parent.right; y: 2; say: ask.say } }
            Btn { visible: root.all.ports.length > 0; primary: true; enabled: root.chosen.id !== ""; text: "Set it up"; hint: "Its length, supply and place come next. Nothing is sent before that"; onClicked: A.describeStrip(root.chosen.id, root.protocol, root.speed, count.text, name.text, greets.checked) }
        }
    }
    Item {
        id: right
        visible: root.all.strips.length > 0
        x: root.wide && !root.again ? root.half + 16 : 0; y: root.wide || root.again ? 0 : left.height + 12; width: root.half; height: visible ? strips.height + 28 : 0
        Panel { anchors.fill: parent }
        Column {
            id: strips
            x: 18; y: 14; width: parent.width - 36; spacing: 8
            Txt { height: 26; size: 17; strong: true; text: "Your strips" }
            Repeater { model: root.all.strips.length
                Column { id: strip; required property int index; property var one: root.all.strips[index] || one; width: strips.width; spacing: 6; bottomPadding: 8
                    Item { width: parent.width; height: Math.max(44, called.height + 20)
                        Txt { id: called; width: parent.width - 194; height: Math.max(24, implicitHeight); wrapMode: Text.WordWrap; strong: true; text: strip.one.name }
                        Txt { y: called.height; width: parent.width - 194; height: 20; size: 13; color: T.muted; text: strip.one.about }
                        Toggle { anchors.right: parent.right; anchors.rightMargin: 132; y: 10; say: "Light " + strip.one.name; checked: strip.one.on; onToggled: { A.switchStrip(strip.index, checked); checked = Qt.binding(() => strip.one.on) } }
                        Btn { anchors.right: parent.right; anchors.rightMargin: 44; y: 4; text: "Set up"; Accessible.name: "Set up " + strip.one.name; hint: "Its length, supply and place"; onClicked: A.changeStrip(strip.index) }
                        Btn { anchors.right: parent.right; y: 4; sign: "trash-2"; hint: "Remove " + strip.one.name; onClicked: A.removeStrip(strip.index) } }
                    Txt { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: strip.one.state === "Lit" ? T.muted : T.warn; Accessible.role: Accessible.StaticText; Accessible.name: text
                        text: strip.one.again ? "Its board has no serial number of its own. It was unplugged or the computer was off, so something else could be on that port now. Nothing is sent until you choose its port again. Its place, its profile and all else stay." : strip.one.state }
                    Choice { visible: strip.one.again; width: parent.width; say: "Port of " + strip.one.name; value: "Choose its port again"; options: root.all.free.map(p => p.name); onPicked: name => A.chooseStrip(strip.index, root.all.free.find(p => p.name === name).id) }
                    Item { visible: strip.one.says; width: parent.width; height: wait.height
                        Asking { id: wait; width: parent.width - 60 }
                        Toggle { anchors.right: parent.right; y: 2; say: strip.one.name + ": " + wait.say; checked: strip.one.greets; onToggled: { A.greetStrip(strip.index, checked); checked = Qt.binding(() => strip.one.greets) } } } } }
        }
    }
}

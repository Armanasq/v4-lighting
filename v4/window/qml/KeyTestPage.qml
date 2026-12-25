import QtQuick
// Which keys of a keyboard arrive, and whether its lights work. While it listens, no key does anything else in this window.
Item {
    id: root
    readonly property var now: E.now
    readonly property bool stopped: now.state === "stopped"
    readonly property real below: 252                       // height of the three panels
    readonly property real side: (width - 48 - 28) / 3
    onStoppedChanged: if (stopped) go.forceActiveFocus(Qt.TabFocusReason)   // so that Tab goes on from there
    Rectangle { anchors.fill: parent; color: "#0a0b0e" }
    Row {
        x: 16; y: 74; spacing: 12
        Btn { sign: "chevron-left"; hint: "Back to " + (D.page.name || ""); onClicked: E.close() }
        Txt { height: 36; size: 21; strong: true; text: "Key test" }
        Txt { height: 36; size: 15; color: T.muted; text: D.page.name || "" }
    }
    Row {
        y: 74; anchors.right: parent.right; anchors.rightMargin: 24; spacing: 8
        Btn { sign: "rotate-ccw"; text: "Start again"; hint: "Forget what arrived so far"; onClicked: E.restart() }
        Btn { id: go; primary: root.stopped; sign: root.stopped ? "keyboard" : "x"; text: root.stopped ? "Go on" : "Stop"; hint: root.stopped ? "The keys are for the test again" : "Holding Esc for 2 seconds does it too"; onClicked: root.stopped ? E.listen() : E.stop() }
    }
    Txt {
        y: 120; width: parent.width; height: 28; horizontalAlignment: Text.AlignHCenter; size: 18; strong: true; color: root.now.state === "listening" ? T.lamp : T.warn
        text: root.now.state === "listening" ? "Press each key once. To stop, hold Esc for 2 seconds" : root.stopped ? "Stopped. Your keys work this window again" : "Paused. Your keys go somewhere else now. Click this window to go on"
        Accessible.role: Accessible.StaticText; Accessible.name: text
    }
    DeviceView {   // dark, so that only the marks are seen, or as it is lit while its lights are tested
        id: view
        readonly property real space: root.height - 158 - root.below - 68
        number: Math.max(0, D.page.number || 0); row: root.now.light ? 0 : -1; glow: root.now.light ? 1.5 : 0
        mm: shape ? Math.min((root.width - 64) / shape.width, space / shape.height, 2.6) : 1
        x: (root.width - width) / 2; y: 158 + (space - height) / 2
        KeyArea { anchors.fill: parent; mm: view.mm; marks: root.now.marks || []; onPressed: light => E.look(light) }
    }
    Txt { x: 24; y: root.height - root.below - 56; width: parent.width - 48; height: 20; horizontalAlignment: Text.AlignHCenter; size: 14; color: T.muted; text: root.now.silent || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    component Said: Txt { property bool wrong: false; width: root.side - 36; wrapMode: Text.WordWrap; size: 15; color: wrong ? T.warn : T.muted; visible: text !== ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Row {
        x: 24; y: root.height - root.below - 24; spacing: 14
        Repeater {
            model: [keys, faults, lights]
            Item { required property var modelData; width: root.side; height: root.below; Panel { anchors.fill: parent } Loader { x: 18; y: 14; sourceComponent: modelData } }
        }
    }
    Component { id: keys
        Column { spacing: 6
            Said { size: 19; strong: true; color: T.text; text: root.now.count || "" }
            Rectangle { width: root.side - 36; height: 6; radius: 3; color: T.well; Rectangle { height: 6; radius: 3; color: T.lamp; width: parent.width * (root.now.share || 0) } }
            Said { text: root.now.missing || "" }
            Said { size: 17; strong: true; color: T.text; text: root.now.key || "" }
            Said { text: root.now.about || "" }
            Said { text: root.now.held || "" }
        }
    }
    Component { id: faults
        Column { spacing: 8
            Said { size: 19; strong: true; color: T.text; text: "Faults" }
            Said { wrong: root.now.chatters === true; text: root.now.chatter || "" }
            Said { size: 14; text: "Chatter is one press that arrives as two: the key is back within 30 ms, faster than a finger." }
            Said { wrong: root.now.sticks === true; text: root.now.stuck || "" }
            Said { wrong: root.now.strange === true; text: root.now.source || "" }
        }
    }
    Component { id: lights
        Column { spacing: 10
            Said { size: 19; strong: true; color: T.text; text: "Lights" }
            Segment { visible: root.now.able === true; pad: 10; value: root.now.light || "off"; onPicked: n => E.setLight(n === "off" ? "" : n)
                options: [{name: "off", label: "Off"}, {name: "red", label: "Red"}, {name: "green", label: "Green"}, {name: "blue", label: "Blue"}, {name: "white", label: "White"}] }
            Said { text: root.now.advice || "" }
        }
    }
}

import QtQuick
// What is connected but not lit. Opening this page or a device on it sends nothing: only the switches do something.
Item {
    id: root
    Component.onCompleted: { A.enter(); if (window.byKeys) begin.start() }
    Timer { id: begin; interval: 0; onTriggered: root.start() }   // not Qt.callLater(), which would still call it when the page is gone
    function start() { if (described) setUp.start(); else if (next.visible) light.forceActiveFocus(Qt.TabFocusReason); else if (A.at === "network") network.start(); else back.forceActiveFocus(Qt.TabFocusReason) }
    readonly property var all: A.waiting
    readonly property var setup: A.setup
    readonly property bool described: setup.at === A.at   // a strip is being set up
    readonly property var none: ({id: "", name: "", about: "", why: "", ways: [], outputs: [], told: "", warn: "", keeps: false, after: "", fix: "", called: "", twins: 1, unlit: false})
    readonly property var one: all.find(d => d.id === A.at) || none
    readonly property bool wide: width >= 1300
    property Item held   // what has the keyboard on this page. It may be gone with its part of the page, as Cancel is: then the first field of what is there now gets it
    readonly property Item typed: Window.activeFocusItem
    readonly property bool lost: !!held && !held.visible   // Qt leaves the keyboard with it, or gives it to what is beside it
    onTypedChanged: { if (window.keyed) held = typed; else if (typed && typed.focusReason === Qt.MouseFocusReason) held = null }
    onLostChanged: if (lost) soon.start()
    Timer { id: soon; interval: 0; onTriggered: { const gone = root.lost; if (gone) root.held = null; if (gone && !(window.keyed && root.typed.visible)) root.start() } }
    readonly property var again: A.serial.strips.find(s => s.again)   // a strip that waits for its port
    Row {
        x: 24; y: 74; spacing: 14; height: 40
        Btn { id: back; anchors.verticalCenter: parent.verticalCenter; sign: "chevron-left"; hint: "All gear"; onClicked: window.go("gear") }
        Txt { height: parent.height; text: "Add lights"; size: 25; strong: true }
        Txt { height: parent.height; size: 14; color: D.message && D.messageIsTrouble ? T.warn : T.muted; width: root.width - x - 200; text: D.message || "What is connected but not lit, and lights that have to be looked for" }
    }
    Btn { visible: A.at !== "network" && A.at !== "serial" && D.devicesFound.length > 0; anchors.right: parent.right; anchors.rightMargin: 24; y: 76; sign: "refresh-cw"; text: D.searchBusy ? "Searching" : "Search again"; enabled: !D.searchBusy; onClicked: D.search() }
    Scroll {
        x: 24; y: 128; width: 298; height: root.height - y - 16; contentHeight: list.height
        Column {
            id: list
            width: 288; spacing: 4
            Txt { size: 13; color: T.muted; height: 24; text: "Connected, not lit" }
            Repeater { model: root.all.length
                AddEntry { required property int index; property var d: root.all[index] || d; width: 288; name: d.name; line: d.line; sign: d.sign; warn: d.try || d.trying; on: d.id === root.one.id; onClicked: A.open(d.id) } }
            Txt { visible: !root.all.length; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: D.searchBusy ? "Searching" : !D.devicesFound.length ? "Nothing with lights was found. Plug it in, then search again." : root.again ? "Everything else that is known to have lights is lit." : "Everything that is known to have lights is lit." }
            Btn { visible: !root.all.length && !D.devicesFound.length; sign: "refresh-cw"; text: D.searchBusy ? "Searching" : "Search again"; enabled: !D.searchBusy; onClicked: D.search() }
            Item { width: 1; height: 8 }
            Txt { size: 13; color: T.muted; height: 24; text: "Look for more" }
            AddEntry { width: 288; name: "Network and Bluetooth"; line: "WLED, Hue, Home Assistant, SP548E"; sign: "search"; on: A.at === "network"; onClicked: A.open("network") }
            AddEntry { visible: A.canSerial; width: 288; name: "Strip on a serial port"; line: root.again ? root.again.name + ": choose its port again" : "Arduino, ESP32, Pico, Skydimo"; warn: !!root.again; sign: "usb"; on: A.at === "serial"; onClicked: A.open("serial") }
        }
    }
    readonly property real top_: next.visible ? next.y + next.height + 12 : 128
    Item {   // a strip was just set up behind a monitor: what it is there for is one click away
        id: next
        visible: !!A.beyond.id && !root.described; x: 336; y: 128; width: root.width - x - 24; height: words.height + 32
        Panel { anchors.fill: parent; lit: true }
        Column {
            id: words
            x: 18; y: 16; width: parent.width - 36; spacing: 8
            Txt { width: parent.width; wrapMode: Text.WordWrap; size: 17; strong: true; text: "Let the screen go on at the wall?"; Accessible.role: Accessible.Heading; Accessible.name: text }
            Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text
                text: "With “" + (A.beyond.profile || "") + "” " + (A.beyond.name || "") + " shows on the wall what is at the edge of the picture. The screen is read only while this shows, and never saved or sent. The other lights stay as they are." }
            Row { spacing: 8
                Btn { id: light; primary: true; text: "Switch on " + (A.beyond.profile || ""); onClicked: A.lightWall(true) }
                Btn { text: "Not now"; hint: "It is among the ready-made profiles too"; onClicked: A.lightWall(false) } }
        }
    }
    AddNetwork { id: network; visible: A.at === "network" && !root.described; x: 336; y: root.top_; width: root.width - x - 14; height: root.height - y - 16; wide: root.wide }
    AddSerial { visible: A.at === "serial" && !root.described; x: 336; y: root.top_; width: root.width - x - 14; height: root.height - y - 16; wide: root.wide }
    SetUp { id: setUp; visible: root.described; x: 336; y: 128; width: root.width - x - 14; height: root.height - y - 16; one: root.described ? root.setup : ({}) }
    Scroll {
        visible: root.one.id !== ""
        x: 336; y: 128; width: root.width - x - 14; height: root.height - y - 16; contentHeight: Math.max(left.height, right.y + (right.visible ? right.height : 0)) + 8
        Column {
            id: left
            readonly property real half: root.wide ? (root.width - 336 - 24 - 16) / 2 : root.width - 336 - 24
            width: half; spacing: 12
            Item {
                width: parent.width; height: about.height + 28
                Panel { anchors.fill: parent }
                Column {
                    id: about
                    x: 18; y: 14; width: parent.width - 36; spacing: 8
                    Item { width: parent.width; height: 26
                        Txt { width: parent.width - kind.width - 16; height: 26; text: root.one.name; size: 19; strong: true; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 13 }
                        Txt { id: kind; anchors.right: parent.right; height: 26; size: 14; color: T.muted; text: root.one.about } }
                    Txt { size: 13; color: T.muted; height: 20; text: root.one.line === "Unplugged" ? "Not connected" : root.one.ways.length ? (root.one.unlit ? "Who can reach it" : "Who can light it") : root.one.line === "Stays off" ? "It stays as it is" : "Nothing can light it yet" }
                    Repeater { model: root.one.ways
                        Item { required property var modelData; width: about.width; height: Math.max(24, line.height)
                            Icon { visible: parent.modelData.used; y: 4; name: "check"; size: 16; ink: T.lamp }
                            Txt { x: 26; width: 110; height: 24; strong: true; text: parent.modelData.name }
                            Txt { id: line; x: 140; width: parent.width - 140; height: Math.max(24, implicitHeight); wrapMode: Text.WordWrap; size: 14; color: parent.modelData.new ? T.warn : T.muted; text: parent.modelData.line } } }
                    Txt { visible: root.one.why !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; text: root.one.why; Accessible.role: Accessible.StaticText; Accessible.name: text }
                    Btn { visible: root.one.fix !== ""; height: 34; primary: true; text: D.status.action; hint: D.status.about; onClicked: D.fix() }
                }
            }
            Item {   // in the words of the list, for this kind of device
                visible: root.one.told !== ""; width: parent.width; height: told.height + 24
                Panel { anchors.fill: parent }
                Icon { x: 18; y: 13; name: "triangle-alert"; ink: T.warn; size: 20 }
                Txt { id: told; x: 50; y: 12; width: parent.width - 68; wrapMode: Text.WordWrap; size: 15; text: root.one.told; Accessible.role: Accessible.StaticText; Accessible.name: text }
            }
            Item {   // before anything is switched on
                visible: root.one.warn !== ""; width: parent.width; height: warn.height + 24
                Panel { anchors.fill: parent }
                Icon { x: 18; y: 13; name: "triangle-alert"; ink: T.warn; size: 20 }
                Txt { id: warn; x: 50; y: 12; width: parent.width - 68; wrapMode: Text.WordWrap; size: 14; text: root.one.warn; Accessible.role: Accessible.StaticText; Accessible.name: text }
            }
            Item {
                visible: root.one.try || root.one.switch === true
                width: parent.width; height: go.height + 28
                Panel { anchors.fill: parent; lit: toggle.checked }
                Toggle { id: toggle; anchors.right: parent.right; anchors.rightMargin: 18; y: 18; say: (root.one.try ? "Try " : "Light ") + root.one.called
                    checked: root.one.try ? root.one.trying : root.one.on === true
                    onToggled: { if (root.one.try) A.attempt(root.one.id, checked); else D.switchOn(root.one.id, checked); checked = Qt.binding(() => root.one.try ? root.one.trying : root.one.on === true) } }
                Column {
                    id: go
                    x: 18; y: 14; width: parent.width - 100; spacing: 4
                    Txt { text: root.one.try ? "Try it" : "Light it"; size: 17; strong: true; height: 26 }
                    Txt { visible: root.one.twins > 1; width: parent.width; wrapMode: Text.WordWrap; size: 14; strong: true; Accessible.role: Accessible.StaticText; Accessible.name: text
                        text: root.one.twins === 2 ? "Two of this model are connected. This switch is for both, as they can't be told apart after a restart." : root.one.twins + " of this model are connected. This switch is for all of them, as they can't be told apart after a restart." }
                    Txt { visible: root.one.try === true; width: parent.width; wrapMode: Text.WordWrap; size: 14; strong: true; color: T.warn; text: "Nobody has tried this on a real one yet." }
                    Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text
                        text: [root.one.unlit ? "V4 Lighting asks it for its settings, and changes one only after you allowed that on its page. It sets no lights of it."
                                            : root.one.try ? "V4 Lighting sends it " + (root.one.keeps ? "one still picture, and the next only after your profile has stood still," : "colors,") + " with messages that others have published for it."
                                            : "It gets the colors of the profile, like the others." + (root.one.tried ? " This was tried on a real one." : ""), root.one.after].join(" ").trim() }
                    Btn { visible: root.one.unlit === true && root.one.try && root.one.trying; height: 34; text: "Open its page"; hint: "What " + root.one.called + " keeps itself"; onClicked: D.open(root.one.id) }
                }
            }
            Item {
                visible: root.one.ask === true; width: parent.width; height: 62
                Panel { anchors.fill: parent; lit: true }
                Txt { x: 18; height: parent.height; size: 17; strong: true; text: "Do you see the colors?"; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Row { anchors.right: parent.right; anchors.rightMargin: 18; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                    Btn { text: "Yes"; hint: "Keep it on"; primary: true; onClicked: A.answer(root.one.id, true) }
                    Btn { text: "No"; hint: "Switch it off again"; onClicked: A.answer(root.one.id, false) } }
            }
        }
        Item {
            id: right
            visible: root.one.outputs.length > 0
            x: root.wide ? left.half + 16 : 0; y: root.wide ? 0 : left.height + 12; width: left.half; height: hub.height + 28
            Panel { anchors.fill: parent }
            Column {
                id: hub
                readonly property int longest: Math.max(1, ...root.one.outputs)
                x: 18; y: 14; width: parent.width - 36; spacing: 8
                Txt { text: "How many lights are on each output?"; size: 17; strong: true; height: 24 }
                Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "It can't tell that itself. An output with 0 stays dark. If the end of a strip stays dark, raise its number." }
                Repeater { model: root.one.outputs.length
                    Item { id: output; required property int index; readonly property int count: root.one.outputs[index] || 0; width: hub.width; height: 34
                        Txt { height: 34; text: "Output " + (output.index + 1); size: 15 }
                        Field { x: 84; width: 116; value: "" + output.count; unit: "lights"; say: "Output " + (output.index + 1); onEntered: text => A.setOutput(root.one.id, output.index, text) }
                        Txt { visible: !output.count; x: 216; height: 34; size: 14; color: T.muted; text: "Stays dark" }
                        Rectangle { visible: output.count > 0; x: 216; anchors.verticalCenter: parent.verticalCenter; width: Math.max(4, (hub.width - 216) * output.count / hub.longest); height: 6; radius: 3; color: T.line } } }   // how long they are beside each other
            }
        }
    }
}

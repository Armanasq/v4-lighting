import QtQuick
// Where the chosen strip runs, to choose from pictures; then its numbers there, its direction, and what is wrong with its ends.
Column {
    id: root
    readonly property var ends: K.one.ends || {}
    readonly property var start: ends.start || {}
    readonly property var sides: start.sides || ["", ""]
    readonly property bool edged: !!ends.edge
    readonly property string way: Y.now.way   // "screen", "place" and "segments" have questions of their own instead of a starting point
    property bool picture: true          // whether the front view belongs here, as no larger one is beside it
    property bool numbers: true          // and those of the monitor
    spacing: 8
    readonly property var card: Y.now.card || ({label: "", hint: "", picture: "place-line", key: ""})
    Txt { visible: root.picture; text: "Where it runs"; size: 16; strong: true; height: 24; Accessible.role: Accessible.Heading; Accessible.name: text }
    Rectangle {
        width: parent.width; height: 72; radius: 10; color: "#14ffffff"; border.width: 1; border.color: "#24ffffff"
        Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: root.card.picture; size: 52 }
        Txt { x: 72; y: 0; width: parent.width - 72 - 96; height: parent.height; size: 15; strong: true; wrapMode: Text.WordWrap; maximumLineCount: 3; text: root.card.label; Accessible.role: Accessible.StaticText; Accessible.name: "It runs: " + text }
        Btn { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; height: 34; size: 14; text: "Change"; hint: "Choose from pictures where the strip runs"; Accessible.name: "Choose another place"; onClicked: choose.active = true }
    }
    Loader { id: choose; active: false; onLoaded: item.open(); sourceComponent: PlacePick { value: root.card.key; onPicked: key => Y.choosePlace(key); onClosed: Qt.callLater(() => choose.active = false) } }
    Txt { visible: !!Y.now.claims; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: Y.now.claims || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Loader { active: root.way === "place"; visible: active; width: parent.width; sourceComponent: Column {
        width: parent ? parent.width : 0; spacing: 8
        StripFront { visible: root.picture; width: parent.width; height: 210 }
        PlaceForm { width: parent.width; onAnswered: (key, text) => Y.answerPlace(key, text) }
        Txt { visible: !!Y.now.note; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: Y.now.note || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
        Txt { visible: !!Y.now.trouble; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: Y.now.trouble || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
        Txt { visible: !Y.now.trouble; width: parent.width; size: 14; color: T.muted; text: "It needs " + (Y.now.wayText || "") + " of strip."; Accessible.role: Accessible.StaticText; Accessible.name: text }
        Flow { width: parent.width; spacing: 8
            Btn { visible: !!Y.now.trouble; height: 32; size: 14; text: "Use " + (Y.now.wayText || ""); hint: "The strip is as long as the way"; onClicked: Y.fitLength() }
            Btn { height: 32; size: 14; text: "Change its segments"; hint: "Lay each part by hand from here on"; onClicked: Y.toSegments() }
        }
    } }
    Column {
        visible: root.ends.edge === "under"; width: parent.width; spacing: 6
        Txt { text: "On the upright edge instead of below"; size: 14; color: T.muted; height: 18 }
        Row { spacing: 6
            Repeater {
                model: 4
                Btn { required property int index; readonly property var one: (Y.now.faces || [])[index] || {side: "", name: "", on: false}; height: 32; size: 14; text: one.name; checked: one.on; hint: "This side of the desk: on the upright edge of its top"; Accessible.role: Accessible.CheckBox; Accessible.checked: one.on; onClicked: Y.setFace(one.side, !one.on) }
            }
        }
    }
    Loader { active: root.numbers && root.way === "screen"; visible: active; width: parent.width; sourceComponent: StripScreen { picture: root.picture } }
    Column {
        visible: root.edged; width: parent.width; spacing: 8
        Txt { visible: !root.picture; text: "Starting point"; size: 16; strong: true; height: 26 }
        Txt { visible: root.picture; text: "It starts at this corner"; size: 14; color: T.muted; height: 18 }
        Choice { width: parent.width; height: 34; say: "Starting corner"; value: root.start.corner || ""; options: K.CORNERS; onPicked: n => K.setTip("start", n, root.start.ahead, root.start.text) }
        Txt { text: "And runs along this side first"; size: 14; color: T.muted; height: 18 }
        Segment {
            size: 13; pad: 12; value: root.start.ahead ? "on" : "back"
            function named(side) { const word = side.replace("the ", ""); return word.charAt(0).toUpperCase() + word.slice(1) }
            options: root.sides.slice(0, 2).map((side, i) => ({name: i ? "back" : "on", label: named(side), say: "First along " + side}))   // "Front" alone is the button above too
            onPicked: n => K.setTip("start", root.start.corner, n === "on", root.start.text)
        }
        Field { width: parent.width; label: "From the corner"; labelWidth: 112; say: "Start, distance from the corner"; value: root.start.text || ""; unit: K.unit; onEntered: t => K.setTip("start", root.start.corner, root.start.ahead, t) }
    }
    Column {
        visible: !root.edged && !root.way; width: parent.width; spacing: 8
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: Y.now.free || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    }
    Wall { visible: !!wall.part; width: parent.width; wall: Y.now.wallLit || ({}); put: (key, text, drag) => Y.setWall(key, text, drag) }
    Flow { visible: !root.way; width: parent.width; spacing: 8
        Btn { height: 34; size: 14; sign: "refresh-cw"; iconSize: 16; text: "Turn direction"; hint: !root.edged ? "From the same start the other way" : root.ends.clockwise ? "It runs clockwise now, seen from above" : "It runs counterclockwise now, seen from above"; onClicked: K.turnRound() }
        Btn { visible: !!root.ends.end && root.ends.end.set && !!root.ends.length; height: 34; size: 14; text: "Free the end"; hint: "The end follows from the length again"; onClicked: K.freeEnd() }
    }
    Column {
        visible: !!root.ends.trouble && !root.way; width: parent.width; spacing: 8
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.ends.trouble || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
        Btn { visible: !!root.ends.short; height: 32; size: 14; text: "The rest hangs off the desk"; hint: "Behind its end. The lights keep their real distance"; onClicked: K.hang(true) }
        Btn { visible: !!root.ends.hangs; height: 32; size: 14; text: "All of it lies on the way"; hint: "The lights are spread from its start to its end"; onClicked: K.hang(false) }
        Btn { height: 32; size: 14; text: "Use " + (root.ends.laidText || ""); hint: "Take what lies between the ends as the length"; onClicked: K.takeLength() }
    }
    Item {
        id: keep
        property bool naming: false
        width: parent.width; height: 34
        Btn { id: save; visible: !keep.naming; height: 34; size: 14; sign: "save"; iconSize: 16; text: "Save as my own place"; hint: "Under a name, to lay another strip the same way"; onClicked: { keep.naming = true; name.item.take() } }
        Loader { id: name; active: keep.naming; width: parent.width; sourceComponent: Field { width: keep.width; label: "Name"; labelWidth: 60; say: "Name of your own place"; shuts: true
            onEntered: t => Y.keepPlace(t); onShut: Qt.callLater(() => { keep.naming = false; save.forceActiveFocus(Qt.TabFocusReason) }) } }
    }
}

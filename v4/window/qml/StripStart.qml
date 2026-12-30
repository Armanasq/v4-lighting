import QtQuick
// The starting point of the chosen strip in numbers, its direction, and what is wrong with its ends.
Column {
    id: root
    readonly property var ends: K.one.ends || {}
    readonly property var start: ends.start || {}
    readonly property var sides: start.sides || ["", ""]
    readonly property bool edged: !!ends.edge
    readonly property string way: Y.now.way   // "screen" and "segments" have pages of their own instead of a starting point
    property bool picture: true          // whether the front view belongs here, as no larger one is beside it
    property bool numbers: true          // and those of the monitor
    spacing: 8
    Txt { text: root.way ? "Where it runs" : "Starting point"; size: 16; strong: true; height: 24 }
    Flow { width: parent.width; spacing: 8
        Btn { height: 32; size: 14; checked: root.ends.edge === "under" && !root.ends.faces.length; text: "Under its edge"; hint: "Below the desk, 3 cm from its edge"; onClicked: K.along("under") }
        Btn { height: 32; size: 14; checked: root.ends.edge === "under" && root.ends.faces.join() === "back"; text: "Under it, upright behind"; hint: "On the upright edge of the desk top behind, and below it on the other three sides"; onClicked: Y.behindDesk() }
        Btn { height: 32; size: 14; checked: root.ends.edge === "desk"; text: "Around the desk"; hint: "Outside its edge"; onClicked: K.along("desk") }
        Btn { visible: K.space.room; height: 32; size: 14; checked: root.ends.edge === "room"; text: "Along the walls"; hint: "Inside, around the room"; onClicked: K.along("room") }
        Btn { height: 32; size: 14; checked: root.way === "screen"; text: "Behind a monitor"; hint: "On its back, to light the wall"; onClicked: if (root.way !== "screen") Y.toScreen() }
    }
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
        Choice { width: parent.width; height: 34; say: "Starting corner"; value: root.start.corner || ""; options: K.CORNERS; onPicked: n => K.setTip("start", n, root.start.ahead, root.start.text) }
        Txt { text: "From there along"; size: 14; color: T.muted; height: 18 }
        Segment {
            size: 13; pad: 12; value: root.start.ahead ? "on" : "back"
            options: [{name: "on", label: root.sides[0]}, {name: "back", label: root.sides[1]}]
            onPicked: n => K.setTip("start", root.start.corner, n === "on", root.start.text)
        }
        Field { width: parent.width; label: "From the corner"; labelWidth: 112; say: "Start, distance from the corner"; value: root.start.text || ""; unit: K.unit; onEntered: t => K.setTip("start", root.start.corner, root.start.ahead, t) }
    }
    Column {
        visible: !root.edged && !root.way; width: parent.width; spacing: 8
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "It lies free. Drag Start, or lay it along an edge to measure from a corner." }
    }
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
}

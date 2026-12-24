import QtQuick
// The starting point of the chosen strip in numbers, its direction, and what is wrong with its ends.
Column {
    id: root
    readonly property var ends: K.one.ends || {}
    readonly property var start: ends.start || {}
    readonly property var sides: start.sides || ["", ""]
    readonly property bool edged: !!ends.edge
    spacing: 8
    Txt { text: "Starting point"; size: 16; strong: true; height: 24 }
    Flow { width: parent.width; spacing: 8
        Btn { height: 32; size: 14; checked: root.ends.edge === "under"; text: "Under its edge"; hint: "Below the desk, 3 cm from its edge"; onClicked: K.along("under") }
        Btn { height: 32; size: 14; checked: root.ends.edge === "desk"; text: "Around the desk"; hint: "Outside its edge"; onClicked: K.along("desk") }
        Btn { visible: K.space.room; height: 32; size: 14; checked: root.ends.edge === "room"; text: "Along the walls"; hint: "Inside, around the room"; onClicked: K.along("room") }
    }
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
        visible: !root.edged; width: parent.width; spacing: 8
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "It lies free. Drag Start, or lay it along an edge to measure from a corner." }
    }
    Flow { width: parent.width; spacing: 8
        Btn { height: 34; size: 14; sign: "refresh-cw"; iconSize: 16; text: "Turn direction"; hint: !root.edged ? "From the same start the other way" : root.ends.clockwise ? "It runs clockwise now, seen from above" : "It runs counterclockwise now, seen from above"; onClicked: K.turnRound() }
        Btn { visible: !!root.ends.end && root.ends.end.set && !!root.ends.length; height: 34; size: 14; text: "Free the end"; hint: "The end follows from the length again"; onClicked: K.freeEnd() }
    }
    Column {
        visible: !!root.ends.trouble; width: parent.width; spacing: 8
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.ends.trouble || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
        Btn { visible: !!root.ends.short; height: 32; size: 14; text: "The rest hangs off the desk"; hint: "Behind its end. The lights keep their real distance"; onClicked: K.hang(true) }
        Btn { visible: !!root.ends.hangs; height: 32; size: 14; text: "All of it lies on the way"; hint: "The lights are spread from its start to its end"; onClicked: K.hang(false) }
        Btn { height: 32; size: 14; text: "Use " + (root.ends.laidText || ""); hint: "Take what lies between the ends as the length"; onClicked: K.takeLength() }
    }
}

import QtQuick
// The strip behind a monitor in numbers: behind which one, how far from its edge, where it starts and which way it runs there.
Column {
    id: root
    property bool picture: true          // false where the front view is shown large beside it
    readonly property var way: Y.now
    readonly property var texts: way.texts || {}
    spacing: 8
    StripFront { visible: root.picture; width: parent.width; height: 210 }
    Choice { width: parent.width; height: 34; say: "Monitor"; value: root.way.monitor || ""; options: root.way.monitors || []; onPicked: n => Y.setMonitor(n) }
    Column {
        visible: root.way.own === true; width: parent.width; spacing: 8
        Field { width: parent.width; label: "Diagonal"; labelWidth: 112; say: "Diagonal of the screen"; value: root.texts.inches || ""; unit: "inch"; onEntered: t => Y.setScreen("inches", t) }
        Field { width: parent.width; label: "Width"; labelWidth: 112; say: "Width of the screen"; value: root.texts.wide || ""; unit: K.unit; onEntered: t => Y.setScreen("wide", t) }
        Field { width: parent.width; label: "Height"; labelWidth: 112; say: "Height of the screen"; value: root.texts.high || ""; unit: K.unit; onEntered: t => Y.setScreen("high", t) }
        Field { width: parent.width; label: "Above the desk"; labelWidth: 112; say: "Lower edge of the screen above the desk"; value: root.texts.z || ""; unit: K.unit; onEntered: t => Y.setScreen("z", t) }
    }
    Txt { visible: root.way.own === false; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "Its size and place are those in the room, and the strip moves with it." }
    Field { width: parent.width; label: "From its edge"; labelWidth: 112; say: "Strip, distance from the edge of the screen"; value: root.texts.inset || ""; unit: K.unit; onEntered: t => Y.setScreen("inset", t) }
    Txt { text: "It starts, seen from the front"; size: 14; color: T.muted; height: 18 }
    Choice { width: parent.width; height: 34; say: "Starting corner, seen from the front"; value: root.way.corner || ""; options: Y.corners; onPicked: n => Y.setCorner(n) }
    Row {
        spacing: 8
        Txt { text: "and goes"; size: 14; color: T.muted; height: 34; width: 62 }
        Segment { size: 13; pad: 12; value: root.way.clockwise ? "clockwise" : "other"; options: root.way.goes || []; onPicked: n => Y.setClockwise(n === "clockwise") }
    }
    Row {
        spacing: 8
        Txt { text: "Along"; size: 14; color: T.muted; height: 34; width: 62 }
        Segment { size: 13; pad: 10; value: "" + root.way.sides; options: [{name: "4", label: "Four sides"}, {name: "3", label: "Three sides"}]; onPicked: n => Y.setSides(parseInt(n)) }
    }
    Field { width: parent.width; label: "To the wall"; labelWidth: 112; say: "Distance from the strip to the wall"; value: root.texts.wall || ""; unit: K.unit; onEntered: t => Y.setScreen("wall", t) }
    Row {
        spacing: 10
        Txt { text: "Color of the wall"; size: 14; color: T.muted; height: 30; width: 102 }
        Swatch { color: root.way.wall || "white"; say: "Color of the wall"; onPicked: (c, drag) => Y.setWallColor(c, drag) }
    }
    Txt { visible: !!root.way.trouble; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.way.trouble || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Btn { visible: !!root.way.trouble; height: 32; size: 14; text: "Use " + (root.way.wayText || ""); hint: "The strip is as long as the way behind the screen"; onClicked: Y.fitLength() }
}

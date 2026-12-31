import QtQuick
// The wall that a strip lights: for one that is being set up, and later for one at the desk or on a wall. Of one behind a monitor StripScreen.qml has the same then.
Column {
    id: root
    property var wall: ({})   // away, unit, color, same: up to where it changes nothing, wrong: what is wrong with the distance, and part: "back" where only its lights behind the desk shine at it
    property var put
    spacing: 8
    Field { width: parent.width; labelWidth: 114; label: "To the wall"; say: "Distance to the wall"; unit: root.wall.unit || ""; value: root.wall.away || ""; typed: true; onEntered: t => root.put("wall", t, "") }
    Txt { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.warn; text: root.wall.wrong || ""; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
    Txt { width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text
        text: (root.wall.part === "back" ? "For its part behind the desk, and light that follows the screen. " : root.wall.part === "all" ? "For light that follows the screen. " : "") + "Measured from the strip to the wall. Up to " + (root.wall.same || "") + " it changes nothing; farther away the light gets a little softer. The color of the wall matters more: the lights make up for it as far as they can." }
    Item { width: parent.width; height: 34
        Txt { height: 34; size: 14; color: T.muted; text: "Wall color" }
        Swatch { x: 114; y: 2; width: 48; say: "Wall color"; color: root.wall.color || "white"; onPicked: (c, drag) => root.put("wall_color", c, drag) } }
}

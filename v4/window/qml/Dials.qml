import QtQuick
// How bright and how quick ambient light is, and how much of it each place gets. Nothing for all other profiles.
Column {
    id: root
    readonly property var now: P.ambient_dials
    readonly property var places: now.places || []
    visible: now.shows === true
    spacing: 6
    component Dial: Item {
        id: dial
        property string what
        property string label
        property string low
        property string high
        property real value
        width: root.width; height: low ? 68 : 50
        Txt { text: dial.label; size: 14; color: T.muted; height: 22 }
        Txt { anchors.right: parent.right; height: 22; size: 14; strong: true; text: Math.round(dial.value) + " %" }
        Fader { y: 22; width: parent.width; from: dial.what === "light" && !root.now.follows ? 1 : 0; to: 100; stepSize: 1; whole: true; value: dial.value; say: dial.label; onChanged: (v, drag) => P.turn(dial.what, v, drag) }
        Txt { visible: dial.low !== ""; y: 48; height: 18; size: 12; color: T.muted; text: dial.low }
        Txt { visible: dial.high !== ""; y: 48; height: 18; size: 12; color: T.muted; anchors.right: parent.right; text: dial.high }
    }
    Txt { text: "Ambient light"; size: 15; strong: true; height: 22 }
    Dial { what: "light"; label: "Brightness"; value: root.now.light || 0; low: root.now.paced ? "Off" : ""; high: root.now.follows ? "Always full" : root.now.paced ? "Full" : "" }
    Txt { visible: root.now.follows === true; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "At 50 % the lights are as bright as the picture. Above that dark scenes light up too."; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Dial { visible: root.now.paced === true; what: "speed"; label: "Speed"; value: root.now.speed || 0; low: "Slow and soft"; high: "At once" }
    Txt { visible: root.places.length > 1; text: "How much each place gets"; size: 14; strong: true; height: 26; verticalAlignment: Text.AlignBottom }
    Repeater { model: root.places.length > 1 ? root.places.length : 0
        Dial { required property int index; readonly property var one: root.places[index] || ({}); what: one.name || ""; label: one.label || ""; value: one.part || 0 } }
}

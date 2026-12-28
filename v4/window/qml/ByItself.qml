import QtQuick
// When the profile that shows now comes by itself later, while another one is chosen: while something holds, or by keys. For an app it is on the page of the settings.
Column {
    id: root
    readonly property var it: F.itself
    spacing: 8
    Txt { text: "Comes by itself while"; size: 14; color: T.muted; height: 20 }
    Choice { width: parent.width; say: "Signal that brings the profile"; value: root.it.only; options: ["Never", ...root.it.signals]; onPicked: n => F.comeWhile(n) }
    Item { visible: root.it.side !== ""; width: parent.width; height: 34
        Segment { id: side; size: 13; pad: 11; value: root.it.side; onPicked: n => F.setComeLimit(n, root.it.limit); options: [{name: "above", label: "Above"}, {name: "below", label: "Below"}] }
        Field { x: side.width + 8; width: parent.width - x; label: ""; say: "Limit that brings the profile"; value: root.it.limit || ""; unit: root.it.limitUnit || ""; onEntered: t => F.setComeLimit(root.it.side, t) } }
    Txt { visible: root.it.side !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: root.it.limitNow; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Field { width: parent.width; labelWidth: 110; label: "By the keys"; say: "Keys that bring the profile"; value: root.it.keys; onEntered: t => F.setKeys(t) }
    Txt { visible: root.it.deaf !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.warn; text: root.it.deaf; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Txt { visible: root.it.keys === ""; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "Such as Ctrl+Alt+P. For an app, see Settings, Apps." }
    Segment { visible: root.it.keys !== ""; size: 13; pad: 11; value: root.it.hold ? "hold" : "press"; onPicked: n => F.setHold(n === "hold"); options: [{name: "press", label: "On and off"}, {name: "hold", label: "While held"}] }
    Txt { visible: root.it.side !== "" || root.it.keys !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "Now choose the profile for all other times. This one comes and goes by itself." }
}

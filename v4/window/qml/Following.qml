import QtQuick
// A number that the chosen effect follows, and one that decides whether it shows at all.
Column {
    id: root
    readonly property var it: F.chosen
    spacing: 8
    Txt { text: "Follows"; size: 14; color: T.muted; height: 20 }
    Choice { width: parent.width; say: "Signal that it follows"; value: root.it.name; options: ["Nothing", ...root.it.signals]; onPicked: n => F.follow(n) }
    Segment { visible: root.it.as !== ""; size: 13; pad: 7; value: root.it.as; onPicked: n => F.setAs(n)
        options: [{name: "bar", label: "As a bar"}, {name: "strength", label: "Strength"}, {name: "color", label: "Color"}, {name: "value", label: "A value"}] }
    Choice { visible: root.it.value !== ""; width: parent.width; say: "Value that follows it"; value: root.it.value; options: root.it.values; onPicked: n => F.setValue(n) }
    Txt { visible: root.it.as !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: root.it.now; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Field { visible: root.it.as !== ""; width: parent.width; labelWidth: 110; say: root.it.as === "value" ? "First number" : label; label: root.it.as === "value" ? "Between" : root.it.as === "bar" ? "Empty at" : root.it.as === "color" ? "First color at" : "Dark at"; value: root.it.low || ""; unit: root.it.unit || ""; onEntered: t => F.setEnd("low", t) }
    Field { visible: root.it.as !== ""; width: parent.width; labelWidth: 110; say: root.it.as === "value" ? "Second number" : label; label: root.it.as === "value" ? "and" : root.it.as === "bar" ? "Full at" : root.it.as === "color" ? "Last color at" : "Full at"; value: root.it.high || ""; unit: root.it.unit || ""; onEntered: t => F.setEnd("high", t) }
    Repeater { model: ["from", "to"]
        Item { id: end; required property string modelData; readonly property string about: root.it.value + " at the " + (modelData === "from" ? "first" : "second") + " number"
            visible: root.it.value !== ""; width: root.width; height: 34
            Field { visible: !root.it.color; width: parent.width; labelWidth: 110; label: end.modelData === "from" ? "It goes from" : "to"; say: end.about; value: root.it[end.modelData] || ""; unit: root.it.valueUnit || ""; onEntered: t => F.setReach(end.modelData, t, "") }
            Txt { visible: root.it.color; text: end.modelData === "from" ? "It goes from" : "to"; size: 14; color: T.muted; height: 34 }
            Swatch { visible: root.it.color; x: 110; y: 2; width: 48; say: end.about; color: root.it.color ? root.it[end.modelData] : "black"; onPicked: (c, drag) => F.setReach(end.modelData, c, drag) } } }
    Txt { text: "Shows only while"; size: 14; color: T.muted; height: 20 }
    Choice { width: parent.width; say: "Signal that decides whether it shows"; value: root.it.only; options: ["Always", ...root.it.signals]; onPicked: n => F.onlyWhile(n) }
    Item { visible: root.it.side !== ""; width: parent.width; height: 34
        Segment { id: side; size: 13; pad: 11; value: root.it.side; onPicked: n => F.setLimit(n, root.it.limit); options: [{name: "above", label: "Above"}, {name: "below", label: "Below"}] }
        Field { x: side.width + 8; width: parent.width - x; label: ""; say: "Limit"; value: root.it.limit || ""; unit: root.it.limitUnit || ""; onEntered: t => F.setLimit(root.it.side, t) } }
    Txt { visible: root.it.side !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: root.it.limitNow; Accessible.role: Accessible.StaticText; Accessible.name: text }
}

import QtQuick
// How the chosen effect changes by itself: when it starts, its three parts, and what it has at which moment.
Column {
    id: root
    readonly property var it: H.chosen
    readonly property bool on: it.kind !== "No"
    readonly property var moment: it.moments[it.at] || null
    spacing: 8
    Txt { text: "Changes by itself"; size: 14; color: T.muted; height: 20 }
    Choice { width: parent.width; say: "When it changes by itself"; value: root.it.kind; options: root.it.kinds; onPicked: n => H.setKind(n) }
    Field { visible: root.it.event === "key"; width: parent.width; labelWidth: 110; label: "Key"; say: "Key, empty for any"; value: root.it.says || ""; onEntered: t => H.setEvent(t) }
    Txt { visible: root.it.event === "key" && !root.it.says; text: "Empty, so any key does it."; size: 13; color: T.muted }
    Field { visible: root.it.event === "name"; width: parent.width; labelWidth: 110; label: "Event called"; value: root.it.says || ""; onEntered: t => H.setEvent(t) }
    Txt { visible: root.it.event !== ""; text: root.it.event === "key" ? "The next press does this" : "The next one does this"; size: 14; color: T.muted; height: 20 }
    Choice { visible: root.it.event !== ""; width: parent.width; say: "What the next one does"; value: root.it.again; options: root.it.agains || []; onPicked: n => H.setAgain(n) }
    Field { visible: root.on; width: parent.width; labelWidth: 110; label: "Beginning"; value: root.on ? root.it.parts[0].seconds : ""; unit: "s"; onEntered: t => H.setPart("begin", t) }
    Field { visible: root.on; width: parent.width; labelWidth: 110; label: root.it.kind === "Over and over" || root.it.again === "Switch it off" ? "Repeats every" : "Middle"; value: root.on ? root.it.parts[1].seconds : ""; unit: "s"; onEntered: t => H.setPart("middle", t) }
    Field { visible: root.on; width: parent.width; labelWidth: 110; label: "End"; value: root.on ? root.it.parts[2].seconds : ""; unit: "s"; onEntered: t => H.setPart("end", t) }
    Txt { visible: root.on && !root.it.goes && root.it.kind === "Over and over"; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "To run it only while something holds, choose that above, at Shows only while. The end comes after that." }
    Txt { visible: !!root.it.goes; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: root.it["while"] ? "It runs only while " + root.it["while"] + " is as chosen above. After that" : "When it is switched off" }
    Segment { visible: !!root.it.goes; size: 13; pad: 11; value: root.it.goes; onPicked: n => H.setLeave(n); options: [{name: "finish", label: "Finish the round"}, {name: "end", label: "End at once"}] }
    Item {   // the three parts, and the moments of the value that is chosen below
        visible: root.on; width: parent.width; height: 26
        Row { y: 6; Repeater { model: root.it.parts; Rectangle { required property var modelData; required property int index; width: root.width * modelData.share; height: 14; radius: 3; color: index === 1 ? "#59ffdf9e" : "#26ffffff"; border.width: 1; border.color: "#40000000" } } }
        Repeater { model: root.it.moments.length; Rectangle { required property int index; readonly property var one: root.it.moments[index] || {share: 0, text: "black"}; x: one.share * (root.width - 5); width: 5; height: 26; radius: 2; color: root.it.color ? one.text : index === root.it.at ? T.lamp : T.text; border.width: 1; border.color: index === root.it.at ? T.lamp : "#80000000" } }
    }
    Txt { visible: root.on; text: "What changes"; size: 14; color: T.muted; height: 20 }
    Choice { visible: root.on; width: parent.width; say: "Value that changes"; value: root.it.value || ""; options: root.it.values; onPicked: n => H.showValue(n) }
    Txt { visible: root.on && root.it.changing.length > 1; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: root.on ? "Changing now: " + root.it.changing.join(", ") : "" }
    Flow {
        visible: root.on; width: parent.width; spacing: 6
        Repeater { model: root.it.moments.length   // not the moments themselves: a button that is made anew loses the keyboard
            Btn { required property int index; readonly property var one: root.it.moments[index] || {at: "", text: ""}; height: 30; size: 13; text: one.at + " s"; hint: "Moment " + (index + 1) + ", " + one.text; checked: index === root.it.at; onClicked: H.showMoment(index) } }
        Btn { width: 30; height: 30; sign: "plus"; iconSize: 16; hint: "Add a moment"; onClicked: H.addMoment() }
    }
    Field { visible: root.moment !== null; width: parent.width; labelWidth: 110; label: "At"; say: "Time of the moment"; value: root.moment ? root.moment.at : ""; unit: "s"; onEntered: t => H.setTime(t) }
    Field { visible: root.moment !== null && !root.it.color; width: parent.width; labelWidth: 110; label: "It is then"; say: (root.it.value || "") + " at that moment"; value: root.moment ? root.moment.text : ""; unit: root.it.unit || ""; onEntered: t => H.setValue(t, "") }
    Item { visible: root.moment !== null && root.it.color; width: parent.width; height: 34
        Txt { text: "It is then"; size: 14; color: T.muted; height: 34 }
        Swatch { x: 110; y: 2; width: 48; say: (root.it.value || "") + " at that moment"; color: root.moment && root.it.color ? root.moment.text : "black"; onPicked: (c, drag) => H.setValue(c, drag) } }
    Txt { visible: root.moment !== null && root.it.at < root.it.moments.length - 1; text: "It goes to the next one"; size: 14; color: T.muted; height: 20 }
    Choice { visible: root.moment !== null && root.it.at < root.it.moments.length - 1; width: parent.width; say: "The way to the next moment"; value: root.it.curve || ""; options: root.it.curves || []; onPicked: n => H.setCurve(n) }
    Btn { visible: root.moment !== null; width: parent.width; size: 14; sign: "trash-2"; text: "Remove this moment"; onClicked: H.removeMoment() }
}

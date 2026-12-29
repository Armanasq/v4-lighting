import QtQuick
// What a mouse or keyboard keeps itself, see inside.py. Only shown until the user has read what a change means and wants it.
Column {
    id: root
    property var device
    readonly property var its: I.now
    readonly property bool may: its.agreed === true
    readonly property var has: its.has || []
    readonly property var light: its.light || null
    readonly property bool any: has.length > 0 || light !== null
    // What is pressed here goes away, so that Tab would start at the top of the page again
    function next(item) { Qt.callLater(() => { if (item) item.forceActiveFocus(Qt.TabFocusReason) }) }
    spacing: 7; topPadding: 8; bottomPadding: 12
    component Says: Txt { width: root.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text }
    component Line: Item {   // a value, or the list to choose it from
        id: line
        property string label
        property string value
        property var options: []
        signal picked(string name)
        width: root.width; height: 34
        Accessible.role: Accessible.StaticText; Accessible.name: root.may && value ? "" : label + ": " + (value || "not known"); Accessible.ignored: root.may && !!value
        Txt { width: 104; height: 34; size: 14; color: T.muted; text: line.label }
        Txt { visible: !root.may || !line.value; x: 104; width: parent.width - x; height: 34; size: 14; text: line.value || "not known" }
        Choice { visible: root.may && !!line.value; x: 104; width: parent.width - x; height: 34; say: line.label; value: line.value; options: line.options; onPicked: n => line.picked(n) }
    }
    Txt { height: 28; text: "Kept in the device"; size: 15; strong: true }
    Says { visible: !!root.its.charge; size: 14; color: T.text; text: root.its.charge || "" }
    Says { visible: root.its.silent === true && root.has.length > 0; text: "It has not told these yet. A wireless one may sleep: move it." }
    Says { visible: !root.may && root.any; text: "The device may store each change for good, also without this app, and its memory wears a little each time. So nothing is stored before you allow it, and then at most 40 changes a day." }
    Btn { id: allow; visible: !root.may && root.any; height: 32; size: 14; text: "Allow changes"; hint: "Change what " + root.device.name + " keeps in its own memory"; onClicked: { I.agree(true); root.next(only) } }
    Line { visible: root.has.includes("dpi") && (!root.may || !root.its.dpi); label: "Resolution"; value: root.its.dpi ? root.its.dpi + " DPI" : "" }
    Field { visible: root.has.includes("dpi") && root.may && !!root.its.dpi; width: parent.width; labelWidth: 104; typed: true; label: "Resolution"; unit: "DPI"; value: root.its.dpi || ""; onEntered: t => I.setDpi(t) }
    Repeater {
        id: stages   // by number, so that a field is not built anew under the hand that types in it
        model: root.has.includes("dpi_stages") ? (root.its.stages || []).length : 0
        Item {
            id: stage
            required property int index
            readonly property string value: (root.its.stages || [])[index] || ""
            readonly property bool active: root.its.active === index + 1
            width: root.width; height: 34
            Line { visible: !root.may; label: "Stage " + (stage.index + 1) + (stage.active ? ", in use" : ""); value: stage.value + " DPI" }
            readonly property alias use: use
            Btn { id: use; visible: root.may; width: 34; height: 34; size: 14; text: "" + (stage.index + 1); checked: stage.active; hint: stage.active ? "Stage " + (stage.index + 1) + " is in use" : "Use stage " + (stage.index + 1); Accessible.name: hint; onClicked: I.useStage(stage.index + 1) }
            Field { visible: root.may; x: 42; width: parent.width - 84; typed: true; label: ""; say: "Stage " + (stage.index + 1); unit: "DPI"; value: stage.value; onEntered: t => I.setStage(stage.index + 1, t) }
            Btn { visible: root.may && (root.its.stages || []).length > 1; anchors.right: parent.right; width: 34; height: 34; flat: true; sign: "x"; iconSize: 15; hint: "Remove stage " + (stage.index + 1); onClicked: { root.next(stages.itemAt(0).use); I.setStage(stage.index + 1, "") } }
        }
    }
    Btn { visible: root.may && root.its.room === true; height: 32; size: 14; sign: "plus"; iconSize: 15; text: "Add a stage"; hint: "One more resolution that the button on the mouse can choose"
        onClicked: I.setStage(root.its.stages.length + 1, root.its.stages[root.its.stages.length - 1]) }
    Line { visible: root.has.includes("polling_rate"); label: "Reports"; value: root.its.rate || ""; options: root.its.rates || []; onPicked: n => I.setRate(n) }
    Line { visible: root.has.includes("sleep"); label: "Sleeps after"; value: root.its.sleep || ""; options: root.its.sleeps || []; onPicked: n => I.setSleep(n) }
    Line { visible: root.has.includes("low_battery"); label: "Battery low at"; value: root.its.warning || ""; options: root.its.warnings || []; onPicked: n => I.setWarning(n) }
    Repeater {
        model: (root.its.wheel || []).length
        Item {
            id: wheel
            required property int index
            property var one: (root.its.wheel || [])[index] || one
            width: root.width; height: 30
            Accessible.role: Accessible.StaticText; Accessible.name: one.label + ": " + (!one.known ? "not known" : one.on ? "on" : "off"); Accessible.ignored: root.may && one.known
            Txt { width: parent.width - 60; height: 30; size: 14; color: T.muted; text: wheel.one.label }
            Txt { visible: !root.may || !wheel.one.known; anchors.right: parent.right; height: 30; size: 14; text: !wheel.one.known ? "?" : wheel.one.on ? "on" : "off" }
            Toggle { visible: root.may && wheel.one.known; anchors.right: parent.right; y: 3; checked: wheel.one.on; say: wheel.one.label
                onToggled: { I.setWheel(wheel.one.name, checked); checked = Qt.binding(() => wheel.one.on) } }
        }
    }
    Column {   // the light that it shows when no program lights it
        visible: root.light !== null; width: root.width; spacing: 7; topPadding: 6
        Txt { height: 24; text: "Its light without this app"; size: 14; strong: true }
        Says { text: "Shown after you close the app, before you sign in and on another computer. " + (root.light && root.light.kept || "What it holds now is not known, as it can't tell.") }
        Choice { width: root.width; say: "Light without this app"; value: root.light ? root.light.effect : ""; options: root.light ? root.light.effects : []; onPicked: n => I.setEffect(n) }
        Choice { visible: !!root.light && root.light.ways.length > 0; width: root.width; say: "Way of this light"; value: root.light ? root.light.way : ""; options: root.light ? root.light.ways : []; onPicked: n => I.setWay(n) }
        Row {
            visible: !!root.light && root.light.colors.length > 0; spacing: 8
            Txt { height: 30; size: 14; color: T.muted; text: root.light && root.light.colors.length > 1 ? "Colors" : "Color" }
            Repeater { model: root.light ? root.light.colors.length : 0
                Swatch { required property int index; above: true; color: root.light && root.light.colors[index] || "black"; say: "Color " + (index + 1) + " of this light"; onPicked: c => I.setColor(index, c) } }
        }
        Row { spacing: 8
            Btn { height: 32; size: 14; text: "Try it"; hint: "Shows it for a few seconds and stores nothing"; onClicked: I.light(false) }
            Btn { visible: root.may; height: 32; size: 14; text: "Keep in the device"; hint: "Stores it in " + root.device.name + ", once"; onClicked: I.light(true) } }
    }
    Btn { id: only; visible: root.may; height: 28; size: 13; flat: true; text: "Only show them"; hint: "Send no more changes to " + root.device.name; onClicked: { I.agree(false); root.next(allow) } }
}

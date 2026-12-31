import QtQuick
// The questions about a ready-made place. It only says what was answered, so it also serves a strip that is not there yet.
Column {
    id: root
    property var fields: Y.now.fields || []   // [{key, label, value, options, unit}]
    property var errors: ({})                // {key: what is wrong with this answer}
    signal answered(string key, string text)
    spacing: 8
    Repeater {
        model: root.fields.length
        Item {
            id: line
            required property int index
            readonly property var one: root.fields[index] || {key: "", label: "", value: "", options: [], unit: ""}
            readonly property bool choice: one.options.length > 0
            readonly property bool long: choice && root.width < 340 && one.options.some(o => o.length > 13)   // its words need all of the line
            width: root.width; height: (long ? 56 : 34) + (wrong.visible ? wrong.height + 4 : 0)
            Txt { id: wrong; visible: text !== ""; y: (line.long ? 56 : 34) + 2; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.warn; text: root.errors[line.one.key] || ""; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
            Txt { width: line.long ? parent.width : 128; height: line.long ? 20 : 34; size: 14; color: T.muted; text: line.one.label; wrapMode: Text.WordWrap; lineHeight: .9; fontSizeMode: Text.Fit; minimumPixelSize: 12; Accessible.ignored: true }
            Loader {
                x: line.long ? 0 : 134; y: line.long ? 22 : 0; width: parent.width - x; height: 34
                sourceComponent: line.choice ? list : number
                Component { id: list; Choice { say: line.one.label; value: line.one.value; options: line.one.options; onPicked: n => root.answered(line.one.key, n) } }
                Component { id: number; Field { say: line.one.label; value: line.one.value; unit: line.one.unit; onEntered: t => root.answered(line.one.key, t) } }
            }
        }
    }
}

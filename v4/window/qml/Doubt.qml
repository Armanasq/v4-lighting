import QtQuick
// A length that does not fit the number of lights, and the one that it probably is, one click away.
Column {
    id: root
    property var doubt: ({})   // text, length to enter, say
    signal use(string length)
    visible: !!doubt.text; spacing: 6
    Txt { width: root.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.doubt.text || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Btn { height: 32; size: 14; text: "Use " + (root.doubt.say || ""); hint: "Take this as the length of the strip"; onClicked: root.use(root.doubt.length) }
}

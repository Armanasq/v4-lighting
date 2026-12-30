import QtQuick
// The choice whether a light shows moving pictures, for this one alone, as nobody knows of its model whether it stores each color.
Item {
    id: root
    property var device
    height: risk.y + risk.height
    Txt { height: 28; text: "Moving pictures"; size: 15; strong: true }
    Toggle { id: moves; anchors.right: parent.right; y: 2; checked: root.device.moves === true; say: "Moving pictures on " + root.device.name
        onToggled: { D.letMove(root.device.id, checked); checked = Qt.binding(() => root.device.moves === true) } }
    Txt { id: risk; y: 32; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: moves.checked ? T.warn : T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text
        text: "Nobody knows whether this light stores each color. If it does, moving pictures wear out its memory for good." }
}

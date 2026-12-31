import QtQuick
// A number on a slider: what it is, how much, and the slider below.
Item {
    id: root
    property string label
    property string shown
    property real low
    property real high
    property real step: 1
    property real value
    signal moved(real v, string drag)
    width: parent ? parent.width : 0; height: 56
    Txt { text: root.label; size: 14; color: T.muted; height: 24; width: parent.width - 110 }
    Txt { text: root.shown; size: 14; strong: true; anchors.right: parent.right; height: 24 }
    Fader { y: 24; width: parent.width; from: root.low; to: root.high; stepSize: root.step; value: root.value; say: root.label; onChanged: (v, drag) => root.moved(v, drag) }
}

import QtQuick
import QtQuick.Controls.Basic as C
// What a control does, in words, once the pointer rests on it or the keyboard reaches it. It goes inside the control, whose accessible
// name tells a screen reader already, and is out of the way once the control was pressed.
Item {
    id: root
    property string text
    property string keys                 // its shortcut
    property bool hovered: !!parent && parent.hovered === true
    property bool focused: !!parent && parent.visualFocus === true
    property bool pressed: !!parent && parent.down === true
    property bool spent: false
    readonly property bool wanted: (hovered || focused) && !spent && text !== ""
    anchors.fill: parent
    onPressedChanged: if (pressed) spent = true
    onHoveredChanged: if (!hovered) spent = false
    onFocusedChanged: if (!focused) spent = false
    readonly property bool held: bubble.active && focused && !hovered
    onHeldChanged: if (held) window.tip = root; else if (window.tip === root) window.tip = null
    onWantedChanged: if (!wanted) { if (bubble.item) bubble.item.close(); bubble.active = false }   // closed first, or Qt gives the keyboard back to this control when the next list closes
    Timer { running: root.wanted && !bubble.active; interval: 500; onTriggered: bubble.active = true }
    Loader {
        id: bubble
        active: false
        sourceComponent: C.ToolTip {
            id: tip
            parent: root
            property bool below: false
            Component.onCompleted: { below = root.mapToItem(null, 0, 0).y < 140; visible = true }   // at the top of the window above would cover the bar
            x: (root.width - width) / 2; y: below ? root.height + 8 : -height - 8
            margins: 6; leftPadding: 10; rightPadding: 10; topPadding: 6; bottomPadding: 6
            closePolicy: C.Popup.NoAutoClose
            background: Rectangle { radius: 7; color: "#f7101217"; border.width: 1; border.color: "#40ffffff" }
            contentItem: Row {
                spacing: 10
                Txt { text: root.text; size: 13; wrapMode: Text.WordWrap; width: Math.min(implicitWidth, 280); Accessible.ignored: true }
                Txt { visible: root.keys !== ""; text: root.keys; size: 13; color: T.muted; Accessible.ignored: true }
            }
        }
    }
}

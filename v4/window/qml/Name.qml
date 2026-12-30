import QtQuick
import QtQuick.Controls.Basic as C
// The name of a device. A click lets the user type another one; the name the device reports can always come back.
Item {
    id: root
    property var device: ({})        // id, name and reported
    property int size: 19
    property bool editing: false
    property bool plain: false       // only the pencil beside it is for typing, as the name is part of something that a click opens
    property bool near: false        // the mouse is on that part, so the pencil can be seen
    property bool wraps: false       // whether a name too long for one line of the smallest letters takes more lines
    readonly property bool more: wraps && one.advanceWidth > width - 24
    implicitHeight: more ? shownName.implicitHeight : size + 9
    TextMetrics { id: one; text: shownName.text; font.family: family; font.weight: Font.DemiBold; font.pixelSize: 14 }
    function end(keep) {
        if (!editing) return
        const here = box.activeFocus || back.activeFocus   // ended from here: else the hidden field keeps the keyboard, and Ctrl+Z with it
        editing = false
        if (here) shown.forceActiveFocus(Qt.TabFocusReason)
        if (keep) D.rename(device.id, box.text)
    }
    Txt { id: shownName; visible: !root.editing; width: Math.min(implicitWidth, root.width - 24); height: parent.height; text: root.device.name || ""; size: root.more ? 14 : root.size; strong: true
        fontSizeMode: root.more ? Text.FixedSize : Text.HorizontalFit; minimumPixelSize: 14; wrapMode: root.more ? Text.WordWrap : Text.NoWrap; Accessible.ignored: true }
    C.AbstractButton {
        id: shown
        visible: !root.editing; height: parent.height; x: root.plain ? shownName.width : 0; width: (root.plain ? 0 : shownName.width) + 24
        Accessible.name: "Rename " + (root.device.name || "")
        onClicked: { box.text = root.device.name; root.editing = true; box.forceActiveFocus(); box.selectAll() }
        Keys.onReturnPressed: clicked()
        Keys.onEnterPressed: clicked()
        HoverHandler { id: over; cursorShape: Qt.IBeamCursor }
        Tip { text: shownName.truncated ? root.device.name || "" : root.plain ? "Rename" : "" }
        background: Rectangle { x: root.plain ? 0 : -6; width: parent.width + (root.plain ? 0 : 6); radius: 6; color: over.hovered ? "#14ffffff" : "transparent"; border.width: shown.visualFocus ? 2 : 0; border.color: T.lamp }
        contentItem: Item { Icon { visible: over.hovered || shown.visualFocus || root.plain && root.near; name: "pencil"; size: 14; ink: T.muted; anchors.right: parent.right; anchors.rightMargin: 5; anchors.verticalCenter: parent.verticalCenter } }
    }
    C.TextField {
        id: box
        visible: root.editing; y: -3; width: parent.width; height: parent.height + 6; maximumLength: 40; leftPadding: 8; rightPadding: 36; topPadding: 0; bottomPadding: 0
        font.family: family; font.pixelSize: Math.min(17, root.size); font.weight: Font.DemiBold; color: T.text; selectByMouse: true
        Accessible.name: "Name of the device"
        background: Rectangle { radius: 7; color: T.well; border.width: 2; border.color: T.lamp }
        onAccepted: root.end(true)
        onActiveFocusChanged: if (!activeFocus && !back.activeFocus) root.end(true)
        Keys.onShortcutOverride: e => e.accepted = e.key === Qt.Key_Escape
        Keys.onEscapePressed: root.end(false)
        Btn { id: back; visible: root.device.name !== root.device.reported; anchors.right: parent.right; anchors.rightMargin: 3; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 24; flat: true; iconSize: 15; sign: "rotate-ccw"
            hint: "Back to " + root.device.reported; onClicked: { root.end(false); D.rename(root.device.id, "") } }
    }
}

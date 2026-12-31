import QtQuick
import QtQuick.Controls.Basic as C
// A part of a page that can be longer than its place. It follows the keyboard, so that what has it can be seen.
Flickable {
    id: root
    clip: true; boundsBehavior: Flickable.StopAtBounds
    C.ScrollBar.vertical: C.ScrollBar {}
    readonly property Item held: Window.activeFocusItem
    onHeldChanged: follow()
    onContentHeightChanged: if (held?.visualFocus) Qt.callLater(follow)   // what is above it became higher
    function follow() {
        for (let p = held; p; p = p.parent) if (p === contentItem) {
            const y = held.mapToItem(contentItem, 0, 0).y
            contentY = Math.max(0, Math.min(Math.max(contentY, y + held.height + 12 - height), y - 12))
            return
        }
    }
}

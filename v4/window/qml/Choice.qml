import QtQuick
import QtQuick.Controls.Basic as C
// One out of a list too long to show, such as a profile.
C.AbstractButton {
    id: root
    property string say
    property string value
    property var options: []         // names
    signal picked(string name)
    function pick(name) { list.close(); root.picked(name) }   // not in the entry itself, which is gone once the list is closed
    enabled: options.length > 0   // an empty list has no way on
    implicitHeight: 36
    Accessible.name: say + ": " + value; Accessible.description: "Opens a list"
    onClicked: list.visible ? list.close() : list.open()
    Keys.onReturnPressed: clicked()
    Keys.onEnterPressed: clicked()
    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
    background: Rectangle { radius: 8; color: T.well; border.width: root.visualFocus ? 2 : 1; border.color: over.hovered || root.visualFocus || list.visible ? T.lamp : T.line }
    contentItem: Item {
        Txt { x: 12; width: parent.width - 42; height: parent.height; text: root.value; strong: true }
        Icon { visible: root.options.length > 0; name: "chevron-down"; size: 16; ink: T.muted; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter }
    }
    C.Popup {
        id: list
        y: root.height + 6; width: root.width; height: Math.min(root.options.length * 38 + 12, 380); padding: 6; margins: 8
        focus: true; onOpened: { names.currentIndex = root.options.indexOf(root.value); names.forceActiveFocus(Qt.TabFocusReason) }
        closePolicy: C.Popup.CloseOnEscape | C.Popup.CloseOnPressOutsideParent
        background: Panel {}
        contentItem: ListView {
            id: names
            focus: true
            clip: true; model: list.visible ? root.options : []; boundsBehavior: Flickable.StopAtBounds
            delegate: C.AbstractButton {
                id: entry
                required property string modelData
                width: ListView.view.width; height: 38
                Accessible.name: modelData
                onClicked: root.pick(modelData)
                Keys.onReturnPressed: root.pick(modelData); Keys.onEnterPressed: root.pick(modelData)
                HoverHandler { id: hot; cursorShape: Qt.PointingHandCursor }
                background: Rectangle { radius: 7; color: modelData === root.value ? "#26ffdf9e" : hot.hovered ? "#16ffffff" : "transparent"; border.width: entry.activeFocus ? 2 : 0; border.color: T.lamp }
                contentItem: Txt { leftPadding: 12; text: modelData; strong: modelData === root.value; color: modelData === root.value ? T.lamp : T.text }
            }
        }
    }
}

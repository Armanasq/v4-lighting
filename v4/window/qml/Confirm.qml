import QtQuick
import QtQuick.Controls.Basic as C
// A question before something that replaces what the user has. Cancel has the keyboard, so Return alone changes nothing.
C.Popup {
    id: root
    property string title
    property string text
    property string action
    signal agreed()
    parent: C.Overlay.overlay
    anchors.centerIn: parent
    modal: true; focus: true; padding: 22; width: 440
    closePolicy: C.Popup.CloseOnEscape
    background: Panel { Rectangle { z: -1; anchors.fill: parent; radius: 12; color: "#14161b" } }
    onOpened: cancel.forceActiveFocus(Qt.TabFocusReason)
    contentItem: Column {
        spacing: 14
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 19; strong: true; text: root.title; Accessible.role: Accessible.StaticText; Accessible.name: text }
        Txt { width: parent.width; wrapMode: Text.Wrap; color: T.muted; text: root.text; Accessible.role: Accessible.StaticText; Accessible.name: text }
        Row {
            anchors.right: parent.right; spacing: 8
            Btn { id: cancel; text: "Cancel"; onClicked: root.close() }
            Btn { primary: true; text: root.action; onClicked: { root.close(); root.agreed() } }
        }
    }
}

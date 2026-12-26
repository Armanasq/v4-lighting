import QtQuick
import QtQuick.Controls.Basic as C
// A longer text that comes with the app, such as its license, read inside the window.
C.Popup {
    id: root
    property string title
    property var parts: []   // paragraphs
    function show(title, text) { root.title = title; root.parts = text.split("\n\n"); open(); lines.positionViewAtBeginning() }
    parent: C.Overlay.overlay
    anchors.centerIn: parent
    modal: true; focus: true; padding: 20
    width: Math.min(560, parent.width - 32); height: parent.height - 48
    closePolicy: C.Popup.CloseOnEscape | C.Popup.CloseOnPressOutside
    background: Panel { Rectangle { z: -1; anchors.fill: parent; radius: 12; color: "#14161b" } }
    onOpened: lines.forceActiveFocus(Qt.TabFocusReason)
    contentItem: Item {
        Txt { height: 36; width: parent.width - 100; size: 19; strong: true; text: root.title }
        Btn { anchors.right: parent.right; text: "Close"; onClicked: root.close() }
        ListView {
            id: lines
            y: 48; width: parent.width; height: parent.height - y; clip: true; spacing: 12
            model: root.parts; boundsBehavior: Flickable.StopAtBounds; keyNavigationEnabled: false; activeFocusOnTab: true
            Accessible.role: Accessible.StaticText; Accessible.name: root.title
            function move(by) { contentY = Math.max(originY, Math.min(originY + Math.max(0, contentHeight - height), contentY + by)) }
            Keys.onUpPressed: move(-60)
            Keys.onDownPressed: move(60)
            Keys.onPressed: e => { if (e.key === Qt.Key_PageUp || e.key === Qt.Key_PageDown) { move((e.key === Qt.Key_PageUp ? -1 : 1) * height * .9); e.accepted = true } }
            C.ScrollBar.vertical: C.ScrollBar {}
            delegate: Txt { required property string modelData; width: ListView.view.width - 14; wrapMode: Text.Wrap; size: 13; color: T.muted; text: modelData }
        }
    }
}

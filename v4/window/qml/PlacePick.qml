import QtQuick
import QtQuick.Controls.Basic as C
// All places for a strip on a page of their own above the window. It closes with the choice.
C.Popup {
    id: root
    property string value
    property string title: "Where does the strip run?"
    signal picked(string key)
    parent: C.Overlay.overlay; anchors.centerIn: parent
    width: Math.min(824, parent.width - 48); height: Math.min(parent.height - 48, places.height + 104); padding: 20; modal: true; focus: true
    closePolicy: C.Popup.CloseOnEscape | C.Popup.CloseOnPressOutside
    C.Overlay.modal: Rectangle { color: "#99000000" }
    background: Panel { Rectangle { z: -1; anchors.fill: parent; radius: 12; color: "#14161b" } }
    onOpened: { area.contentY = 0; places.first() }
    contentItem: Item {
        Txt { width: parent.width - 48; height: 36; size: 19; strong: true; text: root.title; Accessible.role: Accessible.Heading; Accessible.name: text }
        Btn { anchors.right: parent.right; width: 34; height: 34; flat: true; sign: "x"; iconSize: 18; hint: "Close"; onClicked: root.close() }
        Scroll {
            id: area
            y: 48; width: parent.width; height: parent.height - y; contentHeight: places.height + 4
            PlaceCards { id: places; x: 2; y: 2; width: parent.width - 16; value: root.value; edits: true; onPicked: key => { root.close(); root.picked(key) } }
        }
    }
}

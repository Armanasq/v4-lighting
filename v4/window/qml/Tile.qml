import QtQuick
import QtQuick.Effects
// An effect to pick. Its picture is subdued until it is pointed at, so that the device itself stays the brightest thing.
Item {
    id: root
    property string what
    property int number: 0
    property var lying: null         // of a strip: see Preview
    property string name
    property string note
    property string about            // shown when the pointer rests on it
    property bool on: false
    property bool near: true         // whether it can be seen; previews out of sight would only cost time
    property bool quiet: true        // subdued as said above
    property bool stop: true         // for Tab
    signal picked()
    readonly property bool hot: over.hovered || activeFocus
    Accessible.role: Accessible.Button; Accessible.name: name; Accessible.description: about ? note + ". " + about : note; Accessible.checked: on; Accessible.focusable: true
    Accessible.onPressAction: picked()
    activeFocusOnTab: stop
    Keys.onReturnPressed: picked(); Keys.onEnterPressed: picked(); Keys.onSpacePressed: picked()
    RectangularShadow { visible: root.on || root.hot; anchors.fill: glass; radius: 9; blur: root.on ? 20 : 12; color: root.on ? "#55ffcf7a" : "#33ffffff" }
    Rectangle {
        id: glass
        width: parent.width; height: parent.height - 26; radius: 9; color: "#050608"
        border.width: root.on || root.hot ? 2 : 1; border.color: root.on ? T.lamp : root.hot ? "#d5d8e0" : "#2affffff"
        Preview { lying: root.lying; visible: root.near; anchors.fill: parent; anchors.margins: 3; what: root.what; number: root.number; calm: root.hot || !root.quiet ? 0 : 1; Behavior on calm { NumberAnimation { duration: 160 } } }
    }
    Txt { y: parent.height - 22; width: parent.width; text: root.name; size: 14; strong: root.on; color: root.on ? T.lamp : root.hot ? T.text : T.muted }
    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
    TapHandler { id: tap; onTapped: root.picked() }
    Tip { text: root.about; hovered: over.hovered; focused: root.activeFocus; pressed: tap.pressed }
}

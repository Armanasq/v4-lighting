import QtQuick
import QtQuick.Effects
// An effect to pick. Its picture is subdued until it is pointed at, so that the device itself stays the brightest thing.
Item {
    id: root
    property string what
    property int number: 0
    property var lying: null         // of a strip: see Preview
    property Item whole: null        // see Preview
    property string name
    property string note
    property string about            // shown when the pointer rests on it
    property bool on: false
    property bool near: true         // whether it can be seen; previews out of sight would only cost time
    property bool quiet: true        // subdued as said above
    property bool stop: true         // for Tab
    property string picture          // the name of a drawn one that takes the place of the device, see P.ambient
    property bool waits: false       // its picture is not wanted yet, as making one takes long
    property string says             // stands under its name
    property int frame: 0
    readonly property real below: 26 + (says ? 56 : 0)
    signal picked()
    readonly property bool hot: over.hovered || activeFocus
    Accessible.role: Accessible.Button; Accessible.name: name; Accessible.description: about ? note + ". " + about : note; Accessible.checked: on; Accessible.focusable: true
    Accessible.onPressAction: picked()
    activeFocusOnTab: stop || activeFocus   // what has the keyboard must be one
    Keys.onReturnPressed: picked(); Keys.onEnterPressed: picked(); Keys.onSpacePressed: picked()
    RectangularShadow { visible: root.on || root.hot; anchors.fill: glass; radius: 9; blur: root.on ? 20 : 12; color: root.on ? "#55ffcf7a" : "#33ffffff" }
    Rectangle {
        id: glass
        width: parent.width; height: parent.height - root.below; radius: 9; color: "#050608"
        border.width: root.on || root.hot ? 2 : 1; border.color: root.on ? T.lamp : root.hot ? "#d5d8e0" : "#2affffff"
        Image { visible: root.picture !== ""; anchors.fill: parent; anchors.margins: 3; fillMode: Image.PreserveAspectCrop; cache: false; source: root.picture && !root.waits ? "image://v4/" + root.picture + "/" + root.frame : "" }
        Timer { running: root.picture !== "" && root.hot && root.near; repeat: true; interval: 66; onTriggered: { P.moveOn(root.picture); root.frame++ } }
        Preview { whole: root.whole; lying: root.lying; visible: root.near && root.picture === ""; anchors.fill: parent; anchors.margins: 3; what: root.what; number: root.number; calm: root.hot || !root.quiet ? 0 : .5; Behavior on calm { NumberAnimation { duration: 160 } } }
    }
    Rectangle { visible: root.activeFocus; anchors.fill: glass; anchors.margins: 2; radius: 7; color: "transparent"; border.width: 2; border.color: T.text }   // also on the chosen one
    Txt { visible: root.says !== ""; y: parent.height - 56; width: parent.width; height: 54; verticalAlignment: Text.AlignTop; wrapMode: Text.WordWrap; elide: Text.ElideRight; size: 13; color: T.muted; text: root.says }
    Txt { y: parent.height - root.below + 4; width: parent.width; text: root.name; size: 14; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 12; strong: root.on; color: root.on ? T.lamp : root.hot || root.says ? T.text : T.muted }
    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
    TapHandler { id: tap; onTapped: root.picked() }
    Tip { text: root.about; hovered: over.hovered; focused: root.activeFocus; pressed: tap.pressed }
}

import QtQuick
import QtQuick.Window
// The page of "The Color Nobody Sent", see engine/unsent.py: a sentence before, one dark minute with a dot to look at, and after it what was really sent.
// It goes to the largest screen, as that is the one with the light behind it.
Window {
    id: root
    property string part: "before"      // then "minute" and "after"
    signal done()
    title: "The Color Nobody Sent"
    screen: { let best = Qt.application.screens[0]; for (const one of Qt.application.screens) if (one.width / one.pixelDensity > best.width / best.pixelDensity) best = one; return best }
    transientParent: null      // or Escape would also be that of the window behind it
    visibility: Window.FullScreen
    color: "black"
    function begin() { part = "minute"; D.wonder("unsent", {"begin": true}); clock.restart(); field.forceActiveFocus() }
    function leave() { if (part === "minute") { part = "left"; D.wonder("unsent", {"begin": false}) } done() }
    onClosing: leave()
    Component.onDestruction: if (part === "minute") D.wonder("unsent", {"begin": false})      // whatever took it away
    onActiveChanged: if (!active && part === "minute") leave()      // another window is in front, so nobody looks at the dot
    Timer { id: clock; interval: 60000; onTriggered: { root.part = "after"; again.forceActiveFocus(Qt.TabFocusReason) } }
    Item {
        id: field
        anchors.fill: parent; focus: true
        Component.onCompleted: start.forceActiveFocus(Qt.TabFocusReason)
        Keys.onEscapePressed: root.leave()
        Rectangle { anchors.fill: parent; color: "#8c8c8c"; opacity: root.part === "before" ? .16 : 0; Behavior on opacity { NumberAnimation { duration: 3500 } } }   // the screen goes dark too
        Rectangle { visible: root.part !== "after"; anchors.centerIn: parent; width: 9; height: 9; radius: 5; color: "#9a9a9a"; Accessible.role: Accessible.Graphic; Accessible.name: "The dot to look at" }
        MouseArea { anchors.fill: parent; enabled: root.part === "minute"; cursorShape: Qt.BlankCursor }
        Column {
            visible: root.part === "before"; width: Math.min(620, parent.width - 60); spacing: 16
            anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.verticalCenter; anchors.bottomMargin: 46
            Txt { Accessible.role: Accessible.StaticText; Accessible.name: text; width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; size: 24; strong: true; text: "Look at the dot in the middle of the screen for one minute, and at nothing else." }
            Txt { Accessible.role: Accessible.StaticText; Accessible.name: text; width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; color: "#c4c6cc"
                text: D.plays("unsent") ? "Make the room dark and sit as you always do. The light changes slowly and never flashes. Escape stops it at any time."
                                        : "Your lights do not show this profile now, so nothing would happen. Show it first, then come back." }
        }
        Row {
            visible: root.part === "before"; spacing: 10; anchors.horizontalCenter: parent.horizontalCenter; anchors.top: parent.verticalCenter; anchors.topMargin: 46
            Btn { id: start; text: "Begin"; primary: true; enabled: D.plays("unsent"); hint: "Begin the minute"; tip: false; onClicked: root.begin() }
            Btn { text: "Close"; onClicked: root.leave() }
        }
        Column {
            visible: root.part === "after"; width: Math.min(620, parent.width - 60); spacing: 16; anchors.centerIn: parent
            Txt { Accessible.role: Accessible.StaticText; Accessible.name: text; width: parent.width; wrapMode: Text.WordWrap; size: 24; strong: true; text: "Did a green light run round the screen? No lamp sent it." }
            Txt { Accessible.role: Accessible.StaticText; Accessible.name: text; width: parent.width; wrapMode: Text.WordWrap; color: "#c4c6cc"; lineHeight: 1.25
                text: "The ring was violet, and the gap in it was gray. Your eye grew tired of the violet and made the green itself." }
            Txt { Accessible.role: Accessible.StaticText; Accessible.name: text; width: parent.width; wrapMode: Text.WordWrap; color: "#c4c6cc"; lineHeight: 1.25
                text: "At the end both halves of the wall sent the same green. If the left one looked stronger, you saw a green that no lamp here can make: the violet had prepared that half of your eye." }
            Txt { Accessible.role: Accessible.StaticText; Accessible.name: text; width: parent.width; wrapMode: Text.WordWrap; color: "#c4c6cc"; lineHeight: 1.25
                text: "If you saw nothing of this, the gray may be brighter or darker than the violet on your lights. Change \"Brightness of the gray\" a little and try again." }
            Row { spacing: 10
                Btn { id: again; text: "Once more"; onClicked: root.begin() }
                Btn { text: "Close"; primary: true; onClicked: root.leave() } }
        }
    }
}

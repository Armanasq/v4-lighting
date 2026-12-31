import QtQuick
// What is left of the time while Ambient Focus shows, and what one can do about it. Nothing for all other profiles.
Column {
    id: root
    readonly property var now: U.now
    visible: now.shows === true
    spacing: 9
    Txt { width: parent.width; wrapMode: Text.WordWrap; size: 19; strong: true; text: root.now.title || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Rectangle { width: parent.width; height: 6; radius: 3; color: "#24ffffff"
        Rectangle { width: Math.max(6, parent.width * (root.now.part || 0)); height: 6; radius: 3; color: T.lamp } }
    Txt { width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: root.now.about || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Row { spacing: 8
        Btn { visible: root.now.over !== true; size: 14; text: root.now.paused ? "Go on" : "Pause"; primary: root.now.paused === true; hint: root.now.paused ? "The time goes on from here" : "The sun and the time stand still"; onClicked: U.ask(root.now.paused ? "go on" : "pause") }
        Btn { size: 14; primary: root.now.over === true; text: "Start again"; hint: "From the first minute, with the short show at the beginning"; onClicked: U.ask("again") }
    }
    Item { width: parent.width; height: 50
        Txt { text: "How long it takes"; size: 14; color: T.muted; height: 22 }
        Txt { anchors.right: parent.right; height: 22; size: 14; strong: true; text: (root.now.minutes || 0) + " min" }
        Fader { y: 22; width: parent.width; from: 5; to: 120; stepSize: 5; whole: true; value: root.now.minutes || 50; say: "Minutes of Focus"; onChanged: (v, drag) => U.setMinutes(v, drag) } }
}

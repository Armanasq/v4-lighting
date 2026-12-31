import QtQuick
// On Profiles, if the profile that shows is one of the wonders: what it is, what it waits for, and what can be done about that here. Without it one that is dark until music plays looks broken.
Column {
    id: root
    readonly property var one: P.one.wonder || {}
    readonly property bool dreams: one.pattern === "dream"
    visible: !!one.pattern
    spacing: 8
    component Says: Txt { width: root.width; wrapMode: Text.WordWrap; size: 14; Accessible.role: Accessible.StaticText; Accessible.name: text }   // a plain Text is not told to a screen reader
    Says { text: root.one.waits || ""; color: T.lamp }
    BeginMinute { visible: root.one.pattern === "unsent" }
    Item {
        visible: root.dreams; width: parent.width; height: 28
        Txt { height: parent.height; text: "Remember my days" }
        Toggle { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; say: "Remember my days"; Accessible.description: days.text; checked: root.dreams && O.all.remember; onToggled: O.setRemember(checked) }   // the one of the settings
    }
    Says { id: days; visible: root.dreams; size: 13; color: T.muted
        text: "Once a minute it keeps 13 colors of the screen, how many keys you pressed and whether music played, for 14 days, and what Someone Small lived through. All of it is only on this computer. While this is off, the dream is of a made-up day." }
    Says { text: root.one.about || ""; size: 13; color: T.muted }
}

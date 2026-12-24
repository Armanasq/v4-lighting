import QtQuick
import QtQuick.Controls.Basic as C
// All devices with their numbers, for everyone who can't or won't use the picture, and the groups.
Item {
    id: root
    function icon(t) { return {keyboard: "keyboard", laptop: "keyboard", mouse: "mouse", mousepad: "rectangle-horizontal", strip: "minus"}[t.kind] || "lightbulb" }
    Txt { id: title; text: "Room"; size: 25; strong: true; height: 34 }
    Txt { x: title.width + 12; y: 3; height: 34; size: 14; color: T.muted; text: R.things.length + (R.things.length === 1 ? " device" : " devices") }
    Flickable {
        id: area
        y: 46; width: parent.width; height: parent.height - 46; contentHeight: all.height; clip: true; boundsBehavior: Flickable.StopAtBounds
        C.ScrollBar.vertical: C.ScrollBar {}
        Column {
            id: all
            width: area.width; spacing: 4
            Repeater {
                model: R.things.length
                Item {
                    id: row
                    required property int index
                    property var thing: R.things[index] || thing
                    width: all.width; height: 50
                    activeFocusOnTab: true
                    function choose(more) { R.select([thing.id], more ? "toggle" : "only") }
                    Keys.onReturnPressed: choose(false); Keys.onSpacePressed: choose(true)
                    Accessible.role: Accessible.ListItem; Accessible.name: "In the list: " + thing.says; Accessible.focusable: true; Accessible.selected: thing.chosen; Accessible.onPressAction: choose(false)
                    Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 9; color: row.thing.chosen ? "#26ffdf9e" : over.hovered ? "#14ffffff" : "transparent"; border.width: row.activeFocus ? 2 : row.thing.chosen ? 1 : 0; border.color: row.activeFocus ? T.lamp : "#8cffdf9e" }
                    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                    TapHandler { acceptedModifiers: Qt.KeyboardModifierMask; onTapped: row.choose((point.modifiers & (Qt.ShiftModifier | Qt.ControlModifier)) !== 0) }
                    Icon { x: 11; anchors.verticalCenter: parent.verticalCenter; name: root.icon(row.thing); size: 20; ink: row.thing.chosen ? T.lamp : T.muted }
                    Txt { x: 41; y: 6; height: 20; width: parent.width - 41 - 40; text: row.thing.name; strong: true; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 12; opacity: row.thing.on ? 1 : .55 }
                    Txt { x: 41; y: 26; height: 17; width: parent.width - 41 - 40; size: 13; color: row.thing.placed ? T.muted : T.lamp; text: row.thing.placed ? row.thing.where : "New: place me" }
                    Btn { anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter; width: 30; height: 30; flat: true; iconSize: 17; sign: "power"; opacity: row.thing.on ? 1 : .5
                        hint: "Turn " + row.thing.name + (row.thing.on ? " off" : " on"); onClicked: { R.select([row.thing.id], "only"); R.setOn(!row.thing.on) } }
                }
            }
            Item { width: 1; height: 8 }
            Txt { visible: R.groups.length > 0; x: 8; text: "Groups"; size: 14; color: T.muted; height: 22 }
            Repeater {
                model: R.groups
                Item {
                    id: group
                    required property var modelData
                    width: all.width; height: 38
                    Btn { x: 2; width: parent.width - 44; height: 34; size: 14; text: group.modelData.name; hint: "Choose this group"; checked: group.modelData.on; onClicked: R.select(group.modelData.ids, "only") }
                    Btn { anchors.right: parent.right; anchors.rightMargin: 6; y: 2; width: 30; height: 30; flat: true; sign: "trash-2"; iconSize: 16; hint: "Delete the group " + group.modelData.name; onClicked: R.deleteGroup(group.modelData.name) }
                }
            }
            Txt { width: parent.width; leftPadding: 8; topPadding: 6; size: 13; color: T.muted; wrapMode: Text.WordWrap; visible: R.things.length > 1; text: "Shift adds more to the choice. Several can be saved as a group." }
        }
    }
}

import QtQuick
// The effects of the profile that shows now, the top one first, and in which region each one shows.
Item {
    id: root
    property var regions: G          // or V, those of the room
    readonly property var layers: S.layers
    readonly property real step: 42
    readonly property real wanted: 54 + Math.max(1, Math.min(4, layers.length)) * step + 6
    readonly property bool wide: width > 640
    readonly property string all: "Everywhere"
    Panel { anchors.fill: parent }
    Txt { id: title; x: 16; y: 9; height: 34; text: "Effect layers"; size: 17; strong: true }
    Txt { visible: root.wide; x: title.x + title.width + 14; y: 10; height: 34; width: add.x - x - 10; size: 14; color: T.muted; text: "The upper ones lie over the lower ones, in " + D.current }
    Choice { id: add; anchors.right: parent.right; anchors.rightMargin: 14; y: 10; width: 190; height: 34; say: "Effect to add"; value: "Add an effect"; readonly property var known: D.effects; options: known.map(e => e.label); onPicked: n => S.add(D.effects.find(e => e.label === n).name) }
    Txt { visible: !root.layers.length; x: 16; y: 56; height: 34; width: parent.width - 32; size: 14; color: T.muted; text: "This profile has no effects, so the lights are dark." }
    Scroll {
        id: scroll
        x: 10; y: 52; width: parent.width - 20; height: parent.height - y - 6; contentHeight: root.layers.length * root.step
        Repeater {
            id: rows
            model: root.layers.length
            Rectangle {
                id: one
                required property int index
                property var entry: root.layers[index] || entry
                readonly property bool chosen: root.regions.one.name !== "" && entry.scope === root.regions.one.name
                y: index * root.step; width: scroll.width - 6; height: root.step - 5; radius: 8; opacity: drag.row === index ? .5 : 1
                color: chosen ? "#2cffdf9e" : over.hovered ? "#1effffff" : "#0fffffff"; border.width: activeFocus ? 2 : chosen ? 1 : 0; border.color: activeFocus ? T.lamp : "#8cffdf9e"
                activeFocusOnTab: true
                Accessible.role: Accessible.ListItem; Accessible.name: entry.label + ", " + entry.scope + ", layer " + (index + 1) + " from the top" + (entry.on ? "" : ", off"); Accessible.description: "Shift with Up and Down moves it"; Accessible.focusable: true
                Keys.onPressed: e => {
                    const by = e.key === Qt.Key_Down ? 1 : e.key === Qt.Key_Up ? -1 : 0, to = index + by
                    if (e.key === Qt.Key_Delete) { e.accepted = true; S.remove(entry.id); return }
                    if (!by || !(e.modifiers & Qt.ShiftModifier)) return
                    e.accepted = true
                    if (to >= 0 && to < root.layers.length) { S.move(entry.id, to); Qt.callLater(() => { const row = rows.itemAt(to); if (row) row.forceActiveFocus(Qt.TabFocusReason) }) }
                }
                HoverHandler { id: over }
                Icon { x: 5; anchors.verticalCenter: parent.verticalCenter; name: "grip-vertical"; size: 18; ink: T.muted }
                Preview { x: 82; y: 4; width: root.wide ? 96 : 60; height: parent.height - 8; what: one.entry.what; number: one.entry.number; opacity: one.entry.on ? 1 : .3 }
                Txt { x: root.wide ? 192 : 152; height: parent.height; width: tools.x - x - 8; text: one.entry.label + ({type: ", typing", idle: ", idle"}[one.entry.role] || ""); strong: true; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 12; color: one.entry.on ? T.text : T.muted }
                Item { id: tools; x: parent.width - (root.wide ? 330 : 214); width: 1; height: 1 }
            }
        }
        Reorder {
            id: drag
            width: scroll.width; height: root.layers.length * root.step; count: root.layers.length; step: root.step
            onPicked: row => { const layer = root.layers[row]; root.regions.choose(layer.limited ? layer.scope : "") }
            onMoved: (row, to) => S.move(root.layers[row].id, to)
        }
        Repeater {   // over that, to be clicked
            model: root.layers.length
            Item {
                id: use
                required property int index
                property var entry: root.layers[index] || entry
                y: index * root.step; width: scroll.width - 6; height: root.step - 5
                Toggle { x: 28; anchors.verticalCenter: parent.verticalCenter; checked: use.entry.on; say: use.entry.label + " shows"; onToggled: D.toggleLayer(use.entry.id) }
                Row {
                    anchors.right: parent.right; anchors.rightMargin: 4; height: parent.height; spacing: 4
                    Txt { visible: root.wide; height: parent.height; rightPadding: 6; size: 14; color: T.muted; text: "Shows in" }
                    Choice { width: root.wide ? 180 : 138; height: 32; anchors.verticalCenter: parent.verticalCenter; say: use.entry.label + " shows in"; value: use.entry.scope; options: [root.all].concat(root.regions.names); onPicked: n => S.limit(use.entry.id, n === root.all ? "" : n) }
                    Btn { width: 32; height: 32; anchors.verticalCenter: parent.verticalCenter; flat: true; iconSize: 16; sign: "sliders-horizontal"; hint: "Settings of " + use.entry.label; onClicked: { const id = use.entry.id; window.go("studio"); S.choose(id) } }
                    Btn { width: 32; height: 32; anchors.verticalCenter: parent.verticalCenter; flat: true; iconSize: 16; sign: "trash-2"; hint: "Remove " + use.entry.label; onClicked: S.remove(use.entry.id) }
                }
            }
        }
    }
}

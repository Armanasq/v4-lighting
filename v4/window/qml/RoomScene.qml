import QtQuick
// The scene of the room while its regions or its net are edited: everything in it, for the keyboard too.
Item {
    id: root
    property var page
    Txt { x: 8; text: "Your room"; size: 21; strong: true; height: 34 }
    Scroll {
        y: 46; width: parent.width; height: parent.height - 46; contentHeight: all.height
        Column {
            id: all
            width: root.width; spacing: 4
            DeskList.Part { sign: "draw-cube"; text: "The room, " + R.space.texts.width + " × " + R.space.texts.depth + " × " + R.space.texts.height + " " + K.unit; hint: "Its size and what stands in it"; onPicked: V.setTab("layout") }
            Item { width: parent.width; height: 34
                Txt { x: 8; height: 34; size: 14; color: T.muted; text: "Regions" + (V.list.length ? " (" + V.list.length + ")" : "") }
                Btn { anchors.right: parent.right; anchors.rightMargin: 6; width: 30; height: 30; flat: true; iconSize: 17; sign: "plus"; hint: "Add a region"; onClicked: V.add() } }
            DeskList.Zones { regions: V; keys: e => root.page.regionKey(e) }
            Txt { visible: !V.list.length; x: 8; width: parent.width - 12; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "A region is a part of the room with an effect of its own." }
            DeskList.Part { sign: "layout-grid"; text: "Mesh of " + V.mesh.text; more: V.mesh.many ? V.mesh.counts + " nodes, too many to draw" : V.mesh.says; eye: true; seen: V.mesh.shown; what: "the mesh"; hint: "How close its nodes are, and the resolution of the effects"; onPicked: V.setTab("mesh"); onLooked: V.toggle("mesh") }
            Item { width: parent.width; height: 28
                Txt { x: 8; text: "Things"; size: 14; color: T.muted; height: 28 }
                Fader { anchors.right: parent.right; width: 100; from: .1; to: 1; value: V.strength; say: "How clearly things are drawn"; onChanged: v => V.setStrength(v) }
            }
            Repeater {
                model: R.things.length
                Item {
                    id: row
                    required property int index
                    property var thing: R.things[index] || thing
                    width: all.width; height: 34; activeFocusOnTab: true
                    function choose() { const id = thing.id; V.setTab("layout"); R.select(id) }
                    Keys.onReturnPressed: choose(); Keys.onSpacePressed: choose()
                    Accessible.role: Accessible.ListItem; Accessible.name: "In the list: " + thing.says; Accessible.description: "Opens its size and place"; Accessible.focusable: true; Accessible.onPressAction: choose()
                    Rectangle { anchors.fill: parent; anchors.margins: 1; radius: 8; color: over.hovered ? "#14ffffff" : "transparent"; border.width: row.activeFocus ? 2 : 0; border.color: T.lamp }
                    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: row.choose() }
                    Icon { x: 11; anchors.verticalCenter: parent.verticalCenter; name: root.page.sign(row.thing.kind); size: 18; ink: T.muted }
                    Txt { x: 41; height: parent.height; width: parent.width - 41 - 40; text: row.thing.name; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 12 }
                    DeskList.Solo { regions: V; kind: "thing"; which: row.thing.id; what: row.thing.name; offered: over.hovered || row.activeFocus }
                    DeskList.Eye { readonly property string id: row.thing.id; what: row.thing.name; seen: V.hidden.indexOf(id) < 0; onClicked: V.toggle(id) }
                }
            }
        }
    }
}

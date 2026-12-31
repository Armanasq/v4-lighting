import QtQuick
// What can be dragged into the room, and what stands there, for everyone who can't or won't use the picture.
Item {
    id: root
    property var page
    property var view
    property bool adding: true
    readonly property var kinds: R.kinds
    readonly property var groups: {
        const lights = ["bulb", "floor lamp", "light panel", "light bar", "wall strip"], walls = ["window", "door"]
        return [{name: "Lights", kinds: kinds.filter(k => lights.includes(k.kind))}, {name: "Furniture", kinds: kinds.filter(k => !lights.includes(k.kind) && !walls.includes(k.kind))},
                {name: "In the walls", kinds: kinds.filter(k => walls.includes(k.kind))}]
    }
    property string kind: ""         // being dragged out of the list
    property point at                // the mouse, in `view`
    property bool there: false       // it has reached the picture
    function move(p) {
        at = p
        if (!there && page.inside(p.x, p.y)) { there = true; page.hold(); R.bring(kind) }
        if (there) page.drag(p.x, p.y)
    }
    function drop() {
        if (there) { if (page.inside(at.x, at.y)) R.drop(); else R.cancel() }
        there = false; kind = ""
    }
    Segment { id: tabs; height: 36; value: root.adding ? "add" : "in"; options: [{name: "add", label: "Add"}, {name: "in", label: "In the room, " + R.things.length}]; onPicked: n => root.adding = n === "add" }
    Txt { visible: root.adding; y: 42; width: parent.width; height: 24; size: 13; color: T.muted; text: "Drag one in, or click it" }
    Scroll {
        id: area
        y: root.adding ? 68 : 48; width: parent.width; height: parent.height - y - 54; contentHeight: (root.adding ? tiles : rows).height + 8; interactive: root.kind === ""
        Column {
            id: tiles
            visible: root.adding; spacing: 4
            Repeater {
                model: root.groups
                Column {
                    id: sort
                    required property var modelData
                    spacing: 2
                    Txt { text: sort.modelData.name; height: 22; size: 14; color: T.muted; Accessible.role: Accessible.Heading; Accessible.name: text }
                    Grid {
                        columns: 3; spacing: 6
                        Repeater {
                            model: sort.modelData.kinds
                            Item {
                                id: tile
                                required property var modelData
                                width: (area.width - 20) / 3; height: 56
                                activeFocusOnTab: true
                                Keys.onReturnPressed: R.add(modelData.kind); Keys.onEnterPressed: R.add(modelData.kind); Keys.onSpacePressed: R.add(modelData.kind)
                                Accessible.role: Accessible.Button; Accessible.name: "Add: " + modelData.label; Accessible.focusable: true; Accessible.onPressAction: R.add(modelData.kind)
                                Rectangle {
                                    anchors.fill: parent; radius: 9; border.width: tile.activeFocus ? 2 : 1; border.color: tile.activeFocus || grab.containsMouse ? T.lamp : "#22ffffff"
                                    gradient: Gradient { GradientStop { position: 0; color: grab.containsMouse ? "#363b46" : "#23262e" } GradientStop { position: 1; color: grab.containsMouse ? "#2a2e37" : "#1a1c22" } }
                                }
                                Icon { anchors.horizontalCenter: parent.horizontalCenter; y: 7; size: 21; ink: T.muted; name: page.sign(tile.modelData.kind) }
                                Txt { y: 31; height: 20; width: parent.width; horizontalAlignment: Text.AlignHCenter; size: 13; text: tile.modelData.label }
                                MouseArea {
                                    id: grab
                                    property point from
                                    anchors.fill: parent; hoverEnabled: true; preventStealing: true; cursorShape: Qt.OpenHandCursor
                                    onPressed: e => from = Qt.point(e.x, e.y)
                                    onPositionChanged: e => {
                                        if (!pressed) return
                                        if (!root.kind && Math.hypot(e.x - from.x, e.y - from.y) > 5) root.kind = tile.modelData.kind
                                        if (root.kind) root.move(mapToItem(root.view, e.x, e.y))
                                    }
                                    onReleased: { if (root.kind) root.drop(); else { page.hold(); R.add(tile.modelData.kind) } }
                                    onCanceled: root.drop()
                                }
                            }
                        }
                    }
                }
            }
        }
        Column {
            id: rows
            visible: !root.adding; width: area.width; spacing: 4
            Repeater {
                model: R.things.length
                Item {
                    id: row
                    required property int index
                    property var thing: R.things[index] || thing
                    width: rows.width; height: 50
                    activeFocusOnTab: true
                    Keys.onReturnPressed: R.select(thing.id); Keys.onEnterPressed: R.select(thing.id); Keys.onSpacePressed: R.select(thing.id)
                    Accessible.role: Accessible.ListItem; Accessible.name: "In the list: " + thing.says; Accessible.focusable: true; Accessible.selected: thing.chosen; Accessible.onPressAction: R.select(thing.id)
                    Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 9; color: row.thing.chosen ? "#26ffdf9e" : over.hovered ? "#14ffffff" : "transparent"; border.width: row.activeFocus ? 2 : row.thing.chosen ? 1 : 0; border.color: row.activeFocus ? T.lamp : "#8cffdf9e" }
                    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor; onHoveredChanged: root.page.pointed = hovered ? row.thing.id : "" }
                    TapHandler { onTapped: { row.forceActiveFocus(Qt.MouseFocusReason); R.select(row.thing.id) } }
                    Txt { x: 12; y: 6; height: 20; width: parent.width - 24; text: row.thing.name; strong: true }
                    Txt { x: 12; y: 26; height: 17; width: parent.width - 24; size: 13; color: T.muted; text: row.thing.where }
                }
            }
        }
    }
    DeskList.Part { y: parent.height - 50; sign: "layout-grid"; text: "Mesh of " + V.mesh.text; more: V.mesh.sum; hint: "How close its nodes are, and the resolution of the effects"; onPicked: V.setTab("mesh") }
    Rectangle {   // on its way into the picture
        parent: root.page; visible: root.kind !== "" && !root.there; z: 20
        x: root.at.x + root.page.before + 12; y: root.at.y + 60 + 12; width: name.implicitWidth + 24; height: 30; radius: 8; color: "#f0101217"; border.width: 1; border.color: T.lamp
        Txt { id: name; anchors.centerIn: parent; size: 14; strong: true; text: (root.kinds.find(k => k.kind === root.kind) || {label: ""}).label }
    }
}

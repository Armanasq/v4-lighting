import QtQuick
// The profile that shows now, effect by effect over all devices: what lies on top of what, and where.
Item {
    id: root
    readonly property real before: 356
    readonly property real after: 316
    readonly property real room: width - before - after
    readonly property var lit: D.devicesFound.filter(d => d.lit && d.number >= 0)
    property bool adding: true          // what a click on an effect does: a new layer, or another effect for the chosen one
    property string shelf: "moving"
    readonly property var layers: S.layers
    readonly property real step: 64
    Component.onCompleted: Qt.callLater(S.keep)
    onLayersChanged: Qt.callLater(S.keep)
    Row {
        x: 16; y: 74; spacing: 12
        Btn { sign: "chevron-left"; hint: "All profiles"; anchors.verticalCenter: parent.verticalCenter; onClicked: window.go("profiles") }
        Column {
            Txt { text: D.current; size: 21; strong: true; height: 27; width: root.before - 80 }
            Txt { text: root.layers.length === 1 ? "One effect" : root.layers.length + " effects, the top one first"; size: 14; color: T.muted; height: 17 }
        }
    }
    Scroll {
        id: scroll
        x: 16; y: 130; width: root.before - 28; height: root.height - y - 20; contentHeight: stack.height + 40
        Item {
            id: stack
            width: scroll.width - 10; height: root.layers.length * root.step
            Repeater {
                id: rows
                model: root.layers.length
                Rectangle {
                    id: one
                    required property int index
                    property var entry: root.layers[index] || entry
                    readonly property bool chosen: D.chosen.id === entry.id
                    y: index * root.step; width: stack.width; height: root.step - 6; radius: 9; opacity: drag.row === index ? .5 : 1
                    color: chosen ? "#2cffdf9e" : over.hovered ? "#1effffff" : "#12ffffff"; border.width: activeFocus ? 2 : 1; border.color: chosen || activeFocus ? T.lamp : "#1effffff"
                    activeFocusOnTab: true
                    Accessible.role: Accessible.ListItem; Accessible.name: entry.label + ", " + entry.where + ", layer " + (index + 1) + " from the top"; Accessible.description: "Shift with Up and Down moves it"; Accessible.focusable: true; Accessible.onPressAction: S.choose(entry.id)
                    Keys.onReturnPressed: S.choose(entry.id); Keys.onSpacePressed: S.choose(entry.id); Keys.onDeletePressed: S.remove(entry.id)
                    Keys.onPressed: e => {
                        const by = e.key === Qt.Key_Down ? 1 : e.key === Qt.Key_Up ? -1 : 0, to = index + by
                        if (!by || !(e.modifiers & Qt.ShiftModifier)) return
                        e.accepted = true
                        if (to >= 0 && to < root.layers.length) { S.move(entry.id, to); Qt.callLater(() => { const row = rows.itemAt(to); if (row) row.forceActiveFocus(Qt.TabFocusReason) }) }
                    }
                    HoverHandler { id: over }
                    Icon { x: 3; anchors.verticalCenter: parent.verticalCenter; name: "grip-vertical"; size: 18; ink: T.muted }
                    Preview { x: 24; y: 11; width: 72; height: 36; what: one.entry.what; number: one.entry.number; opacity: one.entry.on ? 1 : .3 }
                    Txt { x: 106; y: 8; height: 22; width: parent.width - 106 - 104; text: one.entry.label; size: 15; strong: true; color: one.chosen ? T.lamp : T.text }
                    Txt { x: 106; y: 34; height: 16; width: parent.width - 106 - 6; size: 13; color: T.muted; text: (one.entry.role === "type" ? "Typing. " : one.entry.role === "idle" ? "Idle. " : "") + one.entry.where }
                }
            }
            MouseArea {                      // over the rows, which are made anew when one is dropped
                id: drag
                property int row: -1
                property int to: -1
                property real first
                anchors.fill: parent; preventStealing: true; cursorShape: row >= 0 ? Qt.ClosedHandCursor : Qt.PointingHandCursor
                function at(y) { return Math.max(0, Math.min(root.layers.length - 1, Math.floor(y / root.step))) }
                onPressed: e => first = e.y
                onPositionChanged: e => { if (row < 0 && Math.abs(e.y - first) > 5) row = at(first); if (row >= 0) to = at(e.y) }
                onReleased: e => { const from = row, goal = to; row = to = -1; if (from < 0) S.choose(root.layers[at(e.y)].id); else if (goal !== from) S.move(root.layers[from].id, goal) }
                onCanceled: row = to = -1
            }
            Rectangle { visible: drag.row >= 0 && drag.to !== drag.row; y: (drag.to + (drag.to > drag.row ? 1 : 0)) * root.step - 5; width: parent.width; height: 3; radius: 1.5; color: T.lamp }
            Repeater {                       // over that, to be clicked
                model: root.layers.length
                Row {
                    required property int index
                    property var entry: root.layers[index] || entry
                    x: stack.width - width - 4; y: index * root.step + 3
                    Btn { width: 30; height: 30; flat: true; iconSize: 16; sign: "copy"; hint: "Copy " + entry.label; onClicked: S.copy(entry.id) }
                    Btn { width: 30; height: 30; flat: true; iconSize: 16; sign: "trash-2"; hint: "Remove " + entry.label; onClicked: S.remove(entry.id) }
                    Btn { width: 30; height: 30; flat: true; iconSize: 17; sign: entry.on ? "eye" : "eye-off"; hint: (entry.on ? "Hide " : "Show ") + entry.label; onClicked: D.toggleLayer(entry.id) }
                }
            }
        }
        Txt { visible: !root.layers.length; width: parent.width - 20; wrapMode: Text.WordWrap; size: 15; color: T.muted; text: "This profile has no effects, so the lights are dark. Pick one on the right." }
    }
    // All devices as they are lit now, and whether the chosen effect is on them
    Row {
        id: gear
        x: root.before; y: 76; spacing: 12; height: Math.max(120, Math.min(210, root.height * .24))
        readonly property var entry: root.layers.find(l => l.id === D.chosen.id) || null
        Repeater {
            model: root.lit.length
            Item {
                id: device
                required property int index
                property var one: root.lit[index] || one
                readonly property var mine: gear.entry ? gear.entry.devices.find(d => d.id === one.id) || null : null
                readonly property string covers: mine ? mine.covers : "none"
                width: (root.room - 12 * (root.lit.length - 1)) / root.lit.length; height: gear.height
                Panel { anchors.fill: parent; lit: device.covers === "all" }
                Item {
                    x: 10; y: 10; width: parent.width - 20; height: parent.height - 56; clip: true
                    DeviceView { anchors.centerIn: parent; number: Math.max(0, device.one.number); fill: .62; legend: 0; mm: shape ? Math.min(parent.width / shape.width, parent.height / shape.height) : 1 }
                }
                Toggle { id: there; x: 12; y: parent.height - 34; enabled: gear.entry !== null; checked: device.covers !== "none"; say: (gear.entry ? gear.entry.label : "The effect") + " on " + device.one.name; onToggled: S.cover(gear.entry.id, device.one.id, checked) }
                Txt { x: 20 + there.width; y: parent.height - 43; width: parent.width - x - 8; height: 40; size: 14; wrapMode: Text.WordWrap; maximumLineCount: 2; lineHeight: .9; color: device.covers === "none" ? T.muted : T.text; text: device.one.name + (device.covers === "some" ? ", some lights" : "") }
            }
        }
    }
    Panel { id: board; x: root.before; y: gear.y + gear.height + 14; width: root.room; height: root.height - y - 20 }
    Item {
        anchors.fill: board; anchors.margins: 14
        Segment { id: kinds; value: root.shelf; onPicked: n => root.shelf = n; options: [{name: "moving", label: "By itself"}, {name: "sound", label: "From sound", icon: "music"}, {name: "keys", label: "From typing", icon: "zap"}] }
        Segment { x: parent.width - width; y: kinds.width + width + 12 > parent.width ? 42 : 0; id: does; value: root.adding ? "add" : "change"; onPicked: n => root.adding = n === "add"; options: [{name: "add", label: "Add on top", icon: "plus"}, {name: "change", label: "Change the chosen one"}] }
        Scroll {
            id: grid
            y: does.y + 46; width: parent.width + 10; height: parent.height - y + 10; contentHeight: tiles.height
            Grid {
                id: tiles
                columns: Math.max(1, Math.floor(grid.width / 150)); rowSpacing: 8; columnSpacing: 10
                Repeater {
                    model: D.effects.filter(p => root.shelf === (p.reacts || "moving"))
                    Tile { required property var modelData; width: grid.width / tiles.columns - 10; height: 96; near: y + height > grid.contentY && y < grid.contentY + grid.height
                        what: modelData.what; number: S.number; name: modelData.label; note: modelData.about; on: !root.adding && D.chosen.pattern === modelData.name; onPicked: root.adding ? S.add(modelData.name) : S.become(modelData.name) }
                }
            }
        }
    }
    Panel { id: side; x: root.width - 300; y: 74; width: 284; height: root.height - 74 - 20 }
    Column {
        id: when
        x: side.x + 18; y: side.y + 14; width: side.width - 36; spacing: 8; visible: gear.entry !== null
        Txt { text: "It shows"; size: 14; color: T.muted; height: 20 }
        Segment { size: 13; pad: 12; value: gear.entry ? gear.entry.role : ""; onPicked: n => S.setWhen(gear.entry.id, n); options: D.chosen.reacts === "keys" ? [{name: "type", label: "When you type"}, {name: "idle", label: "When idle"}] : [{name: "base", label: "Always"}, {name: "idle", label: "When idle"}] }
        Item { visible: !!gear.entry && gear.entry.role === "idle"; width: parent.width; height: 32
            Txt { text: "After"; size: 14; color: T.muted; height: 30 }
            Segment { anchors.right: parent.right; height: 30; size: 13; pad: 11; value: "" + D.chosen.after; options: [{name: "1", label: "1"}, {name: "5", label: "5"}, {name: "15", label: "15"}, {name: "30", label: "30 min"}]; onPicked: n => D.setAfter(Number(n)) } }
        Rectangle { width: parent.width; height: 1; color: "#2effffff" }
    }
    EffectSettings { x: side.x + 18; y: when.visible ? when.y + when.height + 12 : side.y + 18; width: side.width - 36; height: side.y + side.height - y - 14 }
    Txt { visible: D.message !== ""; x: 16; y: root.height - 22; height: 20; size: 13; color: D.messageIsTrouble ? T.warn : T.muted; text: D.message }
}

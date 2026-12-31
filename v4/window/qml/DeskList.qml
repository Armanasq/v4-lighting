import QtQuick
// All devices with their numbers, for everyone who can't or won't use the picture, and the groups.
Item {
    id: root
    property Item picture            // gets the keys that a device in the list has no use for, such as the arrows
    property var keys                // see Zones
    readonly property bool zoned: G.tab === "regions" || G.tab === "mesh"
    component Part: Item {            // a line of the scene that is no device
        id: part
        property string text
        property string more
        property string sign
        property bool eye: false
        property bool seen: true
        property string what: text    // for its eye
        property string hint
        signal picked()
        signal looked()
        width: parent.width; height: more ? 46 : 34; activeFocusOnTab: true
        Accessible.role: Accessible.ListItem; Accessible.name: "In the scene: " + text; Accessible.description: [more, hint].filter(t => t).join(". "); Accessible.focusable: true; Accessible.onPressAction: picked()
        Keys.onReturnPressed: picked()
        Keys.onEnterPressed: picked()
        Rectangle { anchors.fill: parent; anchors.margins: 1; radius: 8; color: lies.hovered ? "#14ffffff" : "transparent"; border.width: part.activeFocus ? 2 : 0; border.color: T.lamp }
        HoverHandler { id: lies; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: part.picked() }
        Icon { x: 11; y: part.more ? 13 : 8; name: part.sign; size: 18; ink: T.muted }
        Txt { x: 41; y: part.more ? 4 : 0; height: part.more ? 20 : part.height; width: parent.width - 41 - (part.eye ? 40 : 4); text: part.text; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 12; opacity: part.seen ? 1 : .55 }
        Txt { visible: part.more !== ""; x: 41; y: 23; height: 17; width: parent.width - 41 - 40; size: 13; color: T.muted; text: part.more; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11 }
        Eye { visible: part.eye; what: part.what; seen: part.seen; onClicked: part.looked() }
    }
    component Eye: Btn {
        property string what
        property bool seen: true
        anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter; width: 30; height: 30; flat: true; iconSize: 17; sign: seen ? "eye" : "eye-off"; opacity: seen ? 1 : .55; hint: (seen ? "Hide " : "Show ") + what
    }
    component Solo: Btn {              // only where it is wanted, as the names need the room
        property string kind
        property string which
        property string what
        property bool offered
        property var regions: G        // or V, those of the room
        readonly property bool mine: regions.alone.kind === kind && regions.alone.which === which
        visible: offered || mine && regions.tab !== "layout" || activeFocus; anchors.right: parent.right; anchors.rightMargin: 38; anchors.verticalCenter: parent.verticalCenter; width: 30; height: 30; flat: !mine; checked: mine; iconSize: 16; sign: "scan"
        hint: mine ? "Show everything again" : "Show only " + what; onClicked: { if (regions.tab === "layout") regions.setTab("regions"); regions.isolate(kind, which) }
    }
    component Zones: Column {         // a row for each region
        id: zones
        property var regions: G
        property var keys              // what the picture does with a key, while a row has the keyboard
        width: parent.width; spacing: 4
        Repeater {
            model: zones.regions.list.length
            Item {
                id: zone
                required property int index
                property var one: zones.regions.list[index] || one
                width: zones.width; height: 34; activeFocusOnTab: true
                function choose() { zones.regions.setTab("regions"); zones.regions.choose(one.name) }
                Keys.onPressed: e => { if (e.key === Qt.Key_Return || e.key === Qt.Key_Space) { choose(); e.accepted = true } else if (one.chosen) e.accepted = zones.keys(e) }
                Accessible.role: Accessible.ListItem; Accessible.name: "Region " + one.says; Accessible.focusable: true; Accessible.selected: one.chosen; Accessible.onPressAction: choose()
                Rectangle { anchors.fill: parent; anchors.margins: 1; radius: 8; color: zone.one.chosen ? "#26ffdf9e" : on.hovered ? "#14ffffff" : "transparent"; border.width: zone.activeFocus ? 2 : zone.one.chosen ? 1 : 0; border.color: zone.activeFocus ? T.lamp : "#8cffdf9e" }
                HoverHandler { id: on; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: { zone.forceActiveFocus(); zone.choose() } }
                Rectangle { x: 13; anchors.verticalCenter: parent.verticalCenter; width: 14; height: 14; radius: 3; color: Qt.alpha(zone.one.color, .45); border.width: 2; border.color: zone.one.color }
                Txt { x: 41; height: parent.height; width: parent.width - 41 - 40; text: zone.one.name; strong: true; opacity: zone.one.eye ? 1 : .55 }
                Solo { regions: zones.regions; kind: "region"; which: zone.one.name; what: zone.one.name; offered: on.hovered || zone.activeFocus }
                Eye { what: zone.one.name; seen: zone.one.eye; onClicked: zones.regions.setShown(zone.one.name, !zone.one.eye) }
            }
        }
    }
    Txt { x: 8; text: "Your desk"; size: 21; strong: true; height: 34 }
    Scroll {
        id: area
        y: 46; width: parent.width; height: parent.height - 46; contentHeight: all.height
        Item {
            id: all
            width: area.width; height: devices.height + parts.height + 14
            Column {      // first what the tab is about: the devices, or the regions and the mesh
                id: devices
                y: root.zoned ? parts.height + 14 : 0; width: parent.width; spacing: 4
                Part { sign: "monitor"; text: "The desk, " + K.space.texts.width + " × " + K.space.texts.depth + " " + K.unit; hint: "Its size and the room"; onPicked: { G.setTab("layout"); K.select([], "only") } }
                Item { width: parent.width; height: 28; visible: G.tab !== "layout" || L.on
                    Txt { x: 8; text: "Devices"; size: 14; color: T.muted; height: 28 }
                    Fader { visible: G.tab === "regions" || G.tab === "mesh" || G.tab === "pictures" || L.on; anchors.right: parent.right; width: 100; from: .1; to: 1; value: G.strength; say: "How clearly devices are drawn"; tip: say; onChanged: v => G.setStrength(v) }
                }
                Repeater {
                    model: K.things.length
                    Item {
                        id: row
                        required property int index
                        property var thing: K.things[index] || thing
                        width: all.width; height: Math.max(52, words.height + 14)
                        activeFocusOnTab: true
                        function choose(more) { G.setTab("layout"); K.select([thing.id], more ? "toggle" : "only") }
                        Keys.forwardTo: root.picture; Keys.onReturnPressed: choose(false); Keys.onSpacePressed: choose(true)
                        Accessible.role: Accessible.ListItem; Accessible.name: "In the list: " + thing.says; Accessible.focusable: true; Accessible.selected: thing.chosen; Accessible.onPressAction: choose(false)
                        Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 9; color: row.thing.chosen ? "#26ffdf9e" : over.hovered ? "#14ffffff" : "transparent"; border.width: row.activeFocus ? 2 : row.thing.chosen ? 1 : 0; border.color: row.activeFocus ? T.lamp : "#8cffdf9e" }
                        HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                        TapHandler { acceptedModifiers: Qt.KeyboardModifierMask; onTapped: { row.forceActiveFocus(Qt.MouseFocusReason); row.choose((point.modifiers & (Qt.ShiftModifier | Qt.ControlModifier)) !== 0) } }
                        Rectangle { x: 8; anchors.verticalCenter: parent.verticalCenter; width: 52; height: 36; radius: 6; color: "#07080a"; border.width: 1; border.color: "#24ffffff"; clip: true   // as it is lit now
                            Portrait { anchors.fill: parent; number: row.thing.number || 0; aside: 6; glow: row.thing.on ? .5 : 0; most: .5
                                lying: { const now = Y.now, how = row.thing.line.length ? Y.lying(row.thing.id) : {}; return how.thing ? how : null } } }
                        Column { id: words; x: 70; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 70 - 38
                            Txt { width: parent.width; text: row.thing.name; size: 15; strong: true; wrapMode: Text.Wrap; opacity: row.thing.on ? 1 : .55 }
                            Txt { width: parent.width; size: 13; color: row.thing.placed ? T.muted : T.lamp; text: !row.thing.placed ? "New: place me" : row.thing.way === "screen" ? "Behind a monitor" : row.thing.way === "place" ? "At a ready-made place" : row.thing.where } }
                        Solo { kind: "device"; which: row.thing.id; what: row.thing.name; offered: G.tab !== "layout" && (over.hovered || row.activeFocus) }
                        Eye { visible: G.tab === "regions" || G.tab === "mesh"; readonly property string id: row.thing.id; what: row.thing.name; seen: G.hidden.indexOf(id) < 0; onClicked: G.toggle(id) }
                        Btn { visible: G.tab === "layout"; anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter; width: 30; height: 30; flat: true; iconSize: 17; sign: "power"; opacity: row.thing.on ? 1 : .5
                            hint: "Turn " + row.thing.name + (row.thing.on ? " off" : " on"); onClicked: { K.select([row.thing.id], "only"); K.setOn(!row.thing.on) } }
                    }
                }
                Item { width: 1; height: 8 }
                Txt { visible: K.groups.length > 0; x: 8; text: "Groups"; size: 14; color: T.muted; height: 22 }
                Repeater {
                    model: K.groups
                    Item {
                        id: group
                        required property var modelData
                        width: all.width; height: 38
                        Btn { x: 2; width: parent.width - 44; height: 34; size: 14; text: group.modelData.name; hint: "Choose this group"; checked: group.modelData.on; onClicked: K.select(group.modelData.ids, "only") }
                        Btn { anchors.right: parent.right; anchors.rightMargin: 6; y: 2; width: 30; height: 30; flat: true; sign: "trash-2"; iconSize: 16; hint: "Delete the group " + group.modelData.name; onClicked: K.deleteGroup(group.modelData.name) }
                    }
                }
                Txt { width: parent.width; leftPadding: 8; topPadding: 6; size: 13; color: T.muted; wrapMode: Text.WordWrap; visible: K.things.length > 1; text: "Shift adds more to the choice. Several can be saved as a group." }
            }
            Column {
                id: parts
                y: root.zoned ? 0 : devices.height + 14; width: parent.width; spacing: 4
                Item { width: parent.width; height: 34
                    Txt { x: 8; height: 34; size: 14; color: T.muted; text: "Regions" + (G.list.length ? " (" + G.list.length + ")" : "") }
                    Btn { anchors.right: parent.right; anchors.rightMargin: 6; width: 30; height: 30; flat: true; iconSize: 17; sign: "plus"; hint: "Add a region"; onClicked: G.add() } }
                Zones { keys: root.keys }
                Txt { visible: !G.list.length; x: 8; width: parent.width - 12; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "A region is a part of the desk with an effect of its own." }
                Part { sign: "layout-grid"; text: "Mesh of " + G.mesh.text; more: G.mesh.says; eye: true; seen: G.mesh.shown; what: "the mesh"; hint: "How close its nodes are, and the resolution of the effects"; onPicked: G.setTab("mesh"); onLooked: { G.toggle("mesh"); if (G.tab === "layout") G.setTab("regions") } }
            }
        }
    }
}

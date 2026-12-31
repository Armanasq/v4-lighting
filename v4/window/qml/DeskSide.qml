import QtQuick
// The numbers and the light of what is chosen in the room. With nothing chosen, the room itself.
Item {
    id: root
    readonly property var one: K.one
    readonly property bool some: one.count > 0
    readonly property bool single: one.count === 1
    readonly property bool edged: single && (!!(one.ends || {}).edge || one.kind === "strip" && Y.now.way === "place")   // a strip along an edge or at a ready-made place
    component Head: Txt { size: 14; color: T.muted; height: 24; verticalAlignment: Text.AlignBottom; Accessible.role: Accessible.Heading; Accessible.name: text }
    Scroll {
        id: area
        anchors.fill: parent; contentHeight: (root.some ? chosen : space).height + 8
        Column {
            id: chosen
            visible: root.some; width: area.width - 8; spacing: 9
            Item {
                width: parent.width; height: title.height + 20
                Name { id: title; visible: root.single; device: root.one; size: 19; wraps: true; width: parent.width - 36; height: Math.max(26, implicitHeight) }
                Txt { visible: !root.single; text: root.one.title || ""; size: 19; strong: true; width: parent.width - 36; height: 26 }
                Txt { y: title.height + 1; height: 18; size: 14; width: parent.width; color: root.one.state === "Lit" || root.one.state === "Connecting" || !root.single ? T.muted : T.warn; text: root.single ? [root.one.type, root.one.state].filter(v => v).join("  ·  ") : "Changes go to all of them" }
                Btn { anchors.right: parent.right; width: 30; height: 30; flat: true; sign: "x"; iconSize: 17; hint: "Choose nothing"; onClicked: K.select([], "only") }
            }
            Column {
                visible: root.some && !root.one.placed; width: parent.width; spacing: 8
                Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; text: root.single ? "New here, so its place is only a guess. Drag it to where it stands." : "Some are new, so their places are only a guess. Drag them to where they stand." }
                Btn { width: parent.width; primary: true; sign: "check"; text: root.single ? "It is right there" : "They are right there"; onClicked: K.keep() }
            }
            Row { spacing: 8
                Btn { visible: root.single; text: "Test"; size: 14; sign: "eye"; hint: "Blink white for 5 seconds"; onClicked: K.identify(root.one.id) }
                Btn { text: root.one.on ? "On" : "Off"; size: 14; sign: "power"; checked: root.one.on === true; hint: "In this arrangement"; onClicked: K.setOn(!root.one.on) }
                Btn { visible: root.single; text: "Effects"; size: 14; hint: "Open the page of this device"; onClicked: D.open(root.one.id) }
            }
            Row {
                spacing: 8
                Icon { name: "sun"; ink: T.muted; size: 17; anchors.verticalCenter: parent.verticalCenter }
                Fader { width: 168; from: 0; to: 100; stepSize: 1; value: root.one.brightness || 0; say: "Brightness of the choice"; onChanged: (v, drag) => K.setBrightness(v, drag) }
                Txt { width: 44; height: 28; strong: true; horizontalAlignment: Text.AlignRight; text: (root.one.brightness || 0) + " %" }
            }
            Segment { size: 13; pad: 7; value: root.one.mode || ""; onPicked: n => K.setMode(n)
                options: [{name: "flow", label: "With the desk"}].concat(root.one.main && root.single ? [] : [{name: "mirror", label: "Mirrors"}], [{name: "own", label: "On its own"}]) }
            Choice { width: parent.width; say: "Profile of the choice"; value: root.one.profile || ""; options: { const all = D.profiles; return all.map(p => p.name) } onPicked: n => K.setProfile(n) }
            Row { spacing: 10
                Swatch { color: root.one.color || "white"; say: "One color for the choice"; onPicked: (c, drag) => K.setColor(c, drag) }
                Txt { height: 30; size: 14; color: T.muted; text: "One color over it" } }
            Own { visible: root.single && (device.ownEffects || []).length > 0; width: parent.width; device: root.one }
            StripStart { visible: root.single && root.one.kind === "strip"; width: parent.width }
            StripWay { visible: root.single && root.one.kind === "strip" && Y.now.way === ""; width: parent.width }
            Loader { active: Y.now.way === "segments"; visible: active; width: parent.width; sourceComponent: StripParts {} }
            Head { text: "Place" }
            Txt { visible: root.edged; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: (Y.now.way === "place" ? "It lies at a ready-made place." : "It lies along the edge.") + " Pull it away from there to lay it freely." }
            Field { visible: !root.edged; width: parent.width; label: "To the right"; value: (root.one.texts || {}).x || ""; unit: K.unit; onEntered: t => K.setNumber("x", t) }
            Field { visible: !root.edged; width: parent.width; label: "Toward you"; value: (root.one.texts || {}).y || ""; unit: K.unit; onEntered: t => K.setNumber("y", t) }
            Row { visible: !root.edged; spacing: 6
                Field { width: 172; label: "Turned"; value: (root.one.texts || {}).angle || ""; unit: "°"; onEntered: t => K.setNumber("angle", t) }
                Btn { width: 34; height: 34; sign: "rotate-ccw"; hint: "Turn left by 90 degrees"; onClicked: K.turn(-90) }
                Btn { width: 34; height: 34; sign: "rotate-cw"; hint: "Turn right by 90 degrees"; onClicked: K.turn(90) }
            }
            Row { spacing: 8
                Btn { height: 32; size: 14; text: "On top"; hint: "Lies on the others"; onClicked: K.stack(true) }
                Btn { height: 32; size: 14; text: "Below"; hint: "Lies under the others"; onClicked: K.stack(false) }
            }
            Column {
                visible: root.single && root.one.kind !== "strip"; width: parent.width; spacing: 9
                Head { text: "Size" }
                Field { width: parent.width; label: "Width"; say: "Width of the device"; value: (root.one.texts || {}).wide || ""; unit: K.unit; onEntered: t => K.setNumber("wide", t) }
                Field { width: parent.width; label: "Depth"; say: "Depth of the device"; value: (root.one.texts || {}).deep || ""; unit: K.unit; onEntered: t => K.setNumber("deep", t) }
                Field { width: parent.width; label: "Height"; say: "Height of the device"; value: (root.one.texts || {}).tall || ""; unit: K.unit; onEntered: t => K.setNumber("tall", t) }
                Btn { height: 32; size: 14; sign: "undo-2"; iconSize: 16; text: "Standard size"; hint: "The size this model usually has"; enabled: root.one.sized === true; onClicked: K.standardSize() }
            }
            Column {
                visible: root.single && root.one.strip === true; width: parent.width; spacing: 9
                Head { text: "Strip" }
                Field { width: parent.width; label: "Length"; value: (root.one.texts || {}).length || ""; unit: K.unit; onEntered: t => K.setNumber("length", t) }
                Field { visible: root.one.lamp === true; width: parent.width; label: "LEDs per metre"; labelWidth: 112; value: (root.one.texts || {}).density || ""; onEntered: t => K.setNumber("density", t) }
                Field { visible: root.one.lamp === true; width: parent.width; label: "Between chips"; labelWidth: 112; say: "Distance between chips"; value: (root.one.texts || {}).spacing || ""; unit: K.unit; onEntered: t => K.setNumber("spacing", t) }
                Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: root.one.pieces || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Row { visible: typeof root.one.near === "boolean"; spacing: 10
                    Toggle { checked: root.one.near === true; say: "Use its own effects when they come near"; onToggled: K.setNear(checked); y: 8 }
                    Txt { width: 200; height: 40; wrapMode: Text.WordWrap; maximumLineCount: 2; size: 14; text: "Its own effects: smoother, but they run along the strip" }
                }
            }
            Column {
                visible: root.one.count > 1 && root.one.group === ""; width: parent.width; spacing: 9
                Head { text: "Group" }
                Row { spacing: 6
                    Field { id: name; width: 172; label: "Name"; labelWidth: 52; say: "Name of the group"; onEntered: t => typed = t; property string typed: "" }
                    Btn { height: 34; size: 14; text: "Save"; hint: "Save the choice as a group"; onClicked: { K.saveGroup(name.typed); name.typed = "" } }
                }
            }
        }
        Column {
            id: space
            visible: !root.some; width: area.width - 8; spacing: 9
            Txt { text: "Arrangement"; size: 19; strong: true; height: 26 }
            Choice { visible: !renaming.visible; width: parent.width; say: "Arrangement"; value: K.arrangement; options: K.arrangements; onPicked: n => K.choose(n) }
            Field { id: renaming; visible: false; width: parent.width; say: "Name of the arrangement"; value: K.arrangement; onEntered: t => K.rename(t)
                shuts: true; onShut: { visible = false; rename.forceActiveFocus(Qt.TabFocusReason) } }
            Row { spacing: 8
                Btn { height: 32; size: 14; sign: "copy"; iconSize: 16; text: "Copy"; hint: "A new arrangement like this one"; onClicked: K.copyArrangement() }
                Btn { id: rename; height: 32; size: 14; sign: renaming.visible ? "check" : "pencil"; iconSize: 16; text: renaming.visible ? "Done" : "Rename"; onClicked: { renaming.visible = !renaming.visible; if (renaming.visible) renaming.take() } }
                Btn { height: 32; width: 32; sign: "trash-2"; iconSize: 16; hint: "Delete this arrangement"; enabled: K.arrangements.length > 1; onClicked: K.deleteArrangement() }
            }
            Head { text: "Desk" }
            Field { width: parent.width; label: "Width"; say: "Width of the desk"; value: K.space.texts.width; unit: K.unit; onEntered: t => K.setNumber("width", t) }
            Field { width: parent.width; label: "Depth"; say: "Depth of the desk"; value: K.space.texts.depth; unit: K.unit; onEntered: t => K.setNumber("depth", t) }
            Btn { height: 32; size: 14; sign: "undo-2"; iconSize: 16; text: "Standard size"; hint: "160 x 80 cm, usual for office work"; onClicked: K.standardDesk() }
            Row { topPadding: 8; spacing: 12
                Toggle { id: walls; checked: K.space.room; enabled: !K.space.room || !K.space.along; opacity: enabled ? 1 : .5; say: "Lights in the room"; anchors.verticalCenter: undefined; y: 5; onToggled: { K.setRoom(checked); checked = Qt.binding(() => K.space.room) } }
                Txt { height: 34; text: "Lights in the room"; strong: true }
            }
            Txt { visible: !K.space.room; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "Turn this on to place lamps and strips along the walls too." }
            Txt { visible: K.space.room && K.space.along !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "It stays on, as " + K.space.along + (K.space.along.indexOf(" and ") < 0 ? " lies" : " lie") + " along the walls."; Accessible.role: Accessible.StaticText; Accessible.name: text }
            Column {
                visible: K.space.room; width: parent.width; spacing: 9
                Txt { width: parent.width; size: 14; color: T.muted; wrapMode: Text.WordWrap; text: "From the desk to the wall. Room: " + K.space.size }
                Repeater {
                    model: [["left", "On the left", "left wall"], ["back", "Behind it", "wall behind it"], ["right", "On the right", "right wall"], ["front", "Behind you", "wall behind you"]]
                    Item {
                        id: wall
                        required property var modelData
                        readonly property string says: "From the desk to the " + modelData[2]
                        width: parent.width; height: K.space.from ? 24 : 34
                        Field { visible: !K.space.from; width: parent.width; label: wall.modelData[1]; say: wall.says; value: K.space.texts[wall.modelData[0]]; unit: K.unit; onEntered: t => K.setNumber(wall.modelData[0], t) }
                        Txt { visible: K.space.from !== ""; width: 96; height: 24; size: 14; color: T.muted; text: wall.modelData[1] }
                        Txt { visible: K.space.from !== ""; x: 96; height: 24; size: 15; text: K.space.texts[wall.modelData[0]] + " " + K.unit; Accessible.role: Accessible.StaticText; Accessible.name: wall.says + ", " + text }
                    }
                }
                Txt { visible: K.space.from !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "The walls are those of " + K.space.from + ", in which this desk stands."; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Btn { visible: K.space.from !== ""; height: 32; size: 14; sign: "house"; iconSize: 16; text: "Change the walls in Room"; onClicked: window.go("room") }
            }
            Head { text: "Measuring" }
            Row { spacing: 12
                Segment { size: 14; value: K.unit; options: [{name: "cm", label: "cm"}, {name: "mm", label: "mm"}, {name: "in", label: "inch"}]; onPicked: n => K.setUnit(n) }
                Btn { text: "Snap"; size: 14; checked: K.snap; hint: "Pull devices to edges and middles while they are dragged, and turn them in steps of 15°"; onClicked: K.setSnap(!K.snap) }
            }
        }
    }
}

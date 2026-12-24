import QtQuick
// The numbers and the light of what is chosen in the room. With nothing chosen, the room itself.
Item {
    id: root
    readonly property var one: R.one
    readonly property bool some: one.count > 0
    readonly property bool single: one.count === 1
    component Head: Txt { size: 14; color: T.muted; height: 24; verticalAlignment: Text.AlignBottom }
    Scroll {
        id: area
        anchors.fill: parent; contentHeight: (root.some ? chosen : space).height + 8
        Column {
            id: chosen
            visible: root.some; width: area.width - 8; spacing: 9
            Item {
                width: parent.width; height: 46
                Name { visible: root.single; device: root.one; size: 19; width: parent.width - 36; height: 26 }
                Txt { visible: !root.single; text: root.one.title || ""; size: 19; strong: true; width: parent.width - 36; height: 26 }
                Txt { y: 27; height: 18; size: 14; width: parent.width; color: root.one.state === "Lit" || root.one.state === "Connecting" || !root.single ? T.muted : T.warn; text: root.single ? [root.one.type, root.one.state].filter(v => v).join("  ·  ") : "Changes go to all of them" }
                Btn { anchors.right: parent.right; width: 30; height: 30; flat: true; sign: "x"; iconSize: 17; hint: "Choose nothing"; onClicked: R.select([], "only") }
            }
            Column {
                visible: root.some && !root.one.placed; width: parent.width; spacing: 8
                Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; text: root.single ? "New here, so its place is only a guess. Drag it to where it stands." : "Some are new, so their places are only a guess. Drag them to where they stand." }
                Btn { width: parent.width; primary: true; sign: "check"; text: root.single ? "It is right there" : "They are right there"; onClicked: R.keep() }
            }
            Row { spacing: 8
                Btn { visible: root.single; text: "Test"; size: 14; sign: "eye"; hint: "Blink white for 5 seconds"; onClicked: R.identify(root.one.id) }
                Btn { text: root.one.on ? "On" : "Off"; size: 14; sign: "power"; checked: root.one.on === true; hint: "In this arrangement"; onClicked: R.setOn(!root.one.on) }
                Btn { visible: root.single; text: "Effects"; size: 14; hint: "Open the page of this device"; onClicked: D.open(root.one.id) }
            }
            Own { visible: root.single && (device.ownEffects || []).length > 0; width: parent.width; device: root.one }
            Head { text: "Light" }
            Row {
                spacing: 8
                Icon { name: "sun"; ink: T.muted; size: 17; anchors.verticalCenter: parent.verticalCenter }
                Fader { width: 168; from: 0; to: 100; stepSize: 1; value: root.one.brightness || 0; say: "Brightness of the choice"; onChanged: (v, drag) => R.setBrightness(v, drag) }
                Txt { width: 44; height: 28; strong: true; horizontalAlignment: Text.AlignRight; text: (root.one.brightness || 0) + " %" }
            }
            Segment { size: 13; pad: 7; value: root.one.mode || ""; onPicked: n => R.setMode(n)
                options: [{name: "flow", label: "Together"}].concat(root.one.main && root.single ? [] : [{name: "mirror", label: "Mirrors"}], [{name: "own", label: "On its own"}]) }
            Choice { width: parent.width; say: "Profile of the choice"; value: root.one.profile || ""; options: D.profiles.map(p => p.name); onPicked: n => R.setProfile(n) }
            Row { spacing: 10
                Swatch { color: root.one.color || "white"; say: "One color for the choice"; onPicked: (c, drag) => R.setColor(c, drag) }
                Txt { height: 30; size: 14; color: T.muted; text: "One color over it" } }
            Head { text: "Place" }
            Field { width: parent.width; label: "To the right"; value: (root.one.texts || {}).x || ""; unit: R.unit; onEntered: t => R.setNumber("x", t) }
            Field { width: parent.width; label: "Toward you"; value: (root.one.texts || {}).y || ""; unit: R.unit; onEntered: t => R.setNumber("y", t) }
            Row { spacing: 6
                Field { width: 172; label: "Turned"; value: (root.one.texts || {}).angle || ""; unit: "°"; onEntered: t => R.setNumber("angle", t) }
                Btn { width: 34; height: 34; sign: "rotate-ccw"; hint: "Turn left by 90 degrees"; onClicked: R.turn(-90) }
                Btn { width: 34; height: 34; sign: "rotate-cw"; hint: "Turn right by 90 degrees"; onClicked: R.turn(90) }
            }
            Row { spacing: 8
                Btn { height: 32; size: 14; text: "On top"; hint: "Lies on the others"; onClicked: R.stack(true) }
                Btn { height: 32; size: 14; text: "Below"; hint: "Lies under the others"; onClicked: R.stack(false) }
            }
            Column {
                visible: root.single && root.one.strip === true; width: parent.width; spacing: 9
                Head { text: "Strip" }
                Field { width: parent.width; label: "Length"; value: (root.one.texts || {}).length || ""; unit: R.unit; onEntered: t => R.setNumber("length", t) }
                Field { visible: root.one.lamp === true; width: parent.width; label: "LEDs per metre"; labelWidth: 112; value: (root.one.texts || {}).density || ""; onEntered: t => R.setNumber("density", t) }
                Field { visible: root.one.lamp === true; width: parent.width; label: "Between chips"; labelWidth: 112; say: "Distance between chips"; value: (root.one.texts || {}).spacing || ""; unit: R.unit; onEntered: t => R.setNumber("spacing", t) }
                Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: root.one.pieces || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Row { visible: typeof root.one.near === "boolean"; spacing: 10
                    Toggle { checked: root.one.near === true; say: "Use its own effects when they come near"; onToggled: R.setNear(checked); y: 8 }
                    Txt { width: 200; height: 40; wrapMode: Text.WordWrap; maximumLineCount: 2; size: 14; text: "Its own effects when they come near, which are smoother" }
                }
                Flow { width: parent.width; spacing: 8
                    Btn { height: 32; size: 14; text: "Under its edge"; hint: "Below the desk, 3 cm from its edge"; onClicked: R.along("under") }
                    Btn { height: 32; size: 14; text: "Around the desk"; hint: "Outside its edge, from the back"; onClicked: R.along("desk") }
                    Btn { visible: R.space.room; height: 32; size: 14; text: "Along the walls"; hint: "From the wall behind the desk"; onClicked: R.along("room") }
                }
                Repeater {
                    model: root.single ? (root.one.bends || []).length : 0
                    Row {
                        id: corner
                        required property int index
                        readonly property var bend: (root.one.bends || [])[index] || {at: "", right: true}
                        spacing: 6
                        Field { width: 172; label: "Corner " + (index + 1) + " at"; labelWidth: 78; value: corner.bend.at; unit: R.unit; onEntered: t => R.setCorner(corner.index, t) }
                        Btn { width: 34; height: 34; sign: corner.bend.right ? "rotate-cw" : "rotate-ccw"; hint: "Corner " + (corner.index + 1) + " turns " + (corner.bend.right ? "right" : "left"); onClicked: R.flipCorner(corner.index) }
                        Btn { width: 34; height: 34; flat: true; sign: "trash-2"; iconSize: 16; hint: "Remove corner " + (corner.index + 1); onClicked: R.removeCorner(corner.index) }
                    }
                }
                Btn { height: 32; size: 14; sign: "plus"; iconSize: 16; text: "Add a corner"; hint: "Then drag it in the picture"; onClicked: R.addCorner() }
            }
            Column {
                visible: root.one.count > 1 && root.one.group === ""; width: parent.width; spacing: 9
                Head { text: "Group" }
                Row { spacing: 6
                    Field { id: name; width: 172; label: "Name"; labelWidth: 52; say: "Name of the group"; onEntered: t => typed = t; property string typed: "" }
                    Btn { height: 34; size: 14; text: "Save"; hint: "Save the choice as a group"; onClicked: { R.saveGroup(name.typed); name.typed = "" } }
                }
            }
        }
        Column {
            id: space
            visible: !root.some; width: area.width - 8; spacing: 9
            Txt { text: "Arrangement"; size: 19; strong: true; height: 26 }
            Choice { visible: !renaming.visible; width: parent.width; say: "Arrangement"; value: R.arrangement; options: R.arrangements; onPicked: n => R.choose(n) }
            Field { id: renaming; visible: false; width: parent.width; say: "Name of the arrangement"; value: R.arrangement; onEntered: t => R.rename(t) }
            Row { spacing: 8
                Btn { height: 32; size: 14; sign: "copy"; iconSize: 16; text: "Copy"; hint: "A new arrangement like this one"; onClicked: R.copyArrangement() }
                Btn { height: 32; size: 14; sign: renaming.visible ? "check" : "pencil"; iconSize: 16; text: renaming.visible ? "Done" : "Rename"; onClicked: renaming.visible = !renaming.visible }
                Btn { height: 32; width: 32; sign: "trash-2"; iconSize: 16; hint: "Delete this arrangement"; enabled: R.arrangements.length > 1; onClicked: R.deleteArrangement() }
            }
            Head { text: "Desk" }
            Field { width: parent.width; label: "Width"; say: "Width of the desk"; value: R.space.texts.width; unit: R.unit; onEntered: t => R.setNumber("width", t) }
            Field { width: parent.width; label: "Depth"; say: "Depth of the desk"; value: R.space.texts.depth; unit: R.unit; onEntered: t => R.setNumber("depth", t) }
            Row { topPadding: 8; spacing: 12
                Toggle { id: walls; checked: R.space.room; say: "Lights in the room"; onToggled: R.setRoom(checked); anchors.verticalCenter: undefined; y: 5 }
                Txt { height: 34; text: "Lights in the room"; strong: true }
            }
            Txt { visible: !R.space.room; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "Turn this on to place lamps and strips along the walls too." }
            Column {
                visible: R.space.room; width: parent.width; spacing: 9
                Txt { width: parent.width; size: 14; color: T.muted; height: 20; text: "From the desk to the wall. Room: " + R.space.size }
                Field { width: parent.width; label: "On the left"; say: "From the desk to the left wall"; value: R.space.texts.left; unit: R.unit; onEntered: t => R.setNumber("left", t) }
                Field { width: parent.width; label: "Behind it"; say: "From the desk to the wall behind it"; value: R.space.texts.back; unit: R.unit; onEntered: t => R.setNumber("back", t) }
                Field { width: parent.width; label: "On the right"; say: "From the desk to the right wall"; value: R.space.texts.right; unit: R.unit; onEntered: t => R.setNumber("right", t) }
                Field { width: parent.width; label: "Behind you"; say: "From the desk to the wall behind you"; value: R.space.texts.front; unit: R.unit; onEntered: t => R.setNumber("front", t) }
            }
            Head { text: "Measuring" }
            Row { spacing: 12
                Segment { size: 14; value: R.unit; options: [{name: "mm", label: "mm"}, {name: "in", label: "inch"}]; onPicked: n => R.setUnit(n) }
                Btn { text: "Snap"; size: 14; checked: R.snap; hint: "Pull devices to edges and middles while they are dragged"; onClicked: R.setSnap(!R.snap) }
            }
        }
    }
}

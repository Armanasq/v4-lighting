import QtQuick
// The numbers and the light of what is chosen in the room. With nothing chosen, the room itself.
Item {
    id: root
    readonly property var one: K.one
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
            Own { visible: root.single && (device.ownEffects || []).length > 0; width: parent.width; device: root.one }
            Head { text: "Light" }
            Row {
                spacing: 8
                Icon { name: "sun"; ink: T.muted; size: 17; anchors.verticalCenter: parent.verticalCenter }
                Fader { width: 168; from: 0; to: 100; stepSize: 1; value: root.one.brightness || 0; say: "Brightness of the choice"; onChanged: (v, drag) => K.setBrightness(v, drag) }
                Txt { width: 44; height: 28; strong: true; horizontalAlignment: Text.AlignRight; text: (root.one.brightness || 0) + " %" }
            }
            Segment { size: 13; pad: 7; value: root.one.mode || ""; onPicked: n => K.setMode(n)
                options: [{name: "flow", label: "Together"}].concat(root.one.main && root.single ? [] : [{name: "mirror", label: "Mirrors"}], [{name: "own", label: "On its own"}]) }
            Choice { width: parent.width; say: "Profile of the choice"; value: root.one.profile || ""; options: D.profiles.map(p => p.name); onPicked: n => K.setProfile(n) }
            Row { spacing: 10
                Swatch { color: root.one.color || "white"; say: "One color for the choice"; onPicked: (c, drag) => K.setColor(c, drag) }
                Txt { height: 30; size: 14; color: T.muted; text: "One color over it" } }
            Head { text: "Place" }
            Field { width: parent.width; label: "To the right"; value: (root.one.texts || {}).x || ""; unit: K.unit; onEntered: t => K.setNumber("x", t) }
            Field { width: parent.width; label: "Toward you"; value: (root.one.texts || {}).y || ""; unit: K.unit; onEntered: t => K.setNumber("y", t) }
            Row { spacing: 6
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
                    Txt { width: 200; height: 40; wrapMode: Text.WordWrap; maximumLineCount: 2; size: 14; text: "Its own effects when they come near, which are smoother" }
                }
                Flow { width: parent.width; spacing: 8
                    Btn { height: 32; size: 14; text: "Under its edge"; hint: "Below the desk, 3 cm from its edge"; onClicked: K.along("under") }
                    Btn { height: 32; size: 14; text: "Around the desk"; hint: "Outside its edge, from the back"; onClicked: K.along("desk") }
                    Btn { visible: K.space.room; height: 32; size: 14; text: "Along the walls"; hint: "From the wall behind the desk"; onClicked: K.along("room") }
                }
                Repeater {
                    model: root.single ? (root.one.bends || []).length : 0
                    Row {
                        id: corner
                        required property int index
                        readonly property var bend: (root.one.bends || [])[index] || {at: "", right: true}
                        spacing: 6
                        Field { width: 172; label: "Corner " + (index + 1) + " at"; labelWidth: 78; value: corner.bend.at; unit: K.unit; onEntered: t => K.setCorner(corner.index, t) }
                        Btn { width: 34; height: 34; sign: corner.bend.right ? "rotate-cw" : "rotate-ccw"; hint: "Corner " + (corner.index + 1) + " turns " + (corner.bend.right ? "right" : "left"); onClicked: K.flipCorner(corner.index) }
                        Btn { width: 34; height: 34; flat: true; sign: "trash-2"; iconSize: 16; hint: "Remove corner " + (corner.index + 1); onClicked: K.removeCorner(corner.index) }
                    }
                }
                Btn { height: 32; size: 14; sign: "plus"; iconSize: 16; text: "Add a corner"; hint: "Then drag it in the picture"; onClicked: K.addCorner() }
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
            Field { id: renaming; visible: false; width: parent.width; say: "Name of the arrangement"; value: K.arrangement; onEntered: t => K.rename(t) }
            Row { spacing: 8
                Btn { height: 32; size: 14; sign: "copy"; iconSize: 16; text: "Copy"; hint: "A new arrangement like this one"; onClicked: K.copyArrangement() }
                Btn { height: 32; size: 14; sign: renaming.visible ? "check" : "pencil"; iconSize: 16; text: renaming.visible ? "Done" : "Rename"; onClicked: renaming.visible = !renaming.visible }
                Btn { height: 32; width: 32; sign: "trash-2"; iconSize: 16; hint: "Delete this arrangement"; enabled: K.arrangements.length > 1; onClicked: K.deleteArrangement() }
            }
            Head { text: "Desk" }
            Field { width: parent.width; label: "Width"; say: "Width of the desk"; value: K.space.texts.width; unit: K.unit; onEntered: t => K.setNumber("width", t) }
            Field { width: parent.width; label: "Depth"; say: "Depth of the desk"; value: K.space.texts.depth; unit: K.unit; onEntered: t => K.setNumber("depth", t) }
            Btn { height: 32; size: 14; sign: "undo-2"; iconSize: 16; text: "Standard size"; hint: "160 x 80 cm, usual for office work"; onClicked: K.standardDesk() }
            Row { topPadding: 8; spacing: 12
                Toggle { id: walls; checked: K.space.room; say: "Lights in the room"; onToggled: K.setRoom(checked); anchors.verticalCenter: undefined; y: 5 }
                Txt { height: 34; text: "Lights in the room"; strong: true }
            }
            Txt { visible: !K.space.room; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "Turn this on to place lamps and strips along the walls too." }
            Column {
                visible: K.space.room; width: parent.width; spacing: 9
                Txt { width: parent.width; size: 14; color: T.muted; height: 20; text: "From the desk to the wall. Room: " + K.space.size }
                Field { width: parent.width; label: "On the left"; say: "From the desk to the left wall"; value: K.space.texts.left; unit: K.unit; onEntered: t => K.setNumber("left", t) }
                Field { width: parent.width; label: "Behind it"; say: "From the desk to the wall behind it"; value: K.space.texts.back; unit: K.unit; onEntered: t => K.setNumber("back", t) }
                Field { width: parent.width; label: "On the right"; say: "From the desk to the right wall"; value: K.space.texts.right; unit: K.unit; onEntered: t => K.setNumber("right", t) }
                Field { width: parent.width; label: "Behind you"; say: "From the desk to the wall behind you"; value: K.space.texts.front; unit: K.unit; onEntered: t => K.setNumber("front", t) }
            }
            Head { text: "Measuring" }
            Row { spacing: 12
                Segment { size: 14; value: K.unit; options: [{name: "cm", label: "cm"}, {name: "mm", label: "mm"}, {name: "in", label: "inch"}]; onPicked: n => K.setUnit(n) }
                Btn { text: "Snap"; size: 14; checked: K.snap; hint: "Pull devices to edges and middles while they are dragged"; onClicked: K.setSnap(!K.snap) }
            }
        }
    }
}

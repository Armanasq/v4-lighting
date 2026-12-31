import QtQuick
// The numbers of what is chosen in the room, and with nothing chosen those of the room.
Item {
    id: root
    property var page
    readonly property var one: R.one
    readonly property bool some: !!one.id
    readonly property var texts: one.texts || {}
    component Head: Txt { size: 14; color: T.muted; height: 24; verticalAlignment: Text.AlignBottom; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Number_: Field { property string key; width: parent.width; labelWidth: 112; value: root.texts[key] || ""; unit: K.unit; onEntered: t => R.setNumber(key, t) }
    Scroll {
        id: area
        anchors.fill: parent; contentHeight: (root.some ? chosen : space).height + 8
        Column {
            id: chosen
            visible: root.some; width: area.width - 8; spacing: 9
            Item {
                width: parent.width; height: 34
                Field { width: parent.width - 38; say: "Name"; value: root.one.name || ""; onEntered: t => R.rename(root.one.id, t) }
                Btn { anchors.right: parent.right; width: 30; height: 30; flat: true; sign: "x"; iconSize: 17; hint: "Choose nothing"; onClicked: R.select("") }
            }
            Row { spacing: 8
                Btn { height: 32; size: 14; sign: "copy"; iconSize: 16; text: "Copy"; onClicked: R.copy() }
                Btn { height: 32; size: 14; sign: "trash-2"; iconSize: 16; text: "Remove"; onClicked: R.remove() }
                Btn { visible: root.one.kind === "desk"; height: 32; size: 14; text: "Open"; hint: "Arrange what is on the desk"; onClicked: window.go("desk") }
            }
            Head { text: "Size" }
            Number_ { visible: !root.one.fixed; label: "Width"; say: "Width of it"; key: "wide" }
            Number_ { visible: !root.one.fixed; label: "Depth"; say: "Depth of it"; key: "deep" }
            Number_ { visible: !root.one.fixed; label: "Height"; say: "Height of it"; key: "tall" }
            Number_ { visible: root.one.fixed === true; label: "Length"; say: "Length of it"; key: "length" }
            Repeater {
                model: (root.one.details || []).length
                Field { required property int index; readonly property var part: (root.one.details || [])[index] || {label: "", text: "", key: ""}
                    width: chosen.width; labelWidth: 176; label: part.label; value: part.text; unit: K.unit; onEntered: t => R.setNumber(part.key, t) }
            }
            Btn { height: 32; size: 14; sign: "undo-2"; iconSize: 16; text: "Standard size"; hint: root.one.source || ""; enabled: root.one.usual === false; onClicked: R.standardSize() }
            Txt { width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: root.one.source || "" }
            Head { text: "Place, from the middle of the room" }
            Number_ { label: "To the right"; key: "x" }
            Number_ { label: "Toward you"; key: "y" }
            Number_ { label: "Above the floor"; key: "z" }
            Row { visible: !root.one.wall; spacing: 4
                Field { width: 176; labelWidth: 112; label: "Turned"; value: root.texts.angle || ""; unit: "°"; onEntered: t => R.setNumber("angle", t) }
                Btn { width: 34; height: 34; sign: "rotate-ccw"; hint: "Turn left by 90 degrees"; onClicked: R.turn(-90) }
                Btn { width: 34; height: 34; sign: "rotate-cw"; hint: "Turn right by 90 degrees"; onClicked: R.turn(90) }
            }
            Column {
                visible: root.one.lamp === true; width: parent.width; spacing: 9
                Head { text: "Its light" }
                Choice { width: parent.width; say: "Its light"; value: root.one.device || ""; options: R.lights; onPicked: n => R.setLight(n) }
                Txt { width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "Say which of your lights this is, and it shines here in its colors." }
            }
            Row { spacing: 10; topPadding: 6
                Swatch { color: root.one.color || "white"; say: "Color of it"; onPicked: (c, drag) => R.setColor(c, drag) }
                Txt { height: 30; size: 14; color: T.muted; text: "Its own color" } }
        }
        Column {
            id: space
            visible: !root.some; width: area.width - 8; spacing: 9
            Txt { text: "Your room"; size: 19; strong: true; height: 26 }
            Txt { visible: !R.space.saved; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "This is a room of usual size with your desk in it. Type yours, or drag things in, and it is saved." }
            Txt { size: 14; color: T.muted; height: 20; text: "Width, depth and height in " + K.unit }
            Row { spacing: 6
                Repeater { model: [["width", "Width of the room"], ["depth", "Depth of the room"], ["height", "Height of the room"]]
                    Field { required property var modelData; width: (space.width - 54) / 3; say: modelData[1] + " in " + K.unit; value: R.space.texts[modelData[0]]; onEntered: t => R.setNumber(modelData[0], t) } }
                Btn { width: 34; height: 34; flat: true; sign: "undo-2"; iconSize: 17; hint: "Standard size: a usual room"; onClicked: R.standardRoom() }
            }
            Head { visible: strips.count > 0; text: "Your strips" }
            Flow { visible: strips.count > 0; width: parent.width; spacing: 8
                Repeater {
                    id: strips
                    model: { const all = K.things; return all.filter(t => t.kind === "strip").map(t => t.id) }
                    Btn { required property string modelData; readonly property var thing: K.things.find(t => t.id === modelData) || ({name: ""}); height: 32; size: 14; text: thing.name; checked: K.ids.length === 1 && K.ids[0] === modelData; hint: "Where this strip runs"
                        onClicked: K.select(checked ? [] : [modelData], "only") }
                }
            }
            Loader { active: K.ids.length === 1 && K.one.kind === "strip"; visible: active; width: parent.width; sourceComponent: StripStart {} }
            Head { text: "Paint" }
            Row { spacing: 10; topPadding: 0
                Swatch { color: R.space.walls; say: "Color of the walls"; onPicked: (c, drag) => R.paint("walls", c, drag) }
                Txt { height: 30; width: 80; size: 14; color: T.muted; text: "Wall paint" }
                Swatch { color: R.space.floor; say: "Color of the floor"; onPicked: (c, drag) => R.paint("floor", c, drag) }
                Txt { height: 30; size: 14; color: T.muted; text: "Floor color" } }
            Head { text: "Color a wall with your lights" }
            Grid { columns: 2; columnSpacing: 8; rowSpacing: 8
                Repeater {
                    model: R.wishes.faces.length
                    Row {
                        id: wish
                        required property int index
                        readonly property var one: R.wishes.faces[index]
                        spacing: 7; width: (space.width - 8) / 2
                        Swatch { color: wish.one.wanted || "#26282e"; removable: wish.one.wanted !== ""; say: "Light on: " + wish.one.label + (wish.one.wanted ? "" : ", none"); onSettled: c => R.wishFor(wish.one.face, c); onRemoved: R.wishFor(wish.one.face, "") }
                        Txt { width: 62; height: 30; size: 14; color: wish.one.wanted ? T.text : T.muted; text: wish.one.label }
                        Rectangle { visible: wish.one.reached !== ""; y: 5; width: 20; height: 20; radius: 5; color: wish.one.reached || "black"; border.width: 1; border.color: "#66ffffff"
                            Accessible.role: Accessible.StaticText; Accessible.name: wish.one.label + " gets " + wish.one.reached }
                    }
                }
            }
            Txt { width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: R.wishes.text || "Choose a color, and all your lights are set to bring the wall as near to it as they can. That becomes a profile of its own." }
            Head { text: "Measuring" }
            Row { spacing: 12
                Segment { size: 14; value: K.unit; options: [{name: "cm", label: "cm"}, {name: "mm", label: "mm"}, {name: "in", label: "inch"}]; onPicked: n => K.setUnit(n) }
                Btn { text: "Snap"; size: 14; checked: K.snap; hint: "Pull things to walls, edges and a grid of 5 cm while they are dragged"; onClicked: K.setSnap(!K.snap) }
            }
            Head { text: "Work light" }
            Row { spacing: 8
                Icon { name: "sun"; ink: T.muted; size: 17; anchors.verticalCenter: parent.verticalCenter }
                Fader { width: 176; from: 0; to: 100; stepSize: 1; value: Math.round(root.page.work * 100); say: "Work light in this picture"; onChanged: v => root.page.work = v / 100 }
                Txt { width: 44; height: 28; strong: true; horizontalAlignment: Text.AlignRight; text: Math.round(root.page.work * 100) + " %" }
            }
            Txt { width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "Only in this picture, to see what is dark. Your lights do not change. Everything else you see is what they give now." }
        }
    }
}

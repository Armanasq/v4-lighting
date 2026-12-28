import QtQuick
// The numbers of the chosen region, what lies in it, and the effect that shows only there.
Item {
    id: root
    property var regions: G          // or V, those of the room
    readonly property var one: regions.one
    readonly property bool tall: one.texts.z !== undefined
    component Head: Txt { size: 14; color: T.muted; height: 24; verticalAlignment: Text.AlignBottom; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Note: Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Scroll {
        anchors.fill: parent; contentHeight: all.height + 8
        Column {
            id: all
            width: root.width - 8; spacing: 9
            Item {
                width: parent.width; height: 34
                Swatch { y: 2; color: root.one.color || "white"; say: "Color of the region in this window"; onPicked: (c, drag) => root.regions.setColor(c, drag) }
                Field { x: 40; width: parent.width - 40 - 36; say: "Name of the region"; value: root.one.name; onEntered: t => root.regions.rename(t) }
                Btn { anchors.right: parent.right; y: 2; width: 30; height: 30; flat: true; sign: "x"; iconSize: 17; hint: "Choose no region"; onClicked: root.regions.choose("") }
            }
            Row { spacing: 8
                Choice { width: all.width - 88; height: 34; say: "Shape"; value: root.one.kind || ""; options: root.regions.shapes; onPicked: n => root.regions.setShape(n) }
                Btn { width: 36; height: 34; sign: "copy"; iconSize: 16; hint: "Copy this region"; onClicked: root.regions.copy() }
                Btn { width: 36; height: 34; sign: "trash-2"; iconSize: 16; hint: "Delete this region"; onClicked: root.regions.removeRegion(root.one.name) }
            }
            Head { text: "Place of its middle" }
            Field { width: parent.width; label: "To the right"; value: root.one.texts.x || ""; unit: K.unit; onEntered: t => root.regions.setNumber("x", t) }
            Field { width: parent.width; label: "Toward you"; value: root.one.texts.y || ""; unit: K.unit; onEntered: t => root.regions.setNumber("y", t) }
            Field { visible: root.tall; width: parent.width; labelWidth: 112; label: "Above the floor"; value: root.one.texts.z || ""; unit: K.unit; onEntered: t => root.regions.setNumber("z", t) }
            Head { text: "Size" }
            Field { width: parent.width; label: "Width"; say: "Width of the region"; value: root.one.texts.width || ""; unit: K.unit; onEntered: t => root.regions.setNumber("width", t) }
            Field { width: parent.width; label: "Depth"; say: "Depth of the region"; value: root.one.texts.depth || ""; unit: K.unit; onEntered: t => root.regions.setNumber("depth", t) }
            Field { visible: root.tall; width: parent.width; label: "Height"; say: "Height of the region"; value: root.one.texts.height || ""; unit: K.unit; onEntered: t => root.regions.setNumber("height", t) }
            Field { width: parent.width; label: "Turned"; value: root.one.texts.angle || ""; unit: "°"; onEntered: t => root.regions.setNumber("angle", t) }
            Column {
                visible: root.one.corner >= 0; width: parent.width; spacing: 9
                Head { text: "Corner " + (root.one.corner + 1) + " of " + root.one.corners }
                Field { width: parent.width; label: "To the right"; say: "Corner to the right"; value: root.one.texts.cornerx || ""; unit: K.unit; onEntered: t => root.regions.setNumber("cornerx", t) }
                Field { width: parent.width; label: "Toward you"; say: "Corner toward you"; value: root.one.texts.cornery || ""; unit: K.unit; onEntered: t => root.regions.setNumber("cornery", t) }
                Row { spacing: 8
                    Btn { height: 32; size: 14; sign: "plus"; iconSize: 15; text: "Add"; hint: "A new corner after this one"; onClicked: root.regions.addCorner(root.one.corner) }
                    Btn { height: 32; size: 14; sign: "trash-2"; iconSize: 15; text: "Remove"; hint: "Take this corner away"; enabled: root.one.corners > 3; onClicked: root.regions.remove() }
                }
            }
            Head { text: "Effect only here" }
            Choice { width: parent.width; say: "Effect only here"; value: root.one.effect || ""; readonly property var known: D.effects; options: known.map(e => e.label); onPicked: n => root.regions.putEffect(D.effects.find(e => e.label === n).name) }
            Note { text: root.one.layers.length ? "In the profile " + D.current + ":" : "The profile " + D.current + " goes on through it as before." }
            Repeater {
                model: root.one.layers.length
                Item {
                    id: row
                    required property int index
                    property var used: root.one.layers[index] || used
                    width: all.width; height: 36
                    Txt { width: parent.width - 90; height: 18; size: 14; strong: true; text: row.used.label + (row.used.on ? "" : " (off)") }
                    Txt { y: 18; width: parent.width - 90; height: 17; size: 13; color: T.muted; text: "Layer " + row.used.place + (row.used.alone ? "" : ", also elsewhere") }
                    Btn { anchors.right: parent.right; height: 32; size: 14; text: "Settings"; hint: "Open " + row.used.label + " in the Studio"; onClicked: { const id = row.used.id; window.go("studio"); S.choose(id) } }
                }
            }
            Head { text: root.one.lights || "" }
            Repeater {
                model: root.one.devices.length
                Item {
                    required property int index
                    property var known: root.one.devices[index] || known
                    width: all.width; height: 20
                    Accessible.role: Accessible.StaticText; Accessible.name: known.name + ": " + known.text
                    Txt { width: parent.width - 80; height: 20; size: 14; text: parent.known.name; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 12 }
                    Txt { anchors.right: parent.right; height: 20; size: 14; color: T.muted; text: parent.known.text }
                }
            }
            Repeater { model: root.one.out; Note { required property string modelData; text: modelData } }
        }
    }
}

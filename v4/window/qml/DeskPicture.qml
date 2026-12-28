import QtQuick
// The settings of the chosen picture on the desk, and the way to one.
Item {
    id: root
    readonly property var one: J.one
    readonly property bool some: one.id >= 0
    component Head: Txt { size: 14; color: T.muted; height: 24; verticalAlignment: Text.AlignBottom; Accessible.role: Accessible.Heading; Accessible.name: text }
    component Note: Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Scroll {
        anchors.fill: parent; contentHeight: all.height + 8
        Column {
            id: all
            width: root.width - 8; spacing: 9
            Txt { visible: !root.some; text: "No picture yet"; size: 21; strong: true }
            Note { visible: !root.some; text: "Each light shows the part of a picture that lies under it. A keyboard shows large shapes and colors well: a heart, a flag, a sunset. Fine lines and writing are lost." }
            Choice { visible: J.list.length > 1; width: parent.width; height: 34; say: "Picture"; value: root.one.name || ""; options: { const all = J.list; return all.slice().reverse().map(p => p.name) } onPicked: n => J.choose(J.list.find(p => p.name === n).id) }
            Txt { visible: J.list.length === 1; text: root.one.name || ""; size: 21; strong: true }
            Note { visible: text !== ""; text: root.one.note || ""; color: root.one.missing ? T.warn : T.muted }
            Btn { width: parent.width; height: 36; size: 14; sign: "image"; primary: !root.some || root.one.sample || root.one.missing; enabled: !J.busy; text: J.busy ? "Reading the picture" : root.some ? "Another picture" : "Choose a picture"
                hint: "PNG, JPEG, SVG or an animated GIF"; onClicked: window.choosePicture(root.some ? "other" : "new") }
            Column {
                visible: root.some; width: parent.width; spacing: 9
                Row { spacing: 8
                    Btn { height: 34; size: 14; sign: "plus"; iconSize: 15; enabled: !J.busy; text: "Add one"; hint: "Lay one more picture over this one"; onClicked: window.choosePicture("new") }
                    Btn { height: 34; size: 14; sign: "trash-2"; iconSize: 15; text: "Remove"; hint: "Take " + (root.one.name || "") + " off the desk"; onClicked: J.remove() }
                }
                Head { text: "Lies on" }
                Row { spacing: 8
                    Btn { visible: J.keyboard; height: 32; size: 14; text: "The keyboard"; hint: "As large as the keyboard and where it is"; onClicked: J.put("keyboard") }
                    Btn { height: 32; size: 14; text: "The whole desk"; hint: "As large as the desk"; onClicked: J.put("desk") }
                }
                Head { text: "In its frame" }
                Segment { value: root.one.fit || ""; options: J.fits; onPicked: n => J.set("fit", n) }
                Head { text: "Movement" }
                Choice { width: parent.width; height: 34; say: "Movement"; value: root.one.moveName || ""; options: J.moves; onPicked: n => J.set("move", n) }
                Field { visible: root.some && root.one.move !== "still"; width: parent.width; label: "One round"; value: root.some ? root.one.texts.seconds : ""; unit: "s"; onEntered: t => J.setNumber("seconds", t) }
                Item { width: parent.width; height: 50
                    Txt { text: "Brightness"; size: 14; color: T.muted; height: 22 }
                    Txt { anchors.right: parent.right; height: 22; size: 14; strong: true; text: Math.round((root.one.light || 0) * 100) + " %" }
                    Fader { y: 22; width: parent.width; from: 0; to: 2; value: root.some ? root.one.light : 1; say: "Brightness of the picture"; onChanged: (v, drag) => J.setLight(v, drag) } }
                Head { text: "Place of its middle" }
                Field { width: parent.width; label: "To the right"; value: root.some ? root.one.texts.x : ""; unit: K.unit; onEntered: t => J.setNumber("x", t) }
                Field { width: parent.width; label: "Toward you"; value: root.some ? root.one.texts.y : ""; unit: K.unit; onEntered: t => J.setNumber("y", t) }
                Head { text: "Size" }
                Field { width: parent.width; label: "Width"; say: "Width of the picture"; value: root.some ? root.one.texts.width : ""; unit: K.unit; onEntered: t => J.setNumber("width", t) }
                Field { width: parent.width; label: "Depth"; say: "Depth of the picture"; value: root.some ? root.one.texts.height : ""; unit: K.unit; onEntered: t => J.setNumber("height", t) }
                Field { width: parent.width; label: "Turned"; value: root.some ? root.one.texts.angle : ""; unit: "°"; onEntered: t => J.setNumber("angle", t) }
                Note { text: "What it covers, how strong it is and which lights show it are set in the Studio." }
                Btn { height: 32; size: 14; text: "Open the Studio"; hint: "Settings of this effect"; onClicked: { const id = root.one.id; window.go("studio"); S.choose(id) } }
            }
        }
    }
}

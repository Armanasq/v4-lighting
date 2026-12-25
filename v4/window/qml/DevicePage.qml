import QtQuick
Item {
    id: root
    readonly property var page: D.page
    readonly property bool many: page.lights > 1
    readonly property bool strip: page.kind === "Strip"   // it shows how it lies on the desk too
    property string tool: "arrow"
    property string shelf: "moving"
    readonly property real before: 292
    readonly property real after: 316
    readonly property real room: width - before - after           // for the device and the effects
    readonly property real mid: before + room / 2
    readonly property real below: Math.max(250, height * .37)    // height of the effects
    Connections { target: D; function onChanged() { if (D.page.role === "type") root.shelf = "keys"; else if (root.shelf === "keys") root.shelf = "moving" } }
    Rectangle { anchors.fill: parent; color: "#0a0b0e" }
    DeviceView {   // the light of the device reaches the whole window
        id: view
        number: Math.max(0, root.page.number); glow: 1.5
        mm: shape ? Math.min((root.room - 48) / shape.width, (root.height - 60 - 62 - 56 - root.below - 34) / shape.height, 2.4) : 1
        x: root.mid - width / 2; y: root.strip ? 134 : 126 + (root.height - 126 - 56 - root.below - 34 - height) / 2
        KeyArea {
            anchors.fill: parent; mm: view.mm; covered: root.page.whole ? [] : root.page.selection || []
            onPressed: (light, more, x, y) => { if (root.many) D.select([light], more ? "toggle" : "only"); D.press(light, x, y) }
        }
    }
    Loader { active: root.strip; x: root.before; y: 160; width: root.room; height: root.height - root.below - 56 - y - 6; sourceComponent: StripMap { which: root.page.id || ""; single: root.page.lights === 1; together: root.page.together === true } }
    MouseArea {   // a frame around keys selects them
        id: box
        property point from
        enabled: root.tool === "box" && root.many; visible: enabled; x: root.before; y: 122; width: root.room; height: root.height - root.below - 122 - 40; cursorShape: Qt.CrossCursor
        onPressed: e => { from = Qt.point(e.x, e.y); frame.x = e.x; frame.y = e.y; frame.width = frame.height = 0; frame.visible = true }
        onPositionChanged: e => { frame.x = Math.min(e.x, from.x); frame.y = Math.min(e.y, from.y); frame.width = Math.abs(e.x - from.x); frame.height = Math.abs(e.y - from.y) }
        onReleased: e => {
            frame.visible = false
            const a = mapToItem(view, frame.x, frame.y), w = frame.width, h = frame.height, mm = view.mm
            const hit = D.spotsOfPage.filter(k => { const x = (k.x + k.w / 2) * mm, y = (k.y + k.h / 2) * mm; return x > a.x && x < a.x + w && y > a.y && y < a.y + h })
            if (hit.length) D.select(hit.map(k => k.light), e.modifiers & Qt.ShiftModifier ? "add" : "only")
        }
        Rectangle { id: frame; visible: false; color: "#26ffdf9e"; border.width: 1; border.color: T.lamp }
    }
    Row {
        x: 16; y: 74; spacing: 12
        Btn { sign: "chevron-left"; hint: window.place === "gear" ? "All gear" : "Back to the " + window.place; onClicked: D.open(""); anchors.verticalCenter: parent.verticalCenter }
        Column {
            Name { device: root.page; size: 21; height: 27; width: 178 }
            Txt { text: root.many ? root.page.kind + ", " + root.page.lights + " lights" : root.page.kind + ", one light"; size: 14; color: T.muted; height: 17 }
        }
    }
    Btn { x: 252; y: 76; width: 32; height: 32; flat: true; sign: "info"; iconSize: 17; hint: "What is known about " + root.page.name; onClicked: facts.show(root.page.id) }
    Row {
        visible: root.many; y: 76; x: root.mid - width / 2; spacing: 8
        Segment { height: 38; value: root.tool; pad: 11; options: [{name: "arrow", label: "Pick keys", icon: "mouse-pointer-2", quiet: true}, {name: "box", label: "Select with a frame", icon: "square-dashed", quiet: true}]; onPicked: n => root.tool = n }
        Btn { height: 38; text: "All"; size: 14; hint: "Select all lights"; checked: root.page.whole === true; onClicked: D.selectGroup("all") }
        Repeater { model: root.page.named ? D.selections : []
            Btn { required property var modelData; height: 38; text: modelData.label; size: 14; hint: "Select these keys"; onClicked: D.selectGroup(modelData.name) } }
    }
    Rectangle {
        y: root.height - root.below - 56; x: root.mid - width / 2; width: said.implicitWidth + 30; height: 32; radius: 16; color: "#d90b0c0f"; border.width: 1; border.color: "#40ffffff"
        Row { id: said; anchors.centerIn: parent; spacing: 10
            Txt { visible: root.many; text: root.page.selected || ""; strong: true }
            Txt { text: root.many ? root.tool === "box" ? "Drag a frame around " + (root.page.named ? "keys" : "lights") + ". Shift adds to the selection" : "Click a " + (root.page.named ? "key" : "light") + " to select and press it. Shift adds more" : "Click the device to press it"; size: 14; color: T.muted } }
    }
    Scroll {
        x: 16; y: 130; width: 270; height: root.height - y; contentHeight: cards.height + 16
      Column {
        id: cards
        width: 260; spacing: 12
        Item {   // before all else, as nobody but the user knows it and the strip stays dim until then
            visible: root.page.feeds !== undefined && root.page.feeds.plug !== undefined; width: 260; height: feeds.height
            Panel { anchors.fill: parent }
            Feeds { id: feeds; x: 14; width: 232; device: root.page }
        }
        Item {   // first, as with an effect of its own the parts of the profile below count for nothing
            visible: (root.page.ownEffects || []).length > 0; width: 260; height: its.height + 18
            Panel { anchors.fill: parent }
            Own { id: its; x: 14; y: 4; width: 232; device: root.page }
        }
        Item {   // the choice is for this light alone, as nobody knows it of its model
            visible: root.page.keeps === "unknown"; width: 260; height: visible ? risk.y + risk.height + 14 : 0
            Panel { anchors.fill: parent }
            Txt { x: 14; y: 8; height: 28; text: "Moving pictures"; size: 15; strong: true }
            Toggle { id: moves; anchors.right: parent.right; anchors.rightMargin: 14; y: 10; checked: root.page.moves === true; say: "Moving pictures on " + root.page.name
                onToggled: { D.letMove(root.page.id, checked); checked = Qt.binding(() => root.page.moves === true) } }
            Txt { id: risk; x: 14; y: 40; width: 232; wrapMode: Text.WordWrap; size: 14; color: moves.checked ? T.warn : T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text
                text: "Nobody knows whether this light stores each color. If it does, moving pictures wear out its memory for good." }
        }
        RoleCard { width: 260; role: "base"; title: "Base"; about: "Always on"; icon: "lightbulb" }
        RoleCard { width: 260; role: "type"; title: "When you type"; about: "On top, from the keys you press"; icon: "zap" }
        RoleCard { width: 260; role: "idle"; title: "When idle"; about: "On top while you are away"; icon: "moon"; after: true }
        Item {   // how it goes together with the others
            width: 260; height: 128
            Panel { anchors.fill: parent }
            Txt { x: 14; y: 8; height: 22; text: "This device"; size: 15; strong: true }
            Segment { x: 10; y: 36; size: 13; pad: root.page.main ? 24 : 9; value: root.page.mode
                options: [{name: "flow", label: "With the desk"}].concat(root.page.main ? [] : [{name: "mirror", label: "Mirrors"}], [{name: "own", label: "On its own"}]); onPicked: n => D.setMode(root.page.id, n) }
            Icon { x: 14; y: 89; name: "sun"; ink: T.muted }
            Fader { x: 38; y: 84; width: 160; from: 0; to: 100; stepSize: 1; value: root.page.brightness || 0; say: "Brightness of " + root.page.name; onChanged: (v, drag) => D.setDeviceBrightness(root.page.id, v, drag) }
            Txt { anchors.right: parent.right; anchors.rightMargin: 14; y: 84; height: 28; text: (root.page.brightness || 0) + " %"; strong: true }
        }
        Btn { visible: root.page.testable === true; width: 260; sign: "keyboard"; text: "Test the keys"; hint: "Which keys arrive, and whether every light works"; onClicked: E.open(root.page.id) }
      }
    }
    Panel { id: shelf; x: root.before; y: root.height - root.below - 12; width: root.room; height: root.below - 34 }
    Item {
        anchors.fill: shelf; anchors.margins: 14
        Segment {
            value: root.shelf; onPicked: n => root.shelf = n
            options: root.page.role === "type" ? [{name: "keys", label: "From your typing", icon: "zap"}] : [{name: "moving", label: "By itself"}, {name: "sound", label: "From sound", icon: "music"}]
        }
        Txt { anchors.right: parent.right; height: 34; size: 14; color: T.muted; text: root.shelf === "keys" ? "Previews show typing" : root.shelf === "sound" ? "Previews show a test sound" : root.many ? "One click puts it on the selected lights" : "One click puts it on" }
        Scroll {   // not a GridView: that builds what is out of sight bit by bit, and a screen reader met tiles without a name
            id: grid
            y: 46; width: parent.width + 10; height: parent.height - 46 + 10; contentHeight: tiles.height
            Grid {
                id: tiles
                columns: Math.max(1, Math.floor(grid.width / 136)); rowSpacing: 8; columnSpacing: 10
                Repeater {
                    model: D.effects.filter(p => root.shelf === (p.reacts || "moving"))
                    Tile { required property var modelData; width: grid.width / tiles.columns - 10; height: 90; near: y + height > grid.contentY && y < grid.contentY + grid.height
                        what: modelData.what; number: Math.max(0, root.page.number); name: modelData.label; note: modelData.about; on: D.chosen.pattern === modelData.name; onPicked: D.putEffect(modelData.name) }
                }
            }
        }
    }
    Panel { id: side; x: root.width - 300; y: 74; width: 284; height: root.height - 74 - 46 }
    EffectSettings { anchors.fill: side; anchors.margins: 18 }
    Item {
        y: root.height - 40; x: root.before; width: root.width - root.before - 16; height: 34
        Txt { height: parent.height; size: 14; color: D.messageIsTrouble && D.message ? T.warn : T.muted; text: D.message || (root.page.slow ? "Every change is saved. This light takes it once nothing has changed for a while" : "Every change shows on the device at once and is saved") }
        Btn { anchors.right: parent.right; height: 32; size: 14; flat: true; sign: "rotate-ccw"; iconSize: 16; visible: root.page.changed === true; text: "Back to how it was"; hint: "Undo everything since this page was opened"; onClicked: D.revert() }
    }
}

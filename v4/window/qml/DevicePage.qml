import QtQuick
import QtQuick.Controls.Basic as C
Item {
    id: root
    readonly property var page: D.page
    readonly property bool many: page.lights > 1
    readonly property bool strip: page.kind === "Strip"   // it shows how it lies on the desk too
    property string shelf: "moving"
    readonly property real paints: many ? bar.height + 14 : 0   // height of the colors for single lights
    readonly property bool low: strip && bar.two         // no room under the map for both: the colors then take the place of the hint
    readonly property var lit: {   // where its lights are, in mm on the device
        const all = D.spotsOfPage
        if (!all.length) return null
        const left = Math.min(...all.map(k => k.x)), top = Math.min(...all.map(k => k.y))
        return Qt.rect(left, top, Math.max(...all.map(k => k.x + k.w)) - left, Math.max(...all.map(k => k.y + k.h)) - top)
    }
    // A laptop's keys take only a part of its body: then that part is shown as large as it fits, to pick single keys.
    readonly property bool close: many && !strip && lit !== null && view.shape !== null && view.shape.keys && lit.height < view.shape.height * .6
    readonly property real before: 292
    readonly property real after: 316
    readonly property real room: width - before - after           // for the device and the effects
    readonly property real mid: before + room / 2
    readonly property real below: Math.max(250, height * .37)    // height of the effects
    Connections { target: D; function onChanged() { if (D.page.role === "type") root.shelf = "keys"; else if (root.shelf === "keys") root.shelf = "moving" } }
    Rectangle { anchors.fill: parent; color: "#0a0b0e" }
    Item {
        id: stage
        clip: root.close; x: root.close ? root.before : 0; y: root.close ? 118 : 0
        width: root.close ? root.room : root.width; height: root.close ? bar.y - 122 : root.height
        DeviceView {   // the light of the device reaches the whole window, unless the page is close to its keys
            id: view
            number: Math.max(0, root.page.number); glow: 1.5
            mm: !shape ? 1 : root.close ? Math.min((root.room - 48) / root.lit.width, (stage.height - 24) / root.lit.height, 4)
                                        : Math.min((root.room - 48) / shape.width, (root.height - 60 - 62 - 56 - root.below - 34 - root.paints) / shape.height, 2.4)
            x: root.close ? stage.width / 2 - (root.lit.x + root.lit.width / 2) * mm : root.mid - width / 2
            y: root.close ? stage.height / 2 - (root.lit.y + root.lit.height / 2) * mm
                          : root.strip ? 134 : 126 + (root.height - 126 - 56 - root.below - 34 - root.paints - height) / 2
            KeyArea {
                anchors.fill: parent; mm: view.mm; covered: root.page.whole ? [] : root.page.selection || []; acts: !root.many
                onPressed: (light, more, x, y) => { if (root.many) D.pick(light, more, false); D.press(light, x, y) }
            }
        }
    }
    Loader { active: root.strip; x: root.before; y: 160; width: root.room; height: (root.many ? bar.y : root.height - root.below - 56) - y - 6; sourceComponent: StripMap { which: root.page.id || ""; single: root.page.lights === 1; together: root.page.together === true } }
    MouseArea {   // lights are selected as files are: a click, with Ctrl or Shift, or a frame drawn around them
        id: box
        objectName: "lightsBox"
        property point from
        property bool framing: false
        enabled: root.many; visible: enabled; x: root.before; y: 122; width: root.room; height: (root.strip ? 160 : bar.y - 4) - y
        onPressed: e => { from = Qt.point(e.x, e.y); framing = false }
        onPositionChanged: e => {
            if (!framing && Math.abs(e.x - from.x) + Math.abs(e.y - from.y) < 6) return
            framing = true; frame.x = Math.min(e.x, from.x); frame.y = Math.min(e.y, from.y); frame.width = Math.abs(e.x - from.x); frame.height = Math.abs(e.y - from.y)
        }
        onReleased: e => {
            const ctrl = (e.modifiers & Qt.ControlModifier) !== 0, shift = (e.modifiers & Qt.ShiftModifier) !== 0, mm = view.mm
            if (framing) {
                framing = false
                const a = mapToItem(view, frame.x, frame.y), w = frame.width, h = frame.height   // whatever the frame touches
                const spots = D.spotsOfPage
                const hit = spots.filter(k => (k.x + k.w) * mm > a.x && k.x * mm < a.x + w && (k.y + k.h) * mm > a.y && k.y * mm < a.y + h)
                if (hit.length || !ctrl && !shift) D.select(hit.map(k => k.light), ctrl ? "toggle" : shift ? "add" : "only")
                return
            }
            const at = mapToItem(view, e.x, e.y), spot = D.spotsOfPage.find(k => at.x >= k.x * mm && at.x < (k.x + k.w) * mm && at.y >= k.y * mm && at.y < (k.y + k.h) * mm)
            if (spot) { D.pick(spot.light, ctrl, shift); D.press(spot.light, spot.x + spot.w / 2, spot.y + spot.h / 2) }
            else if (!ctrl && !shift) D.select([], "only")
        }
        onCanceled: framing = false
        Rectangle { id: frame; visible: box.framing; color: "#26ffdf9e"; border.width: 1; border.color: T.lamp }
    }
    Shortcut { sequences: [StandardKey.SelectAll]; enabled: root.many; onActivated: D.selectGroup("all") }
    component Dot: C.AbstractButton {   // one ready color for the selected lights
        id: dot
        required property string shade
        property string say
        width: 28; height: 28
        Accessible.name: say + " on the selected lights"
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        Tip { text: dot.say }
        onClicked: D.paint(shade, "")
        Keys.onReturnPressed: clicked()
        Keys.onEnterPressed: clicked()
        background: Rectangle { radius: 14; color: dot.shade; border.width: dot.hovered || dot.visualFocus || root.page.paint === dot.shade ? 2 : 1; border.color: dot.hovered || dot.visualFocus || root.page.paint === dot.shade ? T.text : "#66ffffff" }
    }
    Grid {   // a color of their own for the selected lights, in two rows where one is too long
        id: bar
        objectName: "paintBar"
        readonly property bool two: ready_.width + rest.width + 6 > root.room - 8
        readonly property bool ready: (root.page.selection || []).length > 0
        visible: root.many; x: root.mid - width / 2; y: root.height - root.below - (root.low ? 18 : 68) - height
        columns: two ? 1 : 2; spacing: 6; horizontalItemAlignment: Grid.AlignHCenter
        enabled: ready; opacity: ready ? 1 : .45
      Row {
        id: ready_
        spacing: 6
        Txt { text: "Color"; size: 14; color: T.muted; height: 32; width: implicitWidth + 4 }
        Repeater {
            model: [{shade: "#FF0000", say: "Red"}, {shade: "#FF7A00", say: "Orange"}, {shade: "#FFFF00", say: "Yellow"}, {shade: "#00FF00", say: "Green"}, {shade: "#00FFFF", say: "Cyan"},
                    {shade: "#0000FF", say: "Blue"}, {shade: "#FF00FF", say: "Magenta"}, {shade: "#FFFFFF", say: "White"}, {shade: "#000000", say: "Light off"}]
            Dot { required property var modelData; shade: modelData.shade; say: modelData.say; y: 2 }
        }
        Swatch { y: 1; above: true; color: root.page.paint || "#2a2d35"; say: "Any color"; onPicked: (c, drag) => D.paint(c, drag)
            Icon { anchors.centerIn: parent; visible: !root.page.paint; name: "plus"; size: 16; ink: T.text } }
      }
      Row {
        id: rest
        spacing: 6
        Txt { visible: root.low; text: root.page.selected || ""; size: 14; strong: true; height: 32; width: implicitWidth + 6 }
        Rectangle { visible: used.count > 0; width: 1; height: 24; y: 4; color: "#40ffffff" }
        Repeater { id: used; model: (root.page.painted || []).slice(0, 4)
            Dot { required property string modelData; shade: modelData; say: "Used color " + modelData; y: 2 } }
        Btn { height: 32; size: 14; text: "Clear"; hint: "Take their own color away, so the effects show again"; enabled: root.page.coloredSelected === true; onClicked: D.paint("", "") }
        Btn { height: 32; size: 14; text: "Same color"; hint: "Select all lights with the same color as these"; onClicked: D.selectSame() }
      }
    }
    Row {
        x: 16; y: 74; spacing: 12
        Btn { sign: "chevron-left"; hint: window.place === "gear" ? "All gear" : "Back to the " + window.place; onClicked: D.open(""); anchors.verticalCenter: parent.verticalCenter }
        Column {
            Name { device: root.page; size: 21; width: 178; wraps: true }
            Txt { text: root.many ? root.page.kind + ", " + root.page.lights + " lights" : root.page.kind + ", one light"; size: 14; color: T.muted; height: 17 }
        }
    }
    Btn { x: 252; y: 76; width: 32; height: 32; flat: true; sign: "info"; iconSize: 17; hint: "What is known about " + root.page.name; onClicked: facts.show(root.page.id) }
    Row {
        visible: root.many; y: 76; x: root.mid - width / 2; spacing: 8
        Btn { height: 38; text: "All"; size: 14; hint: "Select all lights"; tip: false; checked: root.page.whole === true; onClicked: D.selectGroup("all") }
        Repeater { model: root.page.named ? D.selections : []
            Btn { required property var modelData; height: 38; text: modelData.label; size: 14; hint: "Select these keys"; tip: false; onClicked: D.selectGroup(modelData.name) } }
    }
    Rectangle {
        visible: !root.low; y: root.height - root.below - 56; x: root.mid - width / 2; width: said.implicitWidth + 30; height: 32; radius: 16; color: "#d90b0c0f"; border.width: 1; border.color: "#40ffffff"
        Row { id: said; anchors.centerIn: parent; spacing: 10
            Txt { visible: root.many; text: root.page.selected || ""; strong: true }
            Txt { text: root.many ? "Click or drag to select. Ctrl adds or removes, Shift takes a range" : "Click the device to press it"; size: 14; color: T.muted } }
    }
    Scroll {
        x: 16; y: 130; width: 270; height: root.height - y; contentHeight: cards.height + 16
      Column {
        id: cards
        width: 260; spacing: 12
        Item {   // first, as it says which lights every change below reaches
            width: 260; height: reach.y + reach.height + (root.page.mode === "own" ? 100 : 50)
            Panel { anchors.fill: parent }
            Txt { x: 14; y: 8; height: 22; text: "This device"; size: 15; strong: true }
            Btn { visible: root.page.lit === true; anchors.right: parent.right; anchors.rightMargin: 10; y: 5; height: 28; size: 13; sign: "eye"; iconSize: 15; text: "Blink"; hint: "Blink " + root.page.name + " white for 5 seconds, to see which one it is"; onClicked: K.identify(root.page.id) }
            Segment { x: 10; y: 38; size: 13; pad: root.page.main ? 24 : 9; value: root.page.mode
                options: [{name: "flow", label: "With the desk"}].concat(root.page.main ? [] : [{name: "mirror", label: "Mirrors"}], [{name: "own", label: "On its own"}]); onPicked: n => D.setMode(root.page.id, n) }
            Txt { id: reach; readonly property var others: root.page.sharing || []
                x: 14; y: 80; width: 232; wrapMode: Text.WordWrap; size: 14; color: others.length ? T.lamp : T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text
                text: others.length ? "Changes here also change " + others.join(", ") : "Changes here stay on this device" }
            Icon { x: 14; y: reach.y + reach.height + 13; name: "sun"; ink: T.muted }
            Fader { x: 38; y: reach.y + reach.height + 8; width: 160; from: 0; to: 100; stepSize: 1; value: root.page.brightness || 0; say: "Brightness of " + root.page.name; onChanged: (v, drag) => D.setDeviceBrightness(root.page.id, v, drag) }
            Txt { anchors.right: parent.right; anchors.rightMargin: 14; y: reach.y + reach.height + 8; height: 28; text: (root.page.brightness || 0) + " %"; strong: true }
            Choice { visible: root.page.mode === "own"; x: 10; y: reach.y + reach.height + 50; width: 240; say: "Profile of " + root.page.name; value: root.page.look || ""; options: { const all = D.profiles; return all.map(p => p.name) } onPicked: n => D.setProfileOf(root.page.id, n) }
        }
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
        Btn { visible: root.page.testable === true; width: 260; sign: "keyboard"; text: "Test the keys"; hint: "Which keys arrive, and whether every light works"; onClicked: E.open(root.page.id) }
        Item {   // last, as it has nothing to do with light
            visible: I.now.has !== undefined; width: 260; height: visible ? kept.height : 0
            Panel { anchors.fill: parent }
            Kept { id: kept; x: 14; width: 232; device: root.page }
        }
      }
    }
    Panel { id: shelf; x: root.before; y: root.height - root.below - 12; width: root.room; height: root.below - 34 }
    Item {
        anchors.fill: shelf; anchors.margins: 14
        Segment {
            id: kinds
            value: root.shelf; onPicked: n => root.shelf = n
            options: root.page.role === "type" ? [{name: "keys", label: "From your typing", icon: "zap"}] : [{name: "moving", label: "By itself"}, {name: "sound", label: "From sound", icon: "music"}, {name: "pointer", label: "From the mouse", icon: "mouse-pointer-2"}]
        }
        Txt { anchors.right: parent.right; height: 34; size: 14; color: T.muted; visible: kinds.width + 12 + width <= parent.width; text: root.shelf === "keys" ? "Previews show typing" : root.shelf === "sound" ? "Previews show a test sound" : root.shelf === "pointer" ? "Previews show a made-up pointer" : root.many ? "One click puts it on the selected lights" : "One click puts it on" }
        EffectShelf { y: 46; width: parent.width + 10; height: parent.height - 46 + 10; shelf: root.shelf; number: Math.max(0, root.page.number); least: 136; tall: 90
            chosen: D.chosen.pattern || ""; onPicked: name => D.putEffect(name) }
    }
    Panel { id: side; x: root.width - 300; y: 74; width: 284; height: root.height - 74 - 46 }
    EffectSettings { anchors.fill: side; anchors.margins: 18 }
    Item {
        y: root.height - 40; x: root.before; width: root.width - root.before - 16; height: 34
        Txt { height: parent.height; size: 14; color: D.messageIsTrouble && D.message ? T.warn : T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text; text: D.message || (root.page.dark ? "Switched off on the Desk. Its card on the Gear page switches it on" : D.chosen.others ? "Changes here also show on " + D.chosen.others + ", as it has the same effect" : root.page.slow ? "Every change is saved. This light takes it once nothing has changed for a while" : "Every change shows on the device at once and is saved") }
        Row {
            anchors.right: parent.right; spacing: 8
            Btn { height: 32; size: 14; flat: true; sign: "rotate-ccw"; iconSize: 16; visible: root.page.changed === true; text: "Back to how it was"; hint: "Undo everything since this page was opened"; onClicked: D.revert() }
            Btn { height: 32; size: 14; sign: "rotate-ccw"; iconSize: 16; enabled: root.page.resettable === true; text: "Reset to default"; hint: "The whole profile as before any change: effects, custom colors and tempo. Undo brings your changes back"; onClicked: D.resetLook() }
        }
    }
}

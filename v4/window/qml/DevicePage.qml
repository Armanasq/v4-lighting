import QtQuick
import QtQuick.Controls.Basic as C
// The page of one device: what is used daily stands around its picture. What is set once has a part of its own, in which the picture has all of the place.
Item {
    id: root
    readonly property var page: D.page
    readonly property bool many: page.lights > 1
    readonly property bool strip: page.kind === "Strip"   // it is shown as it lies
    readonly property bool hard: strip || page.testable === true || I.now.has !== undefined || page.keeps === "unknown" || (page.feeds || {}).plug !== undefined   // there is something to set once
    property bool placing: false                          // the part for that is open: for a strip its place and hardware
    property string shelf: "moving"
    // Whom an effect is for that is picked here, while the profile is that of others too. What the user said counts. Else one made for strips is for this strip, and any other for all, as the desk shows one picture
    readonly property bool shared: (page.sharing || []).length > 0
    function alone(entry) { const said = window.reaches[page.id]; return shared && (said ? said === "one" : strip && entry.group === "Made for strips") }
    readonly property string everyone: (page.sharing || []).length === 1 ? "Both devices" : "All " + ((page.sharing || []).length + 1) + " devices"
    readonly property var shape: D.shapes[Math.max(0, page.number)] || null
    readonly property var lit: {   // where its lights are, in mm on the device
        const all = D.spotsOfPage
        if (!all.length) return null
        const left = Math.min(...all.map(k => k.x)), top = Math.min(...all.map(k => k.y))
        return Qt.rect(left, top, Math.max(...all.map(k => k.x + k.w)) - left, Math.max(...all.map(k => k.y + k.h)) - top)
    }
    // A laptop's keys take only a part of its body: then that part is shown as large as it fits, to pick single keys.
    readonly property bool close: many && !strip && lit !== null && shape !== null && shape.keys && lit.height < shape.height * .6
    readonly property real before: 292
    readonly property real after: 316
    readonly property real room: width - before - after           // for the device and the effects
    readonly property real mid: before + room / 2
    readonly property real below: Math.max(250, height * .37)     // height of the effects
    readonly property real clear: (placing ? height - 58 : tools.y - 10) - 122   // height for the device between the buttons above it and below it
    readonly property real mm: !shape ? 1 : close ? Math.min((room - 48) / lit.width, (clear - 24) / lit.height, 4) : Math.min((room - 48) / shape.width, (clear - 20) / shape.height, 2.4)
    readonly property string shown: page.id || ""
    onShownChanged: { placing = false; answer() }
    function answer() { if (hard && [window.asked, window.tested].includes(shown)) { facing = "strip"; placing = true; window.asked = window.tested = "" } }
    Connections { target: window; function onAskedChanged() { root.answer() } }
    readonly property var lying: map.item ? map.item.laid : null    // how the small pictures show it
    property string facing: "place"                               // which half of place and hardware
    Connections { target: D; function onChanged() { if (D.page.role === "type") root.shelf = "keys"; else if (root.shelf === "keys") root.shelf = "moving" } }
    Rectangle { anchors.fill: parent; color: "#0a0b0e" }
    Item {
        id: stage
        visible: !root.strip
        clip: root.close; x: root.close ? root.before : 0; y: root.close ? 118 : 0
        width: root.close ? root.room : root.width; height: root.close ? root.clear + 8 : root.height
        DeviceView {   // the light of the device reaches the whole window, unless the page is close to its keys
            id: view
            number: Math.max(0, root.page.number); row: root.page.away ? -1 : 0; glow: root.strip || root.page.away ? 0 : 1.5; mm: root.mm
            x: root.close ? stage.width / 2 - (root.lit.x + root.lit.width / 2) * mm : root.mid - width / 2
            y: root.close ? stage.height / 2 - (root.lit.y + root.lit.height / 2) * mm : 122 + (root.clear - height) / 2
            Loader { active: !root.strip; anchors.fill: parent; sourceComponent: KeyArea {
                mm: view.mm; covered: root.page.whole ? [] : root.page.selection || []; acts: !root.many
                onPressed: (light, more, x, y) => { if (root.many) D.pick(light, more, false); D.press(light, x, y) }
            } }
        }
    }
    Panel { visible: root.strip; x: root.before; y: 74; width: root.room; height: (root.placing ? root.height - 46 : tools.y + tools.height + 10) - y }
    MouseArea {   // lights are selected as files are: a click, with Ctrl or Shift, or a frame drawn around them
        id: box
        objectName: "lightsBox"
        property point from
        property bool framing: false
        property int last: -1            // of the keyboard
        function spots() {               // where each light is in here
            if (root.strip) return map.item ? map.item.spots : []
            const at = view.mapToItem(box, 0, 0), mm = view.mm, all = D.spotsOfPage
            return all.map(k => ({light: k.light, x: at.x + k.x * mm, y: at.y + k.y * mm, w: k.w * mm, h: k.h * mm}))
        }
        function press(light) { const k = D.spotsOfPage.find(k => k.light === light); if (k) D.press(light, k.x + k.w / 2, k.y + k.h / 2) }
        enabled: root.many && !root.placing; visible: enabled; x: root.strip ? root.before + 1 : root.before; y: 122; width: root.room - (root.strip ? 2 : 0); height: tools.y - 6 - y
        activeFocusOnTab: true
        Accessible.role: Accessible.List; Accessible.name: "Choose lights in the picture"; Accessible.description: "Arrow keys go from one to the next, with Shift more of them"; Accessible.focusable: true
        Keys.onPressed: e => {
            const by = e.key === Qt.Key_Right || e.key === Qt.Key_Down ? 1 : e.key === Qt.Key_Left || e.key === Qt.Key_Up ? -1 : 0
            if (!by) return
            last = root.page.whole ? (by > 0 ? 0 : root.page.lights - 1) : Math.max(0, Math.min(root.page.lights - 1, last + by))
            D.pick(last, false, (e.modifiers & Qt.ShiftModifier) !== 0); e.accepted = true
        }
        onPressed: e => { from = Qt.point(e.x, e.y); framing = false }
        onPositionChanged: e => {
            if (!framing && Math.abs(e.x - from.x) + Math.abs(e.y - from.y) < 6) return
            framing = true; frame.x = Math.min(e.x, from.x); frame.y = Math.min(e.y, from.y); frame.width = Math.abs(e.x - from.x); frame.height = Math.abs(e.y - from.y)
        }
        onReleased: e => {
            const ctrl = (e.modifiers & Qt.ControlModifier) !== 0, shift = (e.modifiers & Qt.ShiftModifier) !== 0, all = spots()
            if (framing) {
                framing = false   // whatever the frame touches
                const hit = all.filter(k => k.x + k.w > frame.x && k.x < frame.x + frame.width && k.y + k.h > frame.y && k.y < frame.y + frame.height)
                if (hit.length || !ctrl && !shift) D.select(hit.map(k => k.light), ctrl ? "toggle" : shift ? "add" : "only")
                return
            }
            const hit = all.filter(k => e.x >= k.x && e.x < k.x + k.w && e.y >= k.y && e.y < k.y + k.h), far = k => Math.hypot(k.x + k.w / 2 - e.x, k.y + k.h / 2 - e.y)
            const spot = hit.length ? hit.reduce((a, b) => far(b) < far(a) ? b : a) : null   // the pieces of a strip can be smaller than what is easy to hit, so their places overlap
            if (spot) { last = spot.light; D.pick(spot.light, ctrl, shift); press(spot.light) }
            else if (!ctrl && !shift) D.select([], "only")
        }
        onCanceled: framing = false
        Rectangle { anchors.fill: parent; radius: 10; color: "transparent"; border.width: 2; border.color: T.lamp; visible: box.activeFocus && !box.pressed }
        onActiveFocusChanged: if (activeFocus) last = root.page.whole ? -1 : (root.page.selection || [-1])[0]
    }
    Loader { id: map; active: root.strip; x: root.before + 1; y: 122; width: root.room - 2; height: (root.placing ? root.height - 58 : tools.y - 6) - y
        sourceComponent: StripMap { away: root.page.away === true; which: root.page.id || ""; placing: root.placing; covered: root.page.whole ? [] : root.page.selection || [] } }
    Rectangle { id: frame; visible: box.framing; color: "#26ffdf9e"; border.width: 1; border.color: T.lamp; parent: box }
    Shortcut { sequences: [StandardKey.SelectAll]; enabled: root.many && !root.placing; onActivated: D.selectGroup("all") }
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
        background: Rectangle { radius: 14; color: dot.shade; border.width: dot.hovered || root.page.paint === dot.shade ? 2 : 1; border.color: dot.hovered || root.page.paint === dot.shade ? T.text : "#66ffffff"
            Rectangle { visible: dot.visualFocus; anchors.fill: parent; anchors.margins: -3; radius: 17; color: "transparent"; border.width: 2; border.color: T.lamp } }   // beside the white one of the chosen color
    }
    Rectangle { visible: !root.strip && !root.placing; x: tools.x - 14; y: tools.y - 8; width: tools.width + 28; height: tools.height + 16; radius: 14; color: "#e60d0f13"; border.width: 1; border.color: "#2bffffff" }
    Column {   // what can be done with the chosen lights
        id: tools
        visible: !root.placing; spacing: 6; x: root.mid - width / 2; y: root.height - root.below - (root.strip ? 34 : 30) - height
        Grid {   // a color of their own, in two rows where one is too long
            id: bar
            objectName: "paintBar"
            readonly property bool two: ready_.width + rest.width + 6 > root.room - 36
            readonly property bool ready: (root.page.selection || []).length > 0
            visible: root.many; anchors.horizontalCenter: parent.horizontalCenter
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
                Rectangle { visible: used.count > 0 && !bar.two; width: 1; height: 24; y: 4; color: "#40ffffff" }
                Repeater { id: used; model: (root.page.painted || []).slice(0, 4)
                    Dot { required property string modelData; shade: modelData; say: "Used color " + modelData; y: 2 } }
                Btn { height: 32; size: 14; text: "Clear"; hint: "Take their own color away, so the effects show again"; enabled: root.page.coloredSelected === true; onClicked: D.paint("", "") }
                Btn { height: 32; size: 14; text: "Same color"; hint: "Select all lights with the same color as these"; onClicked: D.selectSame() }
                Txt { visible: bar.two; text: root.page.selected || ""; size: 14; strong: true; height: 32; leftPadding: 6 }
            }
        }
        Row { visible: !bar.two || !root.many || root.page.together === true; anchors.horizontalCenter: parent.horizontalCenter; spacing: 10; height: 20
            Txt { visible: root.many && !bar.two; text: root.page.selected || ""; size: 14; strong: true; height: 20 }
            Txt { size: 14; color: T.muted; height: 20; Accessible.role: Accessible.StaticText; Accessible.name: text
                text: root.page.together ? "So far this controller shows one color for the whole strip" : root.many ? "Click or drag to select. Ctrl adds or removes, Shift takes a range"
                    : root.strip ? "This controller shows one color for the whole strip" : "Click the device to press it" } }
    }
    Row {   // on its own plate, as the light of the device may be below it
        visible: !root.strip && root.many && !root.placing; y: 76; x: root.mid - width / 2; spacing: 8
        Btn { height: 38; text: "All"; size: 14; hint: "Select all lights"; tip: false; checked: root.page.whole === true; onClicked: D.selectGroup("all") }
        Repeater { model: root.page.named ? D.selections : []
            Btn { required property var modelData; height: 38; text: modelData.label; size: 14; hint: "Select these keys"; tip: false; onClicked: D.selectGroup(modelData.name) } }
    }
    Btn { visible: root.strip && root.many && !root.placing; x: root.before + root.room - 12 - width; y: 84; height: 34; text: "All"; size: 14; hint: "Select all lights"; tip: false; checked: root.page.whole === true; onClicked: D.selectGroup("all") }
    Plate { visible: root.strip && map.item !== null; x: root.before + root.room - width - (root.many && !root.placing ? 66 : 12); y: 88; text: map.item ? map.item.caption : "" }
    Item {
        id: heading
        readonly property real first: words.height + 18
        x: 16; y: 74; width: 260; height: first + (root.hard ? 44 : 0)
        Panel { anchors.fill: parent }
        Btn { x: 9; sign: "chevron-left"; hint: window.place === "gear" ? "All gear" : "Back to the " + window.place; onClicked: D.open(""); y: (heading.first - height) / 2 }
        Column {
            id: words
            x: 56; y: 9
            Name { device: root.page; size: 20; width: 164; wraps: true }
            Txt { text: root.many ? root.page.kind + ", " + root.page.lights + " lights" : root.page.kind + ", one light"; size: 14; color: T.muted; height: 17 }
        }
        Btn { anchors.right: parent.right; anchors.rightMargin: 7; y: (heading.first - height) / 2; width: 32; height: 32; flat: true; sign: "info"; iconSize: 17; hint: "What is known about " + root.page.name; onClicked: facts.show(root.page.id) }
        Segment { visible: root.hard; x: 10; y: heading.first; size: 14; pad: root.strip ? 13 : 20; value: root.placing ? "place" : "light"; onPicked: n => root.placing = n === "place"
            options: [{name: "light", label: "Light"}, {name: "place", label: root.strip ? "Place and hardware" : "Device settings"}] }
    }
    Scroll {
        x: 16; y: heading.y + heading.height + 10; width: 270; height: root.height - y; contentHeight: cards.height + 16
      Column {
        id: cards
        width: 260; spacing: 10
        Item {   // before all else, as the strip stays dim or its picture is wrong until it is answered
            id: heed
            readonly property var doubt: (root.page.feeds || {}).doubt || ({})
            readonly property string away: root.page.away ? root.page.state : ""
            readonly property string power: away ? "" : root.page.power || ""
            readonly property string still: root.page.slow && root.page.state === "Lit" ? "One still picture, as " + root.page.because : ""
            readonly property string waits: root.page.state === "Lit" && root.page.waits || ""   // for sound
            visible: !!away || !!still || !!waits || !!power || root.strip && !!doubt.text; width: 260; height: wrong.height + 24
            Panel { anchors.fill: parent }
            Column {
                id: wrong
                x: 14; y: 12; width: 232; spacing: 8
                Txt { visible: !!heed.away; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: heed.away + ". What you change here is saved, and shows once it is back."; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Txt { visible: !!heed.waits; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: heed.waits; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Txt { visible: !!heed.still; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: heed.still; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Btn { visible: !!heed.still && root.page.keeps === "unknown"; height: 32; size: 14; text: "Choose what it gets"; onClicked: root.placing = true }
                Txt { visible: !!heed.power; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: heed.power; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Btn { visible: !!heed.power; height: 32; size: 14; text: "Open its power supply"; onClicked: { root.facing = "strip"; root.placing = true } }
                Doubt { width: parent.width; doubt: heed.doubt; onUse: length => { K.select([root.page.id], "only"); K.setNumber("length", length) } }
            }
        }
        Item {   // the time that Ambient Focus counts
            visible: U.now.shows === true; width: 260; height: time.height + 24
            Panel { anchors.fill: parent }
            DayLeft { id: time; x: 14; y: 12; width: 232 }
        }
        Item {   // it was added before the app asked for this, or an answer from then can't be right
            id: early
            readonly property var odd: (root.page.feeds || {}).odd || []
            readonly property bool new_: !!root.page.hint
            visible: new_ || odd.length > 0 && !root.page.power; width: 260; height: visible ? unsaid.height + 24 : 0
            Panel { anchors.fill: parent }
            Column {
                id: unsaid
                x: 14; y: 12; width: 232; spacing: 8
                Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: early.new_ ? root.page.hint : early.odd.length ? early.odd[0].text : ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Btn { visible: !early.new_; height: 32; size: 14; text: "Look at its power supply"; onClicked: { root.facing = "strip"; root.placing = true } }
                Btn { visible: root.page.upright === true; height: 32; size: 14; text: "Upright behind the desk"; hint: "Its start and its direction stay"; onClicked: Y.sayUpright(root.page.id, true) }
                Btn { visible: root.page.upright === true; height: 32; size: 14; text: "All of it is below"; hint: "It stays as it is"; onClicked: Y.sayUpright(root.page.id, false) }
                Btn { visible: early.new_; height: 32; size: 14; text: "Set up"; Accessible.name: "Set up " + root.page.name; hint: "Its LEDs, supply and place"; onClicked: { const id = root.page.id; window.go("adding"); A.describe(id) } }
            }
        }
        Item {   // it says which lights every change below reaches
            width: 260; height: choice.visible ? choice.y + choice.height + 12 : reach.visible ? reach.y + reach.height + 12 : 120
            Panel { anchors.fill: parent }
            Txt { x: 14; y: 8; height: 24; text: "This device"; size: 15; strong: true }
            Btn { visible: root.page.lit === true; anchors.right: parent.right; anchors.rightMargin: 10; y: 6; height: 28; size: 13; sign: "eye"; iconSize: 15; text: "Blink"; hint: "Blink " + root.page.name + " white for 5 seconds, to see which one it is"; onClicked: K.identify(root.page.id) }
            Icon { x: 14; y: 45; name: "sun"; ink: T.muted }
            Fader { x: 38; y: 40; width: 160; from: 0; to: 100; stepSize: 1; value: root.page.brightness || 0; say: "Brightness of " + root.page.name; onChanged: (v, drag) => D.setDeviceBrightness(root.page.id, v, drag) }
            Txt { anchors.right: parent.right; anchors.rightMargin: 14; y: 40; height: 28; text: (root.page.brightness || 0) + " %"; strong: true }
            Segment { x: 10; y: 74; size: 13; pad: root.page.main ? 24 : 9; value: root.page.mode
                options: [{name: "flow", label: "With the desk"}].concat(root.page.main ? [] : [{name: "mirror", label: "Mirrors"}], [{name: "own", label: "On its own"}]); onPicked: n => D.setMode(root.page.id, n) }
            Txt { id: reach; readonly property var others: root.page.sharing || []   // or it is said where the change is made
                visible: root.placing || !D.chosen.others; x: 14; y: 114; width: 232; wrapMode: Text.Wrap; size: 14; color: others.length ? T.lamp : T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text
                text: others.length ? "Changes here also change " + others.join(", ") : "Changes here stay on this device" }
            Choice { id: choice; visible: root.page.mode === "own"; x: 10; y: reach.visible ? reach.y + reach.height + 8 : 116; width: 240; say: "Profile of " + root.page.name; value: root.page.look || ""; options: { const all = D.profiles; return all.map(p => p.name) } onPicked: n => D.setProfileOf(root.page.id, n) }
        }
        Item {   // while it runs an effect of its own the parts of the profile below count for nothing
            visible: (root.page.ownEffects || []).length > 0 && (!root.strip || !!root.page.own); width: 260; height: its.height + 18
            Panel { anchors.fill: parent }
            Own { id: its; x: 14; y: 4; width: 232; device: root.page }
        }
        RoleCard { lying: root.lying; width: 260; role: "base"; title: "Base"; about: "Always on"; icon: "lightbulb" }
        RoleCard { lying: root.lying; width: 260; role: "type"; title: "When you type"; about: "On top, from the keys you press"; icon: "zap" }
        RoleCard { lying: root.lying; width: 260; role: "idle"; title: "When idle"; about: "On top while you are away"; icon: "moon"; after: true }
      }
    }
    Panel { id: shelf; visible: !root.placing; x: root.before; y: root.height - root.below - 12; width: root.room; height: root.below - 34 }
    Item {
        visible: !root.placing; anchors.fill: shelf; anchors.margins: 14
        Segment {
            id: kinds
            value: root.shelf; onPicked: n => root.shelf = n
            options: root.page.role === "type" ? [{name: "keys", label: "From your typing", icon: "zap"}] : [{name: "moving", label: "By itself"}, {name: "sound", label: "From sound", icon: "music"}, {name: "pointer", label: "From the mouse", icon: "mouse-pointer-2"}]
        }
        Search { id: seek; anchors.right: parent.right; y: 1; width: Math.min(170, parent.width - kinds.width - 12); height: 32; size: 14; say: "Search for an effect" }
        Txt { anchors.right: seek.left; anchors.rightMargin: 14; height: 34; size: 14; color: T.muted; visible: !root.shared && kinds.width + 12 + width + 14 + seek.width <= parent.width; text: root.shelf === "keys" ? (root.strip ? "They start at the key you press. Far from it a strip stays dark" : "Previews show typing") : root.shelf === "sound" ? "Previews show a test sound" : root.shelf === "pointer" ? "Previews show a made-up pointer" : root.many ? "One click puts it on the selected lights" : "One click puts it on" }
        Segment {   // what the next click does: it follows the effect that is pointed at until the user chooses
            id: reach_
            readonly property bool beside: kinds.width + 14 + width + 14 + 170 <= parent.width
            visible: root.shared; x: beside ? kinds.width + 14 : 0; y: beside ? 0 : 40; size: 13; pad: 11
            value: root.alone(effects.pointed || {group: root.strip && root.shelf === "moving" ? "Made for strips" : ""}) ? "one" : "all"
            options: [{name: "one", label: "Only this device", say: "Effects only for this device"}, {name: "all", label: root.everyone, say: "Effects for " + root.everyone.toLowerCase()}]
            onPicked: n => window.reaches = Object.assign({}, window.reaches, {[root.page.id]: n})
        }
        EffectShelf { id: effects; readonly property real under: reach_.visible && !reach_.beside ? 82 : 46; tells: root.shared ? e => root.alone(e) ? "Only for this device" : "For " + root.everyone.toLowerCase() : null
            finder: seek; made: root.strip ? "strip" : root.shape !== null && root.shape.keys ? "keys" : ""; lying: root.lying; keyed: root.shape !== null && root.shape.keys; y: under; width: parent.width + 10; height: parent.height - under + 10; shelf: root.shelf; number: Math.max(0, root.page.number); least: 136; tall: 90
            chosen: D.chosen.pattern || ""; onPicked: name => D.putEffect(name, root.alone(all.find(e => e.name === name))) }
    }
    Panel { id: side; x: root.width - 300; y: 74; width: 284; readonly property real most: root.height - 74 - 46; height: root.placing && !root.strip && sides.item ? Math.min(most, sides.item.contentHeight + 34) : most }
    Txt {   // where the change is made, not below the page
        id: reached
        visible: !root.placing && !!D.chosen.others; x: side.x + 18; y: side.y + 14; width: side.width - 36; wrapMode: Text.Wrap; size: 14; color: T.lamp; Accessible.role: Accessible.StaticText; Accessible.name: text
        text: "Changes here also show on " + ((root.page.sharing || []).join(", ") === D.chosen.others && root.page.sharing.length > 2 ? root.page.sharing.length + " other devices" : D.chosen.others) + ", as it runs there too"
    }
    EffectSettings { visible: !root.placing; anchors.fill: side; anchors.margins: 18; anchors.topMargin: reached.visible ? 26 + reached.height : 18 }
    Loader { id: sides; active: root.placing; x: side.x + 16; y: side.y + 16; width: side.width - 32; height: side.most - 32; sourceComponent: root.strip ? place : settings
        Component { id: place; StripPlace { page: root.page; part: root.facing; onPartChanged: root.facing = part } }
        Component { id: settings; Scroll { contentHeight: its_.height
            Column { id: its_; width: parent.width - 4; spacing: 14
                Btn { visible: root.page.testable === true; width: parent.width; sign: "keyboard"; text: "Test the keys"; hint: "Which keys arrive, and whether every light works"; onClicked: { window.tested = root.page.id; E.open(root.page.id) } }
                Feeds { visible: root.page.feeds !== undefined && root.page.feeds.plug !== undefined; width: parent.width; device: root.page }   // nobody but the user knows it
                StillOnly { visible: root.page.keeps === "unknown"; width: parent.width; device: root.page }
                Kept { visible: I.now.has !== undefined; width: parent.width; device: root.page } } } }
    }
    Item {
        y: root.height - 40; x: root.before; width: root.width - root.before - 16; height: 34
        Rectangle { visible: line.text !== ""; width: line.width + 24; height: 32; radius: 16; color: "#e60d0f13" }
        Txt { id: line; x: 12; height: 32; width: Math.min(implicitWidth, parent.width - buttons.width - 40); size: 14; color: D.messageIsTrouble && D.message ? T.warn : T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text; text: D.message || (root.page.dark ? "Switched off on the Desk. The page Gear switches it on" : root.page.slow ? "Every change is saved. This light takes it once nothing has changed for a while" : "Every change shows on the device at once and is saved") }
        Row {
            id: buttons
            anchors.right: parent.right; spacing: 8
            Btn { height: 32; size: 14; flat: true; sign: "rotate-ccw"; iconSize: 16; visible: root.page.changed === true; text: "Back to how it was"; hint: "Undo everything since this page was opened"; onClicked: D.revert() }
            Btn { height: 32; size: 14; sign: "rotate-ccw"; iconSize: 16; enabled: root.page.resettable === true; text: "Reset to default"; hint: "The whole profile as before any change: effects, custom colors and tempo. Undo brings your changes back"; onClicked: D.resetLook() }
        }
    }
}

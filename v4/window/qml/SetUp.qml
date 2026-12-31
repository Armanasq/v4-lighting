import QtQuick
// A strip is described, see plan.py: before it is lit for the first time, or later, in three steps that fit the window. Every answer goes to the window at
// once, what is wrong with it stands below its field, and only the last button adds the strip or saves.
Item {
    id: root
    property var one: ({})
    readonly property int step: one.step || 0
    readonly property var places: one.places || []
    readonly property var errors: one.errors || ({})
    readonly property bool small: height < 640
    function asks(what) { return (one.asks || []).indexOf(what) >= 0 }
    function dark(what) { return (one.unsure || []).indexOf(what) >= 0 }   // the user does not know it
    function start() { [first, length, feeds][step].take(Qt.TabFocusReason) }   // the keyboard to the first field of this step
    function go(step, keys) {
        if (!keys) root.forceActiveFocus(Qt.MouseFocusReason)   // else Qt gives the keyboard to the button beside one that goes, as if somebody used it
        A.go(step)
        if (keys && !Object.keys(errors).length) after.then(start)
    }
    Timer { id: after; interval: 0; property var what; function then(todo) { what = todo; restart() } onTriggered: what() }   // not Qt.callLater(), which would still call it when the page is gone
    function gone(key) { if (leaving.running) A.left(leaving.key); leaving.key = key; leaving.restart() }   // a field was left
    Timer { id: leaving; interval: 200; property string key; onTriggered: if (root.visible) A.left(key) }   // what is wrong comes below the field after the click that left it, else that would miss what moves
    readonly property int looks: one.looks || 0
    onLooksChanged: if (looks) after.then(() => { const at = {screen: diagonal, length: length, leds: leds, chip: chip}[one.look]; if (at) at.take(); else if (one.look === "lies") first.take(Qt.TabFocusReason); else feeds.look(one.look) })
    readonly property string shown: (one.id || "") + step
    onShownChanged: page.contentY = 0
    component Says: Txt { width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text }
    component Wrong: Says { property string key; visible: text !== ""; color: T.warn; text: root.errors[key] || ""; Accessible.role: Accessible.AlertMessage }
    component Part: Item {
        id: part
        property string title
        default property alias inside: rows.data
        width: parent.width; height: rows.height + 28
        Panel { anchors.fill: parent }
        Column {
            id: rows
            x: 18; y: 14; width: parent.width - 36; spacing: root.small ? 6 : 8
            Txt { visible: part.title !== ""; height: 26; size: 17; strong: true; text: part.title; Accessible.role: Accessible.Heading; Accessible.name: text }
        }
    }
    component Row2: Item {   // a name before what is not a field
        property string label
        width: parent.width; height: 34
        Txt { width: 96; height: 34; size: 14; color: T.muted; text: parent.label }
    }
    component Num: Column {   // a number, what is wrong with it, and for what nobody has to know a button that says so
        id: num
        property string key
        property alias label: field.label
        property alias say: field.say
        property alias unit: field.unit
        property alias value: field.value
        property bool open: false     // whether it can be left unknown
        function take() { field.take() }
        width: parent.width; spacing: 3
        Item { width: parent.width; height: 34
            Field { id: field; width: parent.width - (num.open ? never.width + 8 : 0); labelWidth: 100; typed: true; onEntered: t => A.tell(num.key, t); onGone: root.gone(num.key) }
            Btn { id: never; visible: num.open; anchors.right: parent.right; height: 34; size: 13; text: "I don't know"; checked: root.dark(num.key); Accessible.role: Accessible.CheckBox; Accessible.checked: checked; Accessible.name: field.say + ": " + text; hint: "The app is careful then"
                onClicked: A.tell(num.key, checked ? "" : "?") } }
        Wrong { key: num.key; visible: text !== "" && text !== (root.one.doubt || {}).text }
    }
    Row {   // where one is, and a way back
        id: way
        height: 36; spacing: 8
        Repeater { model: ["Where it lies", "Its length and LEDs", "Its power supply"]
            Btn { required property int index; required property string modelData; height: 34; size: 14; text: (index + 1) + "  " + modelData; tip: false; checked: root.step === index
                Accessible.role: Accessible.PageTab; Accessible.name: "Step " + (index + 1) + " of 3: " + modelData; Accessible.selected: checked; onClicked: root.go(index, visualFocus) } }
    }
    Scroll {
        id: page
        y: 46; width: root.width; height: root.height - y - 58; contentHeight: Math.max(left.height, right.height) + 2
        readonly property real half: (width - 10 - 14) / 2
        Column {
            id: left
            width: page.half; spacing: 12
            Part {
                visible: root.step === 0
                title: root.one.new ? "Set up the new strip" : "Set up " + (root.one.called || "")
                Says { text: (root.one.new ? "It is not lit before you press “Add it”, but for some seconds if you start a test. " : "") + "What you enter stays on this computer: nothing in the controller is changed." }
                Num { id: first; key: "name"; label: "Name"; say: "Name"; value: root.one.name || "" }
                Flow { width: parent.width; spacing: 6
                    Repeater { model: root.places.length
                        Btn { id: place; required property int index; readonly property var it: root.places[index] || ({name: "", label: ""}); height: 32; size: 14; text: it.label; checked: root.one.lies === it.name
                            Accessible.role: Accessible.RadioButton; Accessible.checked: checked; onClicked: A.tell("lies", it.name) } }
                    Btn { height: 32; size: 14; flat: true; text: "More places"; hint: "Ceiling, wall, door, window, shelf, bed, stairs and more, and your own"; onClicked: choose.active = true } }
                Loader { id: choose; active: false; visible: false; onLoaded: item.open(); sourceComponent: PlacePick { value: root.one.lies || ""; onPicked: key => A.tell("lies", key); onClosed: Qt.callLater(() => choose.active = false) } }
                Wrong { key: "lies" }
            }
            Part {
                visible: root.step === 0 && (picture.line.length > 0 || !!root.one.needs)
                StripFront { visible: !!root.one.needs; placing: false; way: visible ? root.one.front : ({}); width: parent.width; height: root.small ? 106 : 170 }
                Canvas {   // which way it runs, from its first LED, the dot, along its first side, the arrow
                    id: picture
                    readonly property var line: root.one.line || []
                    readonly property var box: root.one.box || [0, 0, 1, 1]
                    visible: !root.one.needs; width: parent.width; height: root.small ? 106 : 190
                    Accessible.role: Accessible.Graphic; Accessible.name: "How the strip runs. " + (root.one.way || "")
                    onLineChanged: requestPaint(); onBoxChanged: requestPaint(); onWidthChanged: requestPaint(); onHeightChanged: requestPaint()
                    onPaint: {
                        const c = getContext("2d"), xs = line.map(p => p[0]), ys = line.map(p => p[1])
                        c.reset()
                        if (!line.length) return
                        const x0 = Math.min(box[0], ...xs), x1 = Math.max(box[2], ...xs), y0 = Math.min(box[1], ...ys), y1 = Math.max(box[3], ...ys)
                        const by = Math.min((width - 32) / (x1 - x0), (height - 32) / (y1 - y0)), X = x => width / 2 + (x - (x0 + x1) / 2) * by, Y = y => height / 2 + (y - (y0 + y1) / 2) * by
                        c.strokeStyle = T.line; c.lineWidth = 1; c.strokeRect(X(box[0]), Y(box[1]), (box[2] - box[0]) * by, (box[3] - box[1]) * by)
                        c.strokeStyle = T.lamp; c.fillStyle = T.lamp; c.lineWidth = 3; c.lineJoin = "round"
                        c.beginPath(); line.forEach((p, i) => i ? c.lineTo(X(p[0]), Y(p[1])) : c.moveTo(X(p[0]), Y(p[1]))); c.stroke()
                        c.beginPath(); c.arc(X(line[0][0]), Y(line[0][1]), 7, 0, 2 * Math.PI); c.fill()
                        const i = line.findIndex((p, i) => i && Math.hypot(p[0] - line[i - 1][0], p[1] - line[i - 1][1]) * by > 24)   // an arrow in the middle of its first side
                        if (i < 1) return
                        const a = line[i - 1], b = line[i]
                        c.translate(X((a[0] + b[0]) / 2), Y((a[1] + b[1]) / 2)); c.rotate(Math.atan2(b[1] - a[1], b[0] - a[0]))
                        c.beginPath(); c.moveTo(12, 0); c.lineTo(-8, -9); c.lineTo(-8, 9); c.closePath(); c.fill()
                    }
                }
            }
            Part {
                visible: root.step === 1
                title: "Its length and LEDs"
                Num { id: length; key: "length"; label: "Length"; say: "Length of the strip"; unit: root.one.unit || ""; value: root.one.length || "" }
                Doubt { width: parent.width; doubt: root.one.doubt || ({}); onUse: length => A.tell("length", length) }
                Says { text: root.one.guessed ? "Once around that monitor, the most that it can be. Correct it, or the number of LEDs in all." : "Of all of it that is lit, from its first LED to its last." }
                Row2 { visible: root.asks("chipset"); label: "LED chip"
                    Choice { x: 100; width: parent.width - x; say: "LED chip"; options: root.one.chipsets || []; value: root.one.chipset || ""; onPicked: name => A.tell("chipset", name) } }
                Says { visible: root.asks("chipset"); text: root.one.chipSays || "It is in the shop's description, such as WS2812B." }
                Row2 { visible: root.asks("leds"); label: "LEDs"
                    Segment { x: 100; pad: 11; value: root.one.per || ""; options: [{name: "metre", label: "Per metre"}, {name: "all", label: "In all"}]; onPicked: name => A.tell("per", name) } }
                Num { id: leds; key: "leds"; visible: root.asks("leds"); open: true; label: " "; say: root.one.per === "all" ? "LEDs in all" : "LEDs per metre"; value: root.one.leds || "" }
                Num { key: "count"; visible: root.asks("leds") && root.one.behind === true && root.one.per === "metre" && !!root.one.count; label: "In all"; say: "LEDs in all"; value: root.one.count || "" }
            }
            Part {
                visible: root.step === 2 && root.asks("supply")
                Feeds { id: feeds; width: parent.width; part: true; topPadding: 0; bottomPadding: 0; put: (key, text) => A.tell(key, text); gone: key => root.gone(key)
                    errors: root.errors; unsure: root.one.unsure || []
                    device: ({id: root.one.id || "", name: root.one.name || "", feeds: root.one.feeds || {}, power: root.errors.volts || root.one.clash || ""}) }
            }
        }
        Column {
            id: right
            x: page.half + 14; width: page.half; spacing: 12
            Part {
                visible: root.step === 0
                id: there
                Says { visible: !!root.one.note; text: root.one.note || "" }
                Row2 { visible: root.one.behind === true; label: "Monitor"
                    Choice { x: 100; width: parent.width - x; say: "Monitor"; options: root.one.monitors || []; value: root.one.screen ? root.one.monitor : "Choose it, or enter its size"; onPicked: name => A.tell("monitor", name) } }
                Num { id: diagonal; key: "screen"; visible: root.one.behind === true; label: "Diagonal"; say: "Size of the monitor"; unit: "inches"; value: root.one.screen || "" }
                Row2 { visible: root.one.edge === true || root.one.behind === true; label: "Starts at"
                    Choice { x: 100; width: parent.width - x; say: "Starts at"; options: root.one.corners || []; value: root.one.corner || ""; onPicked: name => A.tell("corner", name) } }
                Row2 { visible: root.one.edge === true || root.one.behind === true; label: "Runs"
                    Segment { x: 100; pad: 11; value: root.one.clockwise || ""; options: [{name: "yes", label: "Clockwise"}, {name: "no", label: "The other way"}]; onPicked: name => A.tell("clockwise", name) } }
                PlaceForm { visible: !!root.one.needs; width: parent.width; fields: root.one.fields || []; onAnswered: (key, text) => A.tell("at:" + key, text)
                    errors: { const found = {}; for (const key in root.errors) if (key.startsWith("at:")) found[key.slice(3)] = root.errors[key]; return found } }
                Wall { visible: !!root.one.walled; width: parent.width; wall: ({part: root.one.walled, away: root.one.wall, unit: root.one.unit, color: root.one.wallColor, same: root.one.same, wrong: root.errors.wall}); put: (key, text) => A.tell(key, text) }
                Says { size: 14; text: root.one.lies === "" ? "It shows its profile, but has no place yet. It can be put on the desk or in the room later." : root.one.lies === "free" ? "It is put on the desk as a straight line. Bend and move it there." : root.one.lies === "keep" ? "Its place and its shape stay." : root.one.lies === "?" ? "Where does the strip lie? The light needs to know it to show the right part of a picture or a wave." : root.one.needs ? root.one.needs : root.one.behind !== true && root.one.edge !== true ? "It lies as you saved that place." : (root.one.behind ? "" : "Seen from above. ") + (root.one.way || "") + " It starts at the end where its controller is." }
            }
            Part {
                visible: root.step === 1 && root.asks("leds")
                title: "One chip lights"
                Segment { pad: 11; value: root.one["in"] || ""; options: [{name: "leds", label: "LEDs"}, {name: "size", label: "A length"}]; onPicked: name => A.tell("in", name) }
                Num { id: chip; key: "chip"; open: true; label: "So many"; say: "One chip lights"; unit: root.one["in"] === "size" ? root.one.unit || "" : "LEDs"; value: root.one.chip || "" }
                Says { text: "The LEDs that always have one color together: 1 on most 5 V strips, often 3 or more on others. The marks where the strip may be cut are that far apart." }
                Says { visible: text !== ""; size: 14; color: T.text; text: root.one.sums || "" }
                Says { visible: text !== ""; size: 14; color: T.text; text: root.one.taken || "" }
            }
            Part {
                visible: root.step === 1 && (root.one.facts || []).length > 0
                title: "What it told"
                Repeater { model: root.one.facts || []
                    Item { required property var modelData; width: parent.width; height: 24; Accessible.role: Accessible.StaticText; Accessible.name: modelData.name + ": " + modelData.value + ", from " + modelData.source
                        Txt { width: 96; height: 24; size: 14; color: T.muted; text: parent.modelData.name }
                        Txt { x: 100; width: parent.width - x; height: 24; size: 14; text: parent.modelData.value + "   from " + parent.modelData.source } } }
            }
            Part {
                visible: root.step === 2 && (root.asks("order") || root.one.last === true)
                title: "Try it"
                Says { visible: root.asks("order"); text: root.one.tests === false ? "Once it is lit, “Set up” in “Your strips” has a test for the order of its colors." : "Some strips take red, green and blue in another order. The test shows three colors, one after the other. Choose what you see." }
                Says { visible: root.asks("order") && text !== ""; text: root.one.orderSays || "" }
                Btn { visible: root.asks("order") && root.one.tests === true; text: root.one.busy === "test" ? "Showing them" : "Show the three colors"; enabled: !root.one.busy; hint: "The strip is lit for some seconds"; onClicked: A.showColors() }
                Choice { visible: root.asks("order") && root.one.tests === true; width: parent.width; say: "What I saw"; options: root.one.orders || []; value: root.one.seen || ""; onPicked: name => A.tell("seen", name) }
                Says { visible: root.asks("order") && root.one.tests === true; text: root.one.order === "RGB" ? "Colors go to it as red, green, blue." : "Colors go to it in another order now. Show them again to be sure." }
                Btn { visible: root.one.last === true; enabled: !root.one.busy; text: root.one.busy === "last" ? "Lighting it" : "Light the last LED"; hint: "Only that one is lit, for eight seconds"; onClicked: A.showLast() }
                Says { visible: root.one.last === true; text: "This shows whether the number of LEDs is right. If one before the end lights up, enter more in step 2. If none does, enter fewer." }
            }
        }
    }
    Row {
        id: foot
        y: root.height - 46; height: 38; spacing: 8
        Btn { visible: root.step > 0; text: "Back"; hint: "What you entered stays"; onClicked: root.go(root.step - 1, visualFocus) }
        Btn { visible: root.step < 2; primary: root.one.new === true; text: "Next"; onClicked: root.go(root.step + 1, visualFocus) }
        Btn { visible: root.step === 2 || root.one.new !== true; primary: true; enabled: !root.one.busy; text: root.one.busy === "setup" ? "One moment" : root.one.new ? "Add it" : "Save"; onClicked: A.finish() }
        Btn { text: "Cancel"; hint: root.one.new ? "Nothing of it is kept" : "It stays as it was"; onClicked: A.fillNothing() }
        Txt { height: 36; leftPadding: 8; width: root.width - x - 10; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: D.message && D.messageIsTrouble ? D.message : ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    }
}

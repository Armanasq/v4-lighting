import QtQuick
// A strip is described, see plan.py: before it is lit for the first time, or later. Every answer goes to the window at once, and only the last button
// adds the strip or saves.
Scroll {
    id: root
    property bool wide
    property var one: ({})
    readonly property real half: wide ? (width - 10 - 16) / 2 : width - 10
    readonly property var places: one.places || []
    function asks(what) { return (one.asks || []).indexOf(what) >= 0 }
    readonly property string shown: one.id || ""
    onShownChanged: contentY = 0
    contentHeight: (wide ? Math.max(left.height, right.height) : left.height + 12 + right.height) + 8
    component Says: Txt { width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text }
    component Part: Item {
        id: part
        property string title
        default property alias inside: rows.data
        width: parent.width; height: rows.height + 28
        Panel { anchors.fill: parent }
        Column {
            id: rows
            x: 18; y: 14; width: parent.width - 36; spacing: 8
            Txt { visible: part.title !== ""; height: 26; size: 17; strong: true; text: part.title; Accessible.role: Accessible.Heading; Accessible.name: text }
        }
    }
    component Row2: Item {   // a name before what is not a field
        property string label
        width: parent.width; height: 36
        Txt { width: 110; height: 36; size: 14; color: T.muted; text: parent.label }
    }
    component Num: Field { width: parent.width; labelWidth: 114; typed: true }
    Column {
        id: left
        width: root.half; spacing: 12
        Part {
            title: root.one.new ? "Set up the new strip" : "Set up " + (root.one.called || "")
            Says { size: 14; text: root.one.new ? "It is not lit before you press “Add it”, but for some seconds if you start a test. What you enter stays on this computer: nothing in the controller is changed." : "What you enter stays on this computer: nothing in the controller is changed." }
            Num { label: "Name"; value: root.one.name || ""; onEntered: t => A.tell("name", t) }
            Repeater { model: root.one.facts || []
                Item { required property var modelData; width: parent.width; height: 38; Accessible.role: Accessible.StaticText; Accessible.name: modelData.name + ": " + modelData.value + ", from " + modelData.source
                    Txt { width: 110; height: 22; size: 14; color: T.muted; text: parent.modelData.name }
                    Txt { x: 114; width: parent.width - x; height: 22; size: 14; text: parent.modelData.value }
                    Txt { x: 114; y: 20; width: parent.width - x; height: 16; size: 12; color: T.muted; text: "From " + parent.modelData.source } } }
        }
        Part {
            title: "Where it lies"
            Flow { width: parent.width; spacing: 6
                Repeater { model: root.places.length
                    Btn { required property int index; readonly property var place: root.places[index] || ({name: "", label: ""}); height: 32; size: 14; text: place.label; checked: root.one.lies === place.name
                        Accessible.role: Accessible.RadioButton; Accessible.checked: checked; onClicked: A.tell("lies", place.name) } }
                Btn { height: 32; size: 14; flat: true; text: "More places"; hint: "Ceiling, wall, door, window, shelf, bed, stairs and more, and your own"; onClicked: choose.active = true } }
            Loader { id: choose; active: false; visible: false; onLoaded: item.open(); sourceComponent: PlacePick { value: root.one.lies || ""; onPicked: key => A.tell("lies", key); onClosed: Qt.callLater(() => choose.active = false) } }
            StripFront { visible: !!root.one.needs; placing: false; way: visible ? root.one.front : ({}); width: parent.width; height: 210 }
            PlaceForm { visible: !!root.one.needs; topPadding: 10; width: parent.width; fields: root.one.fields || []; onAnswered: (key, text) => A.tell("at:" + key, text) }
            Says { visible: !!root.one.note; size: 14; text: root.one.note || "" }
            Row2 { visible: root.one.behind === true; label: "Monitor"
                Choice { x: 114; width: parent.width - x; say: "Monitor"; options: root.one.monitors || []; value: root.one.screen ? root.one.monitor : "Choose it, or enter its size"; onPicked: name => A.tell("monitor", name) } }
            Num { visible: root.one.behind === true; label: "Diagonal"; say: "Size of the monitor"; unit: "inches"; value: root.one.screen || ""; onEntered: t => A.tell("screen", t) }
            Row2 { visible: root.one.edge === true || root.one.behind === true; label: "Starts at"
                Choice { x: 114; width: parent.width - x; say: "Starts at"; options: root.one.corners || []; value: root.one.corner || ""; onPicked: name => A.tell("corner", name) } }
            Row2 { visible: root.one.edge === true || root.one.behind === true; label: "Runs"
                Segment { x: 114; pad: 11; value: root.one.clockwise || ""; options: [{name: "yes", label: "Clockwise"}, {name: "no", label: "The other way"}]; onPicked: name => A.tell("clockwise", name) } }
            Says { size: 14; text: root.one.lies === "" ? "It shows its profile, but has no place yet. It can be put on the desk or in the room later." : root.one.lies === "free" ? "It is put on the desk as a straight line. Bend and move it there." : root.one.lies === "keep" ? "Its place and its shape stay." : root.one.lies === "?" ? "Choose one." : root.one.needs ? root.one.needs : root.one.behind !== true && root.one.edge !== true ? "It lies as you saved that place." : (root.one.behind ? "" : "Seen from above. ") + (root.one.way || "") + " It starts at the end where its controller is." }
            Wall { visible: !!root.one.walled; width: parent.width; wall: ({part: root.one.walled, away: root.one.wall, unit: root.one.unit, color: root.one.wallColor}); put: (key, text) => A.tell(key, text) }
            Canvas {   // which way it runs, from its first LED, the dot, along its first side, the arrow
                id: picture
                readonly property var line: root.one.line || []
                readonly property var box: root.one.box || [0, 0, 1, 1]
                visible: line.length > 0; width: parent.width; height: 190
                Accessible.role: Accessible.Graphic; Accessible.name: "How the strip runs. " + (root.one.way || "")
                onLineChanged: requestPaint(); onBoxChanged: requestPaint(); onWidthChanged: requestPaint()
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
    }
    Column {
        id: right
        x: root.wide ? root.half + 16 : 0; y: root.wide ? 0 : left.height + 12; width: root.half; spacing: 12
        Part {
            title: "The strip"
            Num { label: "Length"; say: "Length of the strip"; unit: root.one.unit || ""; value: root.one.length || ""; onEntered: t => A.tell("length", t) }
            Doubt { width: parent.width; doubt: root.one.doubt || ({}); onUse: length => A.tell("length", length) }
            Says { text: root.one.guessed ? "Once around that monitor, the most that it can be. Correct it, or the number of LEDs below: a strip lies a little inside the edge." : "Of all of it that is lit, from its first LED to its last." }
            Row2 { visible: root.asks("chipset"); label: "LED chip"
                Choice { x: 114; width: parent.width - x; say: "LED chip"; options: root.one.chipsets || []; value: root.one.chipset || ""; onPicked: name => A.tell("chipset", name) } }
            Says { visible: root.asks("chipset"); text: root.one.chipSays || "It is in the shop's description, such as WS2812B." }
            Row2 { visible: root.asks("leds"); label: "LEDs"
                Segment { x: 114; pad: 11; value: root.one.per || ""; options: [{name: "metre", label: "Per metre"}, {name: "all", label: "In all"}]; onPicked: name => A.tell("per", name) } }
            Num { visible: root.asks("leds"); label: " "; say: root.one.per === "all" ? "LEDs in all" : "LEDs per metre"; unit: root.one.per === "all" ? "LEDs" : "LEDs per metre"; value: root.one.leds || ""; onEntered: t => A.tell("leds", t) }
            Row2 { visible: root.asks("leds"); label: "One chip lights"
                Segment { x: 114; pad: 11; value: root.one["in"] || ""; options: [{name: "leds", label: "LEDs"}, {name: "size", label: "A length"}]; onPicked: name => A.tell("in", name) } }
            Num { visible: root.asks("leds"); label: " "; say: "One chip lights"; unit: root.one["in"] === "size" ? root.one.unit || "" : "LEDs"; value: root.one.chip || ""; onEntered: t => A.tell("chip", t) }
            Says { visible: root.asks("leds"); text: "The LEDs that always have one color together: 1 on most 5 V strips, often 3 or more on others. The marks where the strip may be cut are that far apart." }
            Num { visible: root.asks("leds") && root.one.behind === true && root.one.per === "metre" && !!root.one.count; label: "LEDs in all"; unit: "LEDs"; value: root.one.count || ""; onEntered: t => A.tell("count", t) }
            Says { visible: text !== ""; size: 14; color: T.text; text: root.one.sums || "" }
            Btn { visible: root.one.last === true; enabled: !root.one.busy; text: root.one.busy === "last" ? "Lighting it" : "Light the last LED"; hint: "Only that one is lit, for eight seconds"; onClicked: A.showLast() }
            Says { visible: root.one.last === true; text: "This shows whether the number is right. If an LED before the end lights up, enter more. If none does, enter fewer." }
        }
        Part {
            visible: root.asks("supply")
            Feeds { width: parent.width; part: true; topPadding: 0; bottomPadding: 0; put: (key, text) => A.tell(key, text)
                device: ({id: root.one.id || "", name: root.one.name || "", feeds: root.one.feeds || {}, power: root.one.clash || ""}) }
        }
        Part {
            visible: root.asks("order")
            title: "The colors"
            Says { size: 14; text: "The LEDs of some strips take red, green and blue in another order. The test shows three colors, one after the other. Choose what you see." }
            Says { visible: text !== ""; text: root.one.orderSays || "" }
            Btn { visible: root.one.tests === true; text: root.one.busy === "test" ? "Showing them" : "Show the three colors"; enabled: !root.one.busy; hint: "The strip is lit for some seconds"; onClicked: A.showColors() }
            Choice { visible: root.one.tests === true; width: parent.width; say: "What I saw"; options: root.one.orders || []; value: root.one.seen || ""; onPicked: name => A.tell("seen", name) }
            Says { text: root.one.tests === false ? "This comes once it is lit: then “Set up” in “Your strips” has the test." : root.one.order === "RGB" ? "Colors go to it as red, green, blue." : "Colors go to it in another order now. Show them again to be sure." }
        }
        Part {
            Says { visible: text !== ""; size: 14; color: T.warn; text: D.message && D.messageIsTrouble ? D.message : "" }
            Row { spacing: 8
                Btn { primary: true; enabled: !root.one.busy; text: root.one.busy === "setup" ? "One moment" : root.one.new ? "Add it" : "Save"; onClicked: A.finish() }
                Btn { text: "Cancel"; hint: root.one.new ? "Nothing of it is kept" : "It stays as it was"; onClicked: A.fillNothing() } }
        }
    }
}

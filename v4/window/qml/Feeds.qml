import QtQuick
// What only the user knows about what feeds a strip, see devices/power.py. Short once all is answered.
Column {
    id: root
    property var device
    readonly property var its: device.feeds || ({})
    property bool part: false   // of setting it up: all of it is open, and the length is asked elsewhere
    property var errors: ({})   // {key: what is wrong with that answer}
    property var unsure: []     // of which answers the user has said not to know them, where they can say it: in the setup
    property var gone: key => {}   // the field of this answer was left
    function take(reason) { volts.children[0].children[0].forceActiveFocus(Qt.TabFocusReason) }
    function look(key) { if (key === "volts") take(); else if (key === "amps") amperes.take() }
    property var put: (key, text) => D.setFeed(root.device.id, key, text)
    readonly property bool counts: its.strip === true && its.volts !== "5"   // the watts of a seller. At 5 V the LEDs are counted instead
    readonly property var doubt: part ? {} : its.doubt || {}
    readonly property var odd: its.odd || []
    readonly property bool asks: part || !!doubt.text || odd.length > 0 || !its.volts || !its.amps || !its.plug || its.strip && !its.length
    property bool open: false
    property bool sized: true   // whether it asks for the length too
    spacing: 7; topPadding: 8; bottomPadding: 12
    onDeviceChanged: if (was !== device.id) { was = device.id || ""; open = false }
    property string was
    component Wrong: Says { visible: text !== ""; color: T.warn; Accessible.role: Accessible.AlertMessage }
    component Says: Txt { width: root.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Item { width: parent.width; height: 28
        Txt { height: 28; text: "Power supply"; size: 15; strong: true }
        Btn { visible: !root.asks; anchors.right: parent.right; height: 28; size: 13; flat: true; text: root.open ? "Done" : "Change"; hint: "What feeds " + root.device.name; onClicked: root.open = !root.open } }
    Says { visible: text !== ""; size: 14; color: T.warn; text: root.device.power || "" }
    Says { visible: !root.asks && !root.open; size: 14
        text: root.its.volts + " V, " + root.its.amps + " A" + (root.counts && root.its.watts ? ", " + root.its.watts + " W per metre" : "") + (root.its.strip ? ", " + K.typed(root.its.length) + " " + K.unit : "") }
    Says { visible: !root.asks && !root.open && text !== ""; text: root.its.tells || "" }
    Column {
        visible: root.asks || root.open; width: parent.width; spacing: 7
        Says { text: "The app dims the strip to what you enter. That helps against a supply that is too small, but the app measures nothing. What is empty counts as little." }
        Item { width: parent.width; height: 34
            Txt { height: 34; size: 14; color: T.muted; text: "Supply" }
            Segment { id: volts; anchors.right: parent.right; pad: 9; size: 13; value: root.unsure.indexOf("volts") >= 0 ? "?" : root.its.volts || ""; onPicked: n => root.put("volts", n)
                options: [{name: "5", label: "5 V"}, {name: "12", label: "12 V"}, {name: "24", label: "24 V"}].concat(root.part ? [{name: "?", label: "I don't know", say: "Volts of the supply: I don't know"}] : []) } }
        Item { width: parent.width; height: 34
            Btn { id: never; visible: root.part; anchors.right: parent.right; height: 34; size: 13; text: "I don't know"; checked: root.unsure.indexOf("amps") >= 0; Accessible.role: Accessible.CheckBox; Accessible.checked: checked; Accessible.name: "Amperes of the supply: " + text; hint: "The app is careful then"
                onClicked: root.put("amps", checked ? "" : "?") }
        Field { id: amperes; width: parent.width - (root.part ? never.width + 8 : 0); onGone: Qt.callLater(root.gone, "amps"); label: "Its amperes"; say: "Amperes of the supply"; unit: "A"; value: root.its.amps || ""; onEntered: t => root.put("amps", t) } }
        Wrong { text: root.errors.amps || "" }
        Repeater { model: root.odd.length
            Column { id: again; required property int index; readonly property var one: root.odd[index] || ({}); width: root.width; spacing: 6
                Says { size: 14; color: T.text; text: again.one.text || "" }
                Row { spacing: 8
                    Btn { height: 32; size: 14; text: again.one.button || ""; onClicked: root.put(again.one.put, again.one["with"]) }
                    Btn { visible: !!again.one.other; height: 32; size: 14; text: again.one.other || ""; hint: "Enter what is on its label"; onClicked: amperes.take() } } } }
        Field { visible: root.sized && root.its.strip === true && !root.part; width: parent.width; label: "Its length"; say: "Length of the strip"; unit: K.unit; value: root.its.length && K.unit ? K.typed(root.its.length) : ""; onEntered: t => { K.select([root.device.id], "only"); K.setNumber("length", t) } }
        Doubt { width: parent.width; doubt: root.doubt; onUse: length => { K.select([root.device.id], "only"); K.setNumber("length", length) } }
        Says { visible: (root.its.length || 0) > 2500; text: "Feed it from both ends." }
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; text: "Does the strip get its power through the controller's small plug?" }
        Segment { pad: 9; size: 13; value: root.its.plug || "?"; options: [{name: "yes", label: "Yes"}, {name: "no", label: "No"}, {name: "?", label: "I don't know"}]; onPicked: n => root.put("plug", n === "?" ? "" : n) }
        Says { visible: root.its.plug !== "no"; text: "A small plug carries 3 A. Feed the strip directly from the supply." }
        Says { visible: text !== ""; size: 14; color: T.text; text: root.its.tells || "" }
        Field { visible: root.counts || root.its.strip === true && !!root.its.watts; width: parent.width; label: "If you know it"; say: "What the strip takes"; unit: "W per metre"; value: root.its.watts || ""; onEntered: t => root.put("watts", t) }
        Wrong { text: root.errors.watts || "" }
        Says { visible: root.counts; text: "Only if the shop's description has it: the watts for one metre, not for the whole roll. Without it the app takes the most that such a strip can take. For 9 to 10, write 10." }
        Says { text: "Take a strip off its reel before it is lit." }
    }
}

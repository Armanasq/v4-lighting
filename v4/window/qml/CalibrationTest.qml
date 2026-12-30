import QtQuick
// The test that runs now, or else the next one that is worth its time.
Item {
    id: root
    readonly property var now: M.session
    readonly property var step: now.step || {}
    readonly property string kind: !now.id ? "" : now.done ? "done" : step.kind || ""
    readonly property var next: M.next
    function minutes(n) { return "About " + n + (n === 1 ? " minute" : " minutes") }
    readonly property real needs: before.height + 40   // while no test runs
    onKindChanged: if (kind === "tap") { field.forceActiveFocus(); root.Window.window.requestActivate() }
    Panel { anchors.fill: parent; lit: root.now.id !== "" }
    Column {                                 // before a test
        id: before
        visible: root.kind === ""; x: 22; y: 20; width: parent.width - 44; spacing: 12
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 20; strong: true; text: root.next.id ? root.next.title : "Nothing is due" }
        Txt { visible: root.next.id !== undefined; width: parent.width; wrapMode: Text.WordWrap; size: 16; color: T.lamp; text: root.minutes(root.next.minutes) + (root.next.kind === "taps" ? ". Look at " + root.next.name + " all the time, not at this window." : ".") }
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 15; color: T.muted; text: root.next.id ? root.next.does + "." : "A test is worth its time only if a light looks late or too bright next to the others." }
        Txt { visible: !!root.next.reason; width: parent.width; wrapMode: Text.WordWrap; size: 15; color: T.warn; text: (root.next.reason || "") + "." }
        Btn { visible: root.next.id !== undefined; primary: true; height: 44; size: 16; text: "Start now"; hint: root.next.title || ""; onClicked: M.start(root.next.id) }
        Txt { visible: !!root.now.trouble; width: parent.width; wrapMode: Text.WordWrap; size: 15; color: T.warn; text: root.now.trouble || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    }
    Txt { id: head; visible: root.kind !== ""; x: 22; y: 18; width: parent.width - 44; size: 18; strong: true; text: root.now.title || ""; height: 26 }
    Item {                                   // tapping: the whole field flashes, to be seen from the corner of the eye
        id: field
        property color ink: root.step.ink ? "#" + root.step.ink.toString(16).padStart(6, "0") : T.lamp
        readonly property color letters: light.opacity > .4 ? "#101217" : T.text
        readonly property bool hears: activeFocus && Window.active
        visible: root.kind === "tap"; x: 16; y: 54; width: parent.width - 32; height: parent.height - 54 - 70
        function press() { if (M.tap()) flash.restart() }
        activeFocusOnTab: true
        Accessible.role: Accessible.Button; Accessible.focusable: true; Accessible.onPressAction: press()
        Accessible.name: "Press when it is at its most " + root.step.color + ", " + root.step.have + " of " + root.step.of
        Keys.onPressed: e => { if (!e.isAutoRepeat) press(); e.accepted = true }
        Rectangle { anchors.fill: parent; radius: 12; color: Qt.darker(field.ink, 5); border.width: field.hears ? 3 : 1; border.color: field.ink }
        Rectangle { id: light; anchors.fill: parent; radius: 12; color: Qt.lighter(field.ink, 1.3); opacity: 0
            SequentialAnimation { id: flash; PropertyAction { target: light; property: "opacity"; value: 1 } PauseAnimation { duration: 120 } NumberAnimation { target: light; property: "opacity"; to: 0; duration: 420 } } }
        Column {
            visible: field.hears; anchors.centerIn: parent; width: parent.width - 32; spacing: 12
            Txt { color: field.letters; width: parent.width; horizontalAlignment: Text.AlignHCenter; size: 26; strong: true; text: "At its most " + root.step.color }
            Txt { color: field.letters; width: parent.width; horizontalAlignment: Text.AlignHCenter; size: 64; strong: true; text: root.step.have + " of " + root.step.of }
            Txt { color: field.letters; width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; size: 17; text: "Press any key, or click here" }
            Txt { color: field.letters; width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; size: 15; text: "Look at " + root.now.name + ", not at this window. Missed one? Just go on." }
            Txt { color: field.letters; width: parent.width; horizontalAlignment: Text.AlignHCenter; size: 15; text: "Color " + root.step.number + " of " + root.step.count }
            Txt { color: field.letters; visible: !!(root.now.result || []).length; width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; size: 14; text: (root.now.result || [])[0] || "" }
        }
        Txt { visible: !field.hears; anchors.centerIn: parent; width: parent.width - 32; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; size: 34; strong: true; color: T.warn; text: "Click here first. Your keys go somewhere else now."; Accessible.role: Accessible.StaticText; Accessible.name: text }
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onPressed: { if (field.hears) field.press(); else { field.forceActiveFocus(Qt.MouseFocusReason); field.Window.window.requestActivate() } } }
    }
    Column {                                 // by eye, with the slider, or with numbers
        visible: ["eye", "slider", "numbers"].indexOf(root.kind) >= 0; x: 22; y: 56; width: parent.width - 44; spacing: 14
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 16; text: (root.step.text || "") + "." }
        Grid {
            visible: root.kind === "eye"; columns: 2; spacing: 10
            Repeater {
                model: root.kind === "eye" ? 4 : 0
                Btn {
                    required property int index
                    readonly property real by: (index % 2 ? -1 : 1) * (root.step.steps || [50, 400])[index < 2 ? 0 : 1]
                    width: (root.width - 54) / 2; height: 54; size: 16; text: (index % 2 ? "Later" : "Earlier") + (index < 2 ? ", a little" : ", a lot"); hint: "By " + Math.abs(by) + " ms"; onClicked: M.answer(by)
                }
            }
        }
        Txt { visible: root.kind === "eye"; size: 15; color: T.muted; text: !root.step.value ? "Not moved yet" : "The others are now " + Math.abs(root.step.value) + " ms " + (root.step.value > 0 ? "earlier" : "later") + " than at the start" }
        Fader { visible: root.kind === "slider"; width: parent.width; from: root.step.low || 0; to: root.step.high || 1; stepSize: 10; value: root.step.value || 0; say: "Sent earlier"; onChanged: v => M.answer(v) }
        Txt { visible: root.kind === "slider"; size: 22; strong: true; text: (root.step.value || 0) + " ms " }
        Repeater {
            id: fields
            function typed() { const all = {}; for (let i = 0; i < count; i++) all[itemAt(i).about.name] = itemAt(i).own; return all }
            model: root.kind === "numbers" ? root.step.fields.length : 0
            Field {
                required property int index
                readonly property var about: (root.step.fields || [])[index] || {name: "", label: "", unit: "", value: null}
                property string own: "" + (about.value ?? "")
                width: root.width - 44; labelWidth: 190; label: about.label; unit: about.unit; value: own
                onEntered: t => own = t
            }
        }
        Txt { visible: !!root.now.trouble; width: parent.width; wrapMode: Text.WordWrap; size: 15; color: T.warn; text: root.now.trouble || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
        Btn { primary: true; height: 44; size: 16; text: root.kind === "eye" ? "They are together now" : root.kind === "slider" ? "Keep it" : "Save"; onClicked: if (root.kind === "numbers") M.answerNumbers(fields.typed()); else M.finish() }
    }
    Column {                                 // what came out
        visible: root.kind === "done"; x: 22; y: 56; width: parent.width - 44; spacing: 12
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 16; strong: true; color: root.now.good ? T.lamp : T.warn; text: root.now.good ? "Done, and saved" : "That did not work" }
        Repeater {
            model: (root.now.result || []).length
            Txt { required property int index; width: root.width - 44; wrapMode: Text.WordWrap; size: index ? 15 : 20; strong: !index; color: index ? T.muted : T.text; text: (root.now.result || [])[index] + "."; Accessible.role: Accessible.StaticText; Accessible.name: text }
        }
        Row { spacing: 8
            Btn { primary: true; height: 40; text: "Keep it"; onClicked: M.stop() }
            Btn { height: 40; text: "Again"; onClicked: M.start(root.now.id) }
        }
    }
    Btn { visible: root.kind !== "" && root.kind !== "done"; x: 22; y: parent.height - 54; height: 38; sign: "x"; text: "Stop"; hint: "Escape does it too. What is finished is kept"; focusPolicy: Qt.TabFocus; onClicked: M.stop() }
}

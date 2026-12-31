import QtQuick
// One lit device in the list of the page Gear: how it looks, its brightness, whether it goes with the others, and what there is to know. A click opens it.
Item {
    id: root
    property var device
    property var page                     // has `pointed`
    readonly property int shown: device.own && device.own.brightness >= 0 ? device.own.brightness : device.brightness   // its own effect has a brightness of its own
    readonly property bool alone: device.mode === "own" && !device.own     // it does not follow the profile that is chosen above, which must not be missed
    readonly property bool dimmed: device.state === "Lit" && !!device.power && !device.note   // a click opens the page, where the questions are
    readonly property bool waits: !!device.waits && device.state === "Lit" && !dimmed && !device.note
    readonly property bool still: !waits && device.slow && device.state === "Lit" && !dimmed && !device.note   // a note: another program lights it too
    readonly property bool wrong: dimmed || !!device.note || device.state !== "Lit" && device.state !== "Connecting"
    readonly property bool unsaid: !!device.hint   // it was added before the app asked for this
    readonly property string why: waits ? device.waits : still ? "One still picture, as " + device.because + (device.keeps === "unknown" ? ". Its page can change that" : "") : dimmed ? device.power : device.state !== "Lit" ? device.state : device.note
    readonly property string how: alone || device.own || device.dark ? "" : device.leads ? device.leads : device.runs ? "With the desk, own pace" : device.mode === "mirror" ? "Mirrors the keyboard" : ""
    readonly property bool free: !device.own && !alone && !device.dark
    readonly property real low: Math.max(0, called.height - 26)   // a long name takes two lines
    height: 78 + low + (more.visible ? more.height + 10 : 0)
    Rectangle { anchors.fill: parent; anchors.margins: 1; radius: 10; color: root.page && root.page.pointed === root.device.id ? "#16ffffff" : "transparent"; border.width: over.activeFocus ? 2 : 0; border.color: T.lamp }
    HoverHandler { id: beside; onHoveredChanged: if (root.page) root.page.pointed = hovered ? root.device.id : root.page.pointed === root.device.id ? "" : root.page.pointed }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: D.open(root.device.id) }
    Rectangle {
        id: over
        x: 10; y: 9; width: 86; height: 60; radius: 8; color: "#07080a"; border.width: 1; border.color: "#24ffffff"; clip: true
        activeFocusOnTab: true
        function go() { window.last = root.device.id; D.open(root.device.id) }
        Keys.onReturnPressed: go(); Keys.onEnterPressed: go(); Keys.onSpacePressed: go()
        Component.onCompleted: if (window.last && window.last === root.device.id) { window.last = ""; Qt.callLater(() => over.forceActiveFocus(Qt.TabFocusReason)) }
        Component.onDestruction: if (activeFocus) window.last = root.device.id   // no lights are known while the service hangs: the next row takes over
        Accessible.role: Accessible.Button; Accessible.name: "Open " + root.device.name; Accessible.focusable: true; Accessible.onPressAction: D.open(root.device.id)
        Portrait { anchors.fill: parent; number: root.device.number; aside: 9; glow: root.device.away ? 0 : .5; most: .5; lying: { const now = Y.now, how = root.device.kind === "Strip" ? Y.lying(root.device.id) : {}; return how.thing ? how : null } }
    }
    Name { id: called; device: root.device; size: 17; height: Math.max(26, implicitHeight); x: 108; y: 8; plain: true; wraps: true; near: beside.hovered; width: parent.width - x - (stop.visible ? 50 : 14) - (facts.visible ? facts.implicitWidth + 8 : 0) }
    Txt { id: facts; visible: root.device.charge !== "" || root.device.state === "Connecting"; anchors.right: parent.right; anchors.rightMargin: stop.visible ? 50 : 14; y: 8; height: 26; size: 14; color: T.muted; text: root.device.state === "Connecting" ? root.device.state : root.device.charge; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Btn { id: stop; visible: root.device.switch === true; anchors.right: parent.right; anchors.rightMargin: 14; y: 8; width: 30; height: 28; sign: "power"; iconSize: 15; checked: true; hint: "Switch " + root.device.name + " off" + root.device.back; onClicked: D.switchOn(root.device.id, false) }
    Row {
        x: 108; y: 39 + root.low; height: 30; spacing: 8
        Icon { name: "sun"; ink: T.muted; anchors.verticalCenter: parent.verticalCenter }
        Fader { width: root.width - 108 - 26 - 54 - 12 - 36; height: 30; from: 0; to: 100; stepSize: 1; value: root.shown; say: "Brightness of " + root.device.name; enabled: !root.device.own || root.device.own.brightness >= 0; onChanged: (v, drag) => root.device.own ? D.setOwnNumber(root.device.id, "brightness", v, drag) : D.setDeviceBrightness(root.device.id, v, drag) }
        Txt { width: 46; height: 30; text: root.shown + " %"; strong: true; horizontalAlignment: Text.AlignRight }
        Btn { visible: root.free; width: 30; height: 30; flat: true; sign: "link"; iconSize: 16; hint: "It shows the profile chosen above. A click gives it one of its own"; Accessible.role: Accessible.CheckBox; Accessible.name: root.device.name + " with the desk"; Accessible.checked: true; onClicked: D.setMode(root.device.id, "own") }
    }
    Column {   // only what is not as usual
        id: more
        x: 108; y: 74 + root.low; width: parent.width - x - 14; spacing: 8
        visible: root.why !== "" && root.device.state !== "Connecting" || root.how !== "" || !root.free || root.unsaid
        Row { visible: root.alone; spacing: 8; Accessible.role: Accessible.StaticText; Accessible.name: "Profile of its own"
            Icon { name: "unlink"; size: 15; ink: T.lamp; anchors.verticalCenter: parent.verticalCenter }
            Txt { height: 20; size: 14; strong: true; color: T.lamp; text: "Profile of its own" } }
        Txt { visible: root.alone; leftPadding: 23; width: parent.width; size: 14; color: T.muted; wrapMode: Text.WordWrap; text: root.device.look }
        Row { visible: root.why !== "" && root.device.state !== "Connecting"; spacing: 8; Accessible.role: Accessible.StaticText; Accessible.name: why.text
            Icon { y: 2; name: root.wrong ? "triangle-alert" : root.waits ? "music" : "info"; size: 15; ink: root.wrong ? T.warn : T.muted }
            Txt { id: why; width: more.width - 23; size: 14; wrapMode: Text.WordWrap; color: root.wrong ? T.warn : T.muted; text: root.why } }
        Row { visible: root.unsaid; spacing: 8; Accessible.role: Accessible.StaticText; Accessible.name: hint.text
            Icon { y: 2; name: "info"; size: 15; ink: T.muted }
            Txt { id: hint; width: more.width - 23; size: 14; wrapMode: Text.WordWrap; color: T.muted; text: root.device.hint || "" } }
        Flow { visible: root.unsaid; width: parent.width; spacing: 8
            Btn { visible: root.device.upright === true; height: 32; size: 14; text: "Under the desk, upright behind"; Accessible.name: text + ": " + root.device.name; hint: "Its start and its direction stay"; onClicked: Y.sayUpright(root.device.id, true) }
            Btn { visible: root.device.upright === true; height: 32; size: 14; text: "All of it is below"; Accessible.name: text + ": " + root.device.name; hint: "It stays as it is"; onClicked: Y.sayUpright(root.device.id, false) }
            Btn { height: 32; size: 14; text: "Set up"; Accessible.name: "Set up " + root.device.name; hint: "Its LEDs, supply and place"; onClicked: { window.go("adding"); A.describe(root.device.id) } } }
        Txt { visible: root.how !== ""; width: parent.width; size: 14; color: T.muted; text: root.how; Accessible.role: Accessible.StaticText; Accessible.name: text }
        Btn { visible: !!root.device.own && !root.device.dark; height: 32; size: 14; sign: "undo-2"; iconSize: 16; text: "Follow the profile"; hint: root.device.name + " runs an effect of its own and ignores the profile"; onClicked: D.setOwn(root.device.id, "") }
        Btn { visible: root.device.dark === true; height: 32; size: 14; sign: "power"; iconSize: 16; text: "Switch it on"; hint: root.device.name + " was switched off on the Desk page"; onClicked: D.lightOnDesk(root.device.id) }
        Btn { visible: root.alone && !root.device.dark; height: 32; size: 14; sign: "link"; iconSize: 16; text: "With the others again"; Accessible.name: root.device.name + ", with the others again"; hint: root.device.name + " shows the chosen profile again"; onClicked: D.setMode(root.device.id, "flow") }
    }
    Rectangle { x: 108; width: parent.width - x - 12; height: 1; y: parent.height - 1; color: "#14ffffff" }
}

import QtQuick
Item {
    id: root
    property var device
    readonly property int shown: device.own && device.own.brightness >= 0 ? device.own.brightness : device.brightness   // its own effect has a brightness of its own
    Panel { anchors.fill: parent; lit: over.containsMouse || over.activeFocus }
    Item {
        id: picture
        x: 1; y: 1; width: parent.width - 2; height: parent.height - 154
        clip: true  // no mask: a layer here made the window draw every picture twice
        Rectangle { anchors.fill: parent; color: "#0b0c10"; topLeftRadius: 11; topRightRadius: 11 }
        DeviceView {
            anchors.centerIn: parent; number: root.device.number; glow: .95; fill: .12
            mm: shape ? Math.min((picture.width - 96) / shape.width, (picture.height - 76) / shape.height, 2.4) : 1
            scale: over.containsMouse ? 1.025 : 1; Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
        }
    }
    readonly property bool alone: device.mode === "own" && !device.own
    Rectangle {   // it does not follow the profile that is chosen above, which must not be missed
        visible: root.alone; z: 2; x: 14; y: 14; width: Math.min(apart.implicitWidth + 46, root.width - (stop.visible ? 78 : 28)); height: 30; radius: 15; color: "#e6101217"; border.width: 1; border.color: T.lamp
        Accessible.role: Accessible.StaticText; Accessible.name: apart.text
        Icon { x: 11; anchors.verticalCenter: parent.verticalCenter; name: "unlink"; size: 15; ink: T.lamp }
        Txt { id: apart; x: 34; width: parent.width - 46; height: parent.height; size: 14; strong: true; color: T.lamp; text: "Profile of its own" }
    }
    readonly property bool dimmed: device.state === "Lit" && !!device.power && !device.note   // a click opens the page, where the questions are
    readonly property bool still: device.slow && device.state === "Lit" && !dimmed && !device.note   // a note: another program lights it too
    Rectangle {   // why it shows something else now, in full
        visible: root.still || root.dimmed || !!root.device.note || root.device.state !== "Lit" && root.device.state !== "Connecting"; z: 2; x: 14; y: picture.height - height - 12; width: Math.min(why.implicitWidth + 46, root.width - 28); height: why.height + 12; radius: 9; color: "#f0101217"; border.width: 1; border.color: root.still ? T.line : T.warn
        Accessible.role: Accessible.StaticText; Accessible.name: why.text
        Icon { x: 11; anchors.verticalCenter: parent.verticalCenter; name: root.still ? "info" : "triangle-alert"; size: 15; ink: root.still ? T.muted : T.warn }
        Txt { id: why; x: 34; y: 6; width: root.width - 28 - 46; size: 14; wrapMode: Text.WordWrap; color: root.still ? T.text : T.warn; text: root.still ? "One still picture, as " + root.device.because + (root.device.keeps === "unknown" ? ". Its page can change that" : "") : root.dimmed ? root.device.power : root.device.state !== "Lit" && root.device.state !== "Connecting" ? root.device.state : root.device.note }
    }
    Btn { id: stop; visible: root.device.switch === true; z: 2; anchors.right: parent.right; anchors.margins: 12; y: 12; width: 36; sign: "power"; checked: true; hint: "Switch " + root.device.name + " off" + root.device.back; onClicked: D.switchOn(root.device.id, false) }
    MouseArea {
        id: over
        anchors.fill: picture; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; activeFocusOnTab: true
        onClicked: D.open(root.device.id)
        function go() { window.last = root.device.id; D.open(root.device.id) }
        Keys.onReturnPressed: go(); Keys.onEnterPressed: go(); Keys.onSpacePressed: go()
        Component.onCompleted: if (window.last && window.last === root.device.id) { window.last = ""; Qt.callLater(() => over.forceActiveFocus(Qt.TabFocusReason)) }
        Component.onDestruction: if (activeFocus) window.last = root.device.id   // no lights are known while the service hangs: the next card takes over
        Accessible.role: Accessible.Button; Accessible.name: "Open " + root.device.name; Accessible.focusable: true; Accessible.onPressAction: D.open(root.device.id)
    }
    Item {
        x: 20; y: picture.height + 12; width: parent.width - 40; height: 132
        Name { device: root.device; size: 22; height: 28; width: parent.width * .52 }
        Txt { id: facts; y: 28; text: [root.device.kind, root.device.link, root.device.charge].filter(t => t).join("  ·  "); size: 14; color: T.muted; height: 20 }
        Txt { x: facts.width; y: 28; visible: root.device.state === "Connecting"; text: "  ·  " + root.device.state; size: 14; color: T.muted; height: 20; Accessible.role: Accessible.StaticText; Accessible.name: root.device.state }
        Column {
            anchors.right: parent.right; spacing: 2
            Txt { anchors.right: parent.right; text: root.device.own ? root.device.own.name : root.device.look; size: 16; strong: true; height: 26; color: T.lamp }
            Txt { anchors.right: parent.right; text: root.device.own ? "Its own effect" : root.device.effects; size: 14; color: T.muted; height: 20; width: Math.min(implicitWidth, root.width * .42) }
        }
        Rectangle { y: 60; width: parent.width; height: 1; color: "#1effffff" }
        Btn { visible: !!root.device.own && !root.device.dark; y: 78; height: 34; size: 14; sign: "undo-2"; iconSize: 16; text: "Follow the profile"; hint: root.device.name + " runs an effect of its own and ignores the profile"; onClicked: D.setOwn(root.device.id, "") }
        Btn { visible: root.device.dark === true; y: 78; height: 34; size: 14; sign: "power"; iconSize: 16; text: "Switch it on"; hint: root.device.name + " was switched off on the Desk page"; onClicked: D.lightOnDesk(root.device.id) }
        Btn { visible: root.alone && !root.device.dark; y: 78; height: 34; size: 14; sign: "link"; iconSize: 16; text: "With the others again"; hint: root.device.name + " shows the chosen profile again"; onClicked: D.setMode(root.device.id, "flow") }
        Row {
            visible: !root.device.own && !root.alone && !root.device.dark; y: 78; spacing: 10; height: 34
            Toggle { id: sync; checked: root.device.mode !== "own"; say: root.device.name + " with the desk"; anchors.verticalCenter: parent.verticalCenter; onToggled: { D.setMode(root.device.id, checked ? "flow" : "own") } }
            Txt { text: root.device.leads ? root.device.leads : root.device.mode === "own" ? "On its own, not in sync" : root.device.runs ? "With the desk, own pace" : root.device.mode === "mirror" ? "Mirrors the keyboard" : "With the desk"; size: 15; height: 34; width: Math.min(implicitWidth, root.width - 350) }
        }
        Row {
            y: 78; anchors.right: parent.right; spacing: 8; height: 34
            Icon { name: "sun"; ink: T.muted; anchors.verticalCenter: parent.verticalCenter }
            Fader { width: 170; from: 0; to: 100; stepSize: 1; value: root.shown; say: "Brightness of " + root.device.name; anchors.verticalCenter: parent.verticalCenter; enabled: !root.device.own || root.device.own.brightness >= 0; onChanged: (v, drag) => root.device.own ? D.setOwnNumber(root.device.id, "brightness", v, drag) : D.setDeviceBrightness(root.device.id, v, drag) }
            Txt { width: 46; height: 34; text: root.shown + " %"; strong: true; horizontalAlignment: Text.AlignRight }
        }
    }
}

import QtQuick
Rectangle {
    id: window
    color: T.ground
    focus: true
    property string place: "gear"      // where Escape leads from a device: gear, desk, room, saver, calibration, cooling, profiles, studio, settings or adding
    property var before: ["gear", ""]  // where the settings were opened from: the page, and the device on it
    property string last              // the card that the keyboard opened a device from: it gets the keyboard back
    property string opener: "profiles"  // where the Studio was opened from
    property bool deep                // the settings of an effect that are used seldom are open
    property string asked              // the device that a notice wants answers about: its page opens at the questions
    property var reaches: ({})        // {id: "one" or "all"}: whom an effect that is picked on the page of a device is for, where the user said so
    property string tested            // the keyboard whose keys were tested from its page, to which it goes back
    property Item tip                 // the one that shows for the keyboard. It may lie over other things, so Escape takes it away before it leaves the page
    property bool byKeys              // whether this page was opened with the keyboard
    function go(where) {
        byKeys = keyed
        tested = ""
        if (where === "settings" && place !== where) before = [place, D.page.id || ""]
        if (where === "studio" && ["desk", "room", "profiles"].includes(place)) opener = place
        D.quiet(); D.open(""); place = where
    }
    function back() { const [where, device] = before; go(where); if (device) D.open(device) }
    function choosePicture(what) { files.what = what; files.active = true; files.item.open() }   // see J.open()
    function takeColor(from, then) { taker.from = from; taker.x_ = width / 2; taker.y_ = height / 2; taker.then = then; taker.forceActiveFocus() }   // then(color) gets the one that is clicked anywhere in the window, and `from` the keyboard again
    property Item shown                // what had the keyboard on the page last, if it was reached with it
    readonly property Item typed: Window.activeFocusItem
    readonly property bool keyed: !!typed && (typed.visualFocus === undefined ? typed.activeFocusOnTab : typed.visualFocus)   // the keyboard is in use: what has it shows that
    onTypedChanged: {   // Qt gives the keyboard back when a list closes, but does not show it: whoever uses the keyboard has to see where they are
        if (!typed || typed.visualFocus === undefined) return
        if (typed === shown && typed.focusReason !== Qt.MouseFocusReason) { typed.focusReason = Qt.TabFocusReason; return }
        let up = typed.parent
        while (up && up !== stage) up = up.parent
        if (up) shown = typed.visualFocus ? typed : null   // not of the list itself
    }
    Item {   // Pages are laid out for 1100 x 700 and larger. In a smaller window, as on a small or enlarged screen, all of it is drawn smaller
        id: stage
        scale: Math.min(1, window.width / 1100, window.height / 700)
        transformOrigin: Item.TopLeft; width: window.width / scale; height: window.height / scale
    Textures { id: textures; around: !!D.page.id || window.place !== "room" }
    Loader { anchors.fill: parent; anchors.topMargin: bar.notice; sourceComponent: D.page.id ? D.page.unlit ? kept : E.on ? keytest : device : place === "room" ? room : place === "desk" ? desk : place === "calibration" ? calibration : place === "profiles" ? profiles : place === "studio" ? studio : place === "settings" ? settings : place === "adding" ? adding : place === "cooling" ? cooling : place === "saver" ? saver : gear }
    Component { id: gear; GearPage {} }
    Component { id: desk; DeskPage {} }
    Component { id: calibration; CalibrationPage {} }
    Component { id: profiles; ProfilesPage {} }
    Component { id: studio; StudioPage {} }
    Component { id: settings; SettingsPage {} }
    Component { id: adding; AddPage {} }
    Component { id: cooling; CoolingPage {} }
    Component { id: saver; SaverPage {} }
    Component { id: room; Loader {   // by name, as Qt Quick 3D may not be there
        // The page that was left is deleted a little later than the next one is wanted. Two at once would share the shapes and the light of R, and Qt Quick 3D ends the program then
        function build() { if (R.vacant && parent) active = true }
        Component.onCompleted: build()
        onParentChanged: build()
        Connections { target: R; function onMoved() { build() } }
        active: false; source: "RoomPage.qml"
    } }
    Component { id: device; DevicePage {} }
    Component { id: keytest; KeyTestPage {} }
    Component { id: kept; KeptPage {} }
    TopBar { id: bar; width: parent.width }
    MouseArea {   // A click elsewhere finishes what is being typed, before it does anything else: it may choose another device or profile
        readonly property var typing: window.Window.activeFocusItem && window.Window.activeFocusItem.echoMode !== undefined ? window.Window.activeFocusItem : null
        z: 100; anchors.fill: parent; enabled: typing !== null
        onPressed: e => { const at = mapToItem(typing, e.x, e.y); if (!typing.contains(at)) typing.focus = false; e.accepted = false }
    }
    Facts { id: facts }
    Shortcut { sequences: [StandardKey.Undo]; onActivated: if (!K.cancel() && !R.cancel()) D.undo() }   // in the middle of a drag it takes back this drag
    Shortcut { sequences: [StandardKey.Redo, "Ctrl+Y"]; function again() { if (!K.pulling && !R.pulling) D.redo() } onActivated: again(); onActivatedAmbiguously: again() }   // Windows has Ctrl+Y in both
    Shortcut { sequence: "Ctrl+,"; onActivated: window.go("settings") }
    Shortcut { sequence: "Ctrl+Up"; onActivated: D.setBrightness(Math.min(100, D.brightness + 10), "keys") }
    Shortcut { sequence: "Ctrl+Down"; onActivated: D.setBrightness(Math.max(0, D.brightness - 10), "keys") }
    }
    Loader { id: files; property string what; active: false; sourceComponent: ChoosePicture { parentWindow: window.Window.window; onChosen: url => J.open(url, files.what) } }
    MouseArea {   // picks a color from what the window shows
        id: taker
        property var then: null
        property Item from: null
        onFromChanged: if (!from) then = null   // its page was left with the keyboard: there is nothing to color any more
        onThenChanged: if (!then && from) { from.forceActiveFocus(Qt.TabFocusReason); from = null }
        property real x_
        property real y_
        function take(x, y) { const got = J.pixel(x, y), to = then; then = null; if (got) to(got) }
        function step(dx, dy, e) { const by = e.modifiers & Qt.ShiftModifier ? 20 : 2; x_ = Math.min(width - 1, Math.max(0, x_ + dx * by)); y_ = Math.min(height - 1, Math.max(0, y_ + dy * by)); e.accepted = true }
        visible: then !== null; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.CrossCursor
        Accessible.role: Accessible.Graphic; Accessible.name: "Click the color to take. By keyboard: arrows, with Shift faster, then Enter"; Accessible.focusable: true
        onPositionChanged: e => { x_ = e.x; y_ = e.y }
        onClicked: e => take(e.x, e.y)
        Keys.onLeftPressed: e => step(-1, 0, e); Keys.onRightPressed: e => step(1, 0, e); Keys.onUpPressed: e => step(0, -1, e); Keys.onDownPressed: e => step(0, 1, e)
        Keys.onReturnPressed: take(x_, y_); Keys.onEnterPressed: take(x_, y_); Keys.onSpacePressed: take(x_, y_)
        Rectangle { x: taker.x_ - 11; y: taker.y_ - 11; width: 22; height: 22; radius: 11; color: "transparent"; border.width: 3; border.color: "#101217"
            Rectangle { anchors.fill: parent; anchors.margins: 1; radius: 10; color: "transparent"; border.width: 1; border.color: "white" } }
        Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: 66; width: words.implicitWidth + 28; height: 34; radius: 17; color: "#f0101217"; border.width: 1; border.color: T.lamp
            Txt { id: words; anchors.centerIn: parent; size: 14; text: "Click the color to take. By keyboard: arrows, then Enter. Escape stops" } }
    }
    Shortcut { sequence: "Escape"; onActivated: { const had = window.tip; if (had) had.spent = true; if (taker.then) taker.then = null; else if (K.cancel() || J.cancel()); else if (E.on) E.close(); else if (!D.page.id && window.place === "room") { if (!V.cancel() && !R.cancel()) R.select("") } else if (!D.page.id && window.place === "desk" && (G.cancel() || K.ids.length)) K.select([], "only"); else if (had && !M.session.id); else if (!D.page.id && window.place === "calibration") { if (M.session.id) M.stop(); else window.go("gear") } else if (!D.page.id && window.place === "settings") window.back(); else if (!D.page.id && (window.place === "profiles" || window.place === "adding" || window.place === "cooling" || window.place === "saver")) window.go("gear"); else if (!D.page.id && window.place === "studio") window.go(window.opener); else D.open("") } }
}

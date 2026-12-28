import QtQuick
Rectangle {
    id: window
    color: T.ground
    focus: true
    property string place: "gear"      // where Escape leads from a device: gear, desk, room, calibration, cooling, profiles, studio, settings or adding
    function go(where) { D.open(""); place = where }
    Item {   // Pages are laid out for 1100 x 700 and larger. In a smaller window, as on a small or enlarged screen, all of it is drawn smaller
        id: stage
        scale: Math.min(1, window.width / 1100, window.height / 700)
        transformOrigin: Item.TopLeft; width: window.width / scale; height: window.height / scale
    Textures { id: textures; around: !!D.page.id || window.place !== "room" }
    Loader { anchors.fill: parent; anchors.topMargin: bar.notice; sourceComponent: D.page.id ? D.page.unlit ? kept : E.on ? keytest : device : place === "room" ? room : place === "desk" ? desk : place === "calibration" ? calibration : place === "profiles" ? profiles : place === "studio" ? studio : place === "settings" ? settings : place === "adding" ? adding : place === "cooling" ? cooling : gear }
    Component { id: gear; GearPage {} }
    Component { id: desk; DeskPage {} }
    Component { id: calibration; CalibrationPage {} }
    Component { id: profiles; ProfilesPage {} }
    Component { id: studio; StudioPage {} }
    Component { id: settings; SettingsPage {} }
    Component { id: adding; AddPage {} }
    Component { id: cooling; CoolingPage {} }
    Component { id: room; Loader { source: "RoomPage.qml" } }   // by name, as Qt Quick 3D may not be there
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
    Shortcut { sequences: [StandardKey.Undo]; onActivated: D.undo() }
    Shortcut { sequences: [StandardKey.Redo]; onActivated: D.redo() }
    Shortcut { sequence: "Ctrl+Up"; onActivated: D.setBrightness(Math.min(100, D.brightness + 10), "keys") }
    Shortcut { sequence: "Ctrl+Down"; onActivated: D.setBrightness(Math.max(0, D.brightness - 10), "keys") }
    }
    Shortcut { sequence: "Escape"; onActivated: if (K.cancel()); else if (E.on) E.close(); else if (!D.page.id && window.place === "room") { if (!V.cancel() && !R.cancel()) R.select("") } else if (!D.page.id && window.place === "desk" && (G.cancel() || K.ids.length)) K.select([], "only"); else if (!D.page.id && window.place === "calibration") { if (M.session.id) M.stop(); else window.go("gear") } else if (!D.page.id && (window.place === "profiles" || window.place === "settings" || window.place === "adding" || window.place === "cooling")) window.go("gear"); else if (!D.page.id && window.place === "studio") window.go("profiles"); else D.open("") }
}

import QtQuick
Rectangle {
    id: window
    color: T.ground
    focus: true
    property string place: "gear"      // where Escape leads from a device: gear, desk, room, calibration, profiles, studio, settings or adding
    function go(where) { D.open(""); place = where }
    Textures { id: textures; around: !!D.page.id || window.place !== "room" }
    Loader { anchors.fill: parent; anchors.topMargin: bar.notice; sourceComponent: D.page.id ? device : place === "room" ? room : place === "desk" ? desk : place === "calibration" ? calibration : place === "profiles" ? profiles : place === "studio" ? studio : place === "settings" ? settings : place === "adding" ? adding : gear }
    Component { id: gear; GearPage {} }
    Component { id: desk; DeskPage {} }
    Component { id: calibration; CalibrationPage {} }
    Component { id: profiles; ProfilesPage {} }
    Component { id: studio; StudioPage {} }
    Component { id: settings; SettingsPage {} }
    Component { id: adding; AddPage {} }
    Component { id: room; Loader { source: "RoomPage.qml" } }   // by name, as Qt Quick 3D may not be there
    Component { id: device; DevicePage {} }
    TopBar { id: bar; width: parent.width }
    Facts { id: facts }
    Shortcut { sequences: [StandardKey.Undo]; onActivated: D.undo() }
    Shortcut { sequences: [StandardKey.Redo]; onActivated: D.redo() }
    Shortcut { sequence: "Ctrl+Up"; onActivated: D.setBrightness(Math.min(100, D.brightness + 10), "keys") }
    Shortcut { sequence: "Ctrl+Down"; onActivated: D.setBrightness(Math.max(0, D.brightness - 10), "keys") }
    Shortcut { sequence: "Escape"; onActivated: if (!D.page.id && window.place === "room") { if (!V.cancel() && !R.cancel()) R.select("") } else if (!D.page.id && window.place === "desk" && (G.cancel() || K.ids.length)) K.select([], "only"); else if (!D.page.id && window.place === "calibration") { if (M.session.id) M.stop(); else window.go("gear") } else if (!D.page.id && (window.place === "profiles" || window.place === "settings" || window.place === "adding")) window.go("gear"); else if (!D.page.id && window.place === "studio") window.go("profiles"); else D.open("") }
}

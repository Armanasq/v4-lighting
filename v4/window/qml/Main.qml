import QtQuick
Rectangle {
    id: window
    color: T.ground
    focus: true
    property string place: "gear"      // where Escape leads from a device: gear, desk or room
    function go(where) { D.open(""); place = where }
    Textures { id: textures }
    Loader { anchors.fill: parent; sourceComponent: D.page.id ? device : place === "desk" ? desk : gear }
    Component { id: gear; GearPage {} }
    Component { id: desk; DeskPage {} }
    Component { id: device; DevicePage {} }
    TopBar { width: parent.width }
    Shortcut { sequences: [StandardKey.Undo]; onActivated: D.undo() }
    Shortcut { sequences: [StandardKey.Redo]; onActivated: D.redo() }
    Shortcut { sequence: "Ctrl+Up"; onActivated: D.setBrightness(Math.min(100, D.brightness + 10), "keys") }
    Shortcut { sequence: "Ctrl+Down"; onActivated: D.setBrightness(Math.max(0, D.brightness - 10), "keys") }
    Shortcut { sequence: "Escape"; onActivated: if (!D.page.id && window.place === "desk" && K.ids.length) K.select([], "only"); else D.open("") }
}

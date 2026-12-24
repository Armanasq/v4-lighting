import QtQuick
Rectangle {
    id: window
    color: T.ground
    focus: true
    Textures { id: textures }
    Loader { anchors.fill: parent; sourceComponent: D.page.id ? device : gear }
    Component { id: gear; GearPage {} }
    Component { id: device; DevicePage {} }
    TopBar { width: parent.width }
    Shortcut { sequences: [StandardKey.Undo]; onActivated: D.undo() }
    Shortcut { sequences: [StandardKey.Redo]; onActivated: D.redo() }
    Shortcut { sequence: "Ctrl+Up"; onActivated: D.setBrightness(Math.min(100, D.brightness + 10), "keys") }
    Shortcut { sequence: "Ctrl+Down"; onActivated: D.setBrightness(Math.max(0, D.brightness - 10), "keys") }
    Shortcut { sequence: "Escape"; onActivated: D.open("") }
}

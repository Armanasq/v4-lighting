import QtQuick
// The colors of an effect: change one, add one, or take a ready set.
Column {
    id: root
    property var colors: []
    spacing: 9
    Flow {
        width: parent.width; spacing: 7
        Repeater {
            model: root.colors.length
            Swatch {
                required property int index
                color: root.colors[index] || "black"; say: "Color " + (index + 1); removable: root.colors.length > 1
                onPicked: (c, drag) => { const all = root.colors.slice(); all[index] = c; D.setColors(all, drag) }
                onRemoved: D.setColors(root.colors.filter((_, i) => i !== index), "")
            }
        }
        Btn { width: 30; height: 30; sign: "plus"; hint: "Add a color"; iconSize: 16; visible: root.colors.length < D.mostColors; onClicked: D.setColors(root.colors.concat([root.colors[root.colors.length - 1]]), "") }
    }
    Btn { height: 32; size: 14; sign: "image"; iconSize: 15; enabled: !W.busy; text: W.busy ? "Reading" : "From a picture"; hint: "Take the 3 to 8 colors that make up a picture"; onClicked: window.choosePicture("colors") }
    Grid {
        columns: 3; spacing: 7
        Repeater {
            model: D.palettes
            Item {
                id: set_
                required property var modelData
                width: (root.width - 14) / 3; height: 24
                activeFocusOnTab: true
                Accessible.role: Accessible.Button; Accessible.name: modelData.name + " colors"; Accessible.focusable: true; Accessible.onPressAction: D.setColors(modelData.colors, "")
                Keys.onReturnPressed: D.setColors(modelData.colors, ""); Keys.onEnterPressed: D.setColors(modelData.colors, ""); Keys.onSpacePressed: D.setColors(modelData.colors, "")
                Strip { width: parent.width; height: 24; colors: set_.modelData.colors }
                Rectangle { anchors.fill: parent; color: "transparent"; border.width: over.hovered || set_.activeFocus ? 2 : 1; border.color: over.hovered || set_.activeFocus ? T.text : "#4dffffff" }
                HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: D.setColors(set_.modelData.colors, "") }
            }
        }
    }
}

import QtQuick
import QtQuick.Templates as Q
// Where a strip can be, as cards with small pictures. It only says which one was picked, so it also serves a strip that is not there yet.
Column {
    id: root
    property var cards: Y.cards          // [{key, label, hint, picture, group, own}]
    property string value                // the key of the one that it is now
    property bool edits: false           // whether the places that the user made can be renamed and deleted here
    signal picked(string key)
    readonly property var groups: cards.map(c => c.group).filter((g, i, them) => them.indexOf(g) === i)
    readonly property int columns: Math.max(1, Math.floor((width + 10) / 152))
    readonly property real card: Math.floor((width + 10) / columns) - 10
    spacing: 14
    function first() { const g = groupsShown.itemAt(0); if (g) g.first() }
    function near(at, index) { const g = groupsShown.itemAt(at); if (g && g.cards.length) g.take(Math.min(index, g.cards.length - 1)); else first() }   // where one was deleted
    Repeater {
        id: groupsShown
        model: root.groups.length
        Column {
            id: group
            required property int index
            readonly property string name: root.groups[index] || ""
            readonly property var cards: root.cards.filter(c => c.group === name)
            function first() { take(0) }
            function take(index) { const c = cells.itemAt(index); if (c) c.take() }
            width: root.width; spacing: 8
            Txt { text: group.name; size: 14; color: T.muted; height: 20; Accessible.role: Accessible.Heading; Accessible.name: text }
            Flow {
                width: parent.width; spacing: 10
                Repeater {
                    id: cells
                    model: group.cards.length
                    Item {
                        id: cell
                        required property int index
                        readonly property var one: group.cards[index] || {key: "", label: "", hint: "", picture: "", own: false}
                        readonly property bool mine: one.own && root.edits
                        property bool renaming: false
                        function take() { button.forceActiveFocus(Qt.TabFocusReason) }
                        width: root.card; height: mine ? 146 : 112
                        Q.AbstractButton {
                            id: button
                            readonly property bool on: root.value === cell.one.key
                            width: parent.width; height: 112
                            Accessible.role: Accessible.RadioButton; Accessible.name: cell.one.label; Accessible.description: cell.one.hint; Accessible.checked: on; Accessible.onPressAction: clicked()
                            Keys.onReturnPressed: clicked(); Keys.onEnterPressed: clicked()
                            onClicked: root.picked(cell.one.key)
                            HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                            Tip { text: cell.one.hint; hovered: over.hovered; focused: button.visualFocus; pressed: button.down }
                            background: Rectangle {
                                radius: 10; color: button.on ? "#2cffdf9e" : over.hovered ? "#1effffff" : "#12ffffff"
                                border.width: button.visualFocus || button.on ? 2 : 1; border.color: button.visualFocus || button.on ? T.lamp : over.hovered ? "#66ffffff" : "#24ffffff"
                            }
                            contentItem: Item {
                                Icon { anchors.horizontalCenter: parent.horizontalCenter; y: 10; name: cell.one.picture; size: 56; ink: T.text }
                                Txt { x: 8; y: 70; width: parent.width - 16; height: 36; size: 14; strong: true; lineHeight: .95; wrapMode: Text.WordWrap; maximumLineCount: 2; horizontalAlignment: Text.AlignHCenter; text: cell.one.label
                                    color: button.on ? T.lamp : T.text }
                            }
                        }
                        Row {
                            visible: cell.mine && !cell.renaming; y: 114; x: (parent.width - width) / 2; spacing: 6
                            Btn { width: 34; height: 30; sign: "pencil"; iconSize: 15; hint: "Rename " + cell.one.label; onClicked: { cell.renaming = true; name.item.take() } }
                            Btn { width: 34; height: 30; sign: "trash-2"; iconSize: 15; hint: "Delete " + cell.one.label + ". Strips that lie there stay"; onClicked: { Qt.callLater(root.near, group.index, cell.index); Y.deletePlace(cell.one.label) } }
                        }
                        Loader {
                            id: name
                            active: cell.renaming; y: 113; width: parent.width
                            sourceComponent: Field { width: cell.width; height: 32; say: "New name of " + cell.one.label; value: cell.one.label; shuts: true
                                onEntered: t => Y.renamePlace(cell.one.label, t); onShut: Qt.callLater(() => { cell.renaming = false; cell.take() }) }
                        }
                    }
                }
            }
        }
    }
}

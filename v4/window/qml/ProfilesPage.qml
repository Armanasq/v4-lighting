import QtQuick
import QtQuick.Dialogs
import QtQuick.Controls.Basic as C
// Every profile as it looks on the gear, one click to show it. The ready-made ones become the user's own when they are taken.
Item {
    id: root
    property string shelf: "mine"        // mine, "Ambient" (a list of its own), or another category of the ready-made ones, or "" for all of them
    property string source: ""
    readonly property string filter: P.sources.indexOf(source) >= 0 ? source : ""  // the last profile of a source may be deleted
    property string words
    readonly property var wanted: words.toLowerCase().split(" ").filter(w => w)
    readonly property var mine: P.mine     // held here: Qt reads a list of the app anew for every entry that is taken out of it
    readonly property var ready: P.ready
    readonly property bool ambient: shelf === "Ambient"
    readonly property var kindsOf: P.ambient
    readonly property var shown: matching(ambient ? kindsOf : shelf === "mine" ? mine.filter(p => !filter || p.category === filter) : ready.filter(p => !shelf || p.category === shelf))
    readonly property int elsewhere: shown.length ? 0 : matching(shelf === "mine" ? ready : mine).length
    function matching(list) { return list.filter(p => wanted.every(w => (p.name + " " + (p.category || "") + " " + (p.about || "")).toLowerCase().indexOf(w) >= 0)) }
    readonly property var one: P.one
    FileDialog { id: saving; title: "Save the profile"; fileMode: FileDialog.SaveFile; defaultSuffix: "json"; nameFilters: ["Profiles (*.json)"]; onAccepted: P.save(selectedFile) }
    FileDialog { id: loading; title: "Load profiles"; nameFilters: ["Lighting profiles (*.json *.ChromaEffects)", "All files (*)"]; onAccepted: { root.source = ""; P.load(selectedFile) } }
    Row {
        x: 24; y: 74; spacing: 14; height: 40
        Txt { height: parent.height; text: "Profiles"; size: 25; strong: true }
        Segment { anchors.verticalCenter: parent.verticalCenter; value: root.shelf === "mine" ? "mine" : root.ambient ? "ambient" : "ready"; onPicked: n => { root.source = ""; root.shelf = n === "mine" ? "mine" : n === "ambient" ? "Ambient" : "" }
            options: [{name: "mine", label: "Yours, " + root.mine.length}, {name: "ambient", label: "Ambient"}, {name: "ready", label: "Ready-made, " + root.ready.length}] }
    }
    Rectangle {
        id: search
        anchors.right: side.left; anchors.rightMargin: 38; y: 76; width: 220; height: 36; radius: 8; color: T.well; border.width: box.activeFocus ? 2 : 1; border.color: box.activeFocus ? T.lamp : T.line
        Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 16; ink: T.muted }
        C.TextField {
            id: box
            x: 30; width: parent.width - 32 - (clear.visible ? 28 : 0); height: parent.height; font.family: family; font.pixelSize: 15; color: T.text; selectByMouse: true; background: null
            placeholderText: "Search"; placeholderTextColor: T.muted; Accessible.name: "Search for a profile"
            onTextChanged: root.words = text
            Keys.onShortcutOverride: e => e.accepted = e.key === Qt.Key_Escape && text !== ""   // else the page takes it and leaves
            Keys.onEscapePressed: e => { e.accepted = text !== ""; text = "" }
        }
        Btn { id: clear; visible: box.text !== ""; anchors.right: parent.right; anchors.rightMargin: 4; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; flat: true; iconSize: 15; sign: "x"; hint: "Clear the search"; onClicked: { box.text = ""; box.forceActiveFocus() } }
    }
    Shortcut { sequences: [StandardKey.Find]; onActivated: { box.forceActiveFocus(Qt.ShortcutFocusReason); box.selectAll() } }
    Flow {   // for the kinds of ambient light: back to what was, and on to one of the user's own
        id: ways
        visible: root.ambient
        x: 24; y: 126; width: side.x - 62; spacing: 8
        Btn { visible: P.before !== ""; height: 32; size: 14; sign: "undo-2"; text: "Back to " + P.before; hint: "The profile that showed before you chose ambient light"; onClicked: P.back() }
        Btn { height: 32; size: 14; sign: "copy"; text: "Make it your own"; enabled: P.isAmbient; hint: "A copy that you can change and name, in this list. The ready-made one stays as it is"; onClicked: { P.own(); window.go("studio") } }
        Btn { height: 32; size: 14; sign: "layers"; text: "Show it with an app"; enabled: P.isAmbient; hint: "Such as Game while a game is in front, in the settings under Apps"; onClicked: { O.openSection("apps"); window.go("settings") } }
    }
    Flow {
        id: kinds
        visible: !root.ambient && (root.shelf !== "mine" || P.sources.length > 0)
        x: 24; y: 126; width: side.x - 62; spacing: 8
        Repeater {
            model: [""].concat(root.shelf === "mine" ? P.sources : P.categories)
            Btn {
                required property string modelData
                height: 32; size: 14; text: modelData || "All"
                checked: (root.shelf === "mine" ? root.filter : root.shelf) === modelData
                onClicked: { if (root.shelf === "mine") root.source = modelData; else root.shelf = modelData }
            }
        }
    }
    GridView {
        id: grid
        readonly property int across: Math.max(2, Math.floor(width / 230))
        x: 24; y: kinds.visible ? kinds.y + kinds.height + 14 : ways.visible ? ways.y + ways.height + 14 : 126; width: side.x - 48; height: root.height - y - 20
        clip: true; boundsBehavior: Flickable.StopAtBounds; cellWidth: Math.floor(width / across); cellHeight: cellWidth * .52 + (root.ambient ? 80 : 34)
        model: root.shown.length; cacheBuffer: 0; topMargin: 4
        // One stop for Tab, and the arrows go from one to the next
        readonly property int lit: Math.max(0, root.shown.findIndex(p => p.on))
        onCountChanged: currentIndex = lit
        onLitChanged: if (!activeFocus) currentIndex = lit
        onCurrentIndexChanged: if (activeFocus && currentItem) currentItem.tile.forceActiveFocus(Qt.TabFocusReason)
        C.ScrollBar.vertical: C.ScrollBar {}
        delegate: Item {
            id: cell
            required property int index
            property var profile: root.shown[index] || profile
            property alias tile: tile
            width: grid.cellWidth; height: grid.cellHeight
            Tile {
                id: tile
                x: 4; y: 2; width: parent.width - 14; height: parent.height - 12; number: P.number; quiet: false
                what: cell.profile.what || ""; picture: cell.profile.picture || ""; name: cell.profile.name; says: root.ambient ? cell.profile.about : ""; note: root.ambient ? cell.profile.about : cell.profile.note; about: root.ambient ? "" : cell.profile.about || ""; on: cell.profile.on
                onPicked: root.shelf === "mine" || cell.profile.own ? D.show(cell.profile.name) : P.take(cell.profile.name)
                stop: cell.index === grid.currentIndex
                onActiveFocusChanged: if (activeFocus) { grid.currentIndex = cell.index; grid.positionViewAtIndex(cell.index, GridView.Contain) }
                Icon { visible: cell.profile.favorite === true; name: "star"; size: 14; ink: T.lamp; x: parent.width - 16; y: parent.height - 19 }
            }
        }
        Column {
            visible: !root.shown.length; y: 40; width: parent.width; spacing: 14
            Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; size: 17; color: T.muted; text: "No profile is called that." }
            Btn { visible: root.elsewhere > 0; anchors.horizontalCenter: parent.horizontalCenter; size: 14; text: (root.shelf === "mine" ? "Ready-made ones that match: " : "Yours that match: ") + root.elsewhere
                onClicked: { root.source = ""; root.shelf = root.shelf === "mine" ? "" : "mine" } }
        }
    }
    Panel { x: side.x - 16; y: side.y - 14; width: side.width + 32; height: root.height - y - 20 }
    Txt {   // in its own place at the bottom: above, it would move the buttons away under the pointer
        id: told
        x: side.x; y: root.height - height - 32; width: side.width; visible: text !== ""; wrapMode: Text.WordWrap; size: 13; color: D.messageIsTrouble ? T.warn : T.text; text: D.message
        Accessible.role: Accessible.StaticText; Accessible.name: text
    }
    Scroll {
        id: side
        x: root.width - width - 40; y: 90; width: 280; height: root.height - y - 34 - (told.visible ? told.height + 10 : 0); contentHeight: about.height
        Column {
            id: about
            width: side.width; spacing: 11
            Txt { text: D.instead ? "Chosen" : "Showing now"; size: 14; color: T.muted; height: 20 }
            Field { width: parent.width; say: "Name of the profile"; value: root.one.name || ""; onEntered: t => P.rename(t) }
            Strip { width: parent.width; height: 6; colors: D.currentColors }
            Txt { width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: (root.one.layers === 1 ? "One effect. " : root.one.layers + " effects on top of each other. ") + root.one.used; Accessible.role: Accessible.StaticText; Accessible.name: text }
            Btn { width: parent.width; primary: true; sign: "layers"; size: 14; text: "Change its effects"; hint: "In the Studio, for all devices"; onClicked: window.go("studio") }
            Row { spacing: 8
                Btn { sign: "star"; size: 14; text: "Favorite"; checked: root.one.favorite === true; hint: "Favorites come first in every list"; onClicked: P.star(!root.one.favorite) }
                Btn { sign: "chevron-left"; hint: "Earlier in the list"; enabled: root.one.first === false; onClicked: P.move(-1) }
                Btn { sign: "chevron-right"; hint: "Later in the list"; enabled: root.one.last === false; onClicked: P.move(1) }
            }
            Txt { text: "Tempo of all its effects"; size: 14; color: T.muted; height: 24; verticalAlignment: Text.AlignBottom }
            Row { spacing: 8
                Fader { width: side.width - 64; from: 25; to: 400; stepSize: 5; value: root.one.tempo || 100; say: "Tempo of all its effects"; onChanged: (v, drag) => P.setTempo(v, drag) }
                Txt { width: 56; height: 28; strong: true; horizontalAlignment: Text.AlignRight; text: root.one.tempo + " %" }
            }
            Rectangle { width: parent.width; height: 1; color: "#2effffff" }
            Btn { width: parent.width; sign: "rotate-ccw"; size: 14; text: "Reset to default"; hint: "Effects and tempo as they were before any change. Undo brings your changes back"; enabled: root.one.changed === true; onClicked: P.reset() }
            Btn { width: parent.width; sign: "copy"; size: 14; text: "Copy it"; onClicked: { root.source = ""; P.copy() } }
            Btn { width: parent.width; sign: "save"; size: 14; text: "Save it to a file"; onClicked: { saving.selectedFile = saving.currentFolder + "/" + encodeURIComponent(P.fileName); saving.open() } }
            Btn { width: parent.width; sign: "trash-2"; size: 14; text: "Delete it"; hint: "Undo brings it back"; enabled: root.one.single === false; onClicked: { if (!pause.running) { pause.restart(); P.remove() } }   // a second click of a double click would take the next one
                Timer { id: pause; interval: 700 } }
            Rectangle { width: parent.width; height: 1; color: "#2effffff" }
            Btn { width: parent.width; sign: "plus"; size: 14; text: "New, with one color"; onClicked: { root.shelf = "mine"; root.source = ""; P.new() } }
            Btn { width: parent.width; sign: "arrow-down"; size: 14; text: "Load from a file"; onClicked: loading.open() }
            Btn { width: parent.width; sign: "refresh-cw"; size: 14; text: "Refresh vendor profiles"; onClicked: P.refreshVendors() }
            Rectangle { width: parent.width; height: 1; color: "#2effffff" }
            ByItself { width: parent.width }
        }
    }
}

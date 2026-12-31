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
    readonly property bool wordy: ambient || shelf === "Wonders" || shelf.startsWith("Music ")   // a sentence on each card, as the picture does not say what it does
    readonly property var kindsOf: P.ambient
    readonly property var groups: P.categories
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
    Search { id: search; anchors.right: side.left; anchors.rightMargin: 34; y: 76; say: "Search for a profile"; onWordsChanged: root.words = words }
    Shortcut { sequences: [StandardKey.Find]; onActivated: search.take() }
    readonly property var lit: { const all = D.devicesFound; return all.filter(d => d.lit && d.number >= 0) }
    Stage { id: setup; visible: false; width: 400; height: 220; ids: root.lit.map(d => d.id); away: [] }   // asks the desk once for all of the small pictures
    Flow {   // for the kinds of ambient light: back to what was, and on to one of the user's own
        id: ways
        visible: root.ambient
        x: 24; y: 126; width: side.x - 58; spacing: 8
        Btn { visible: P.before !== ""; height: 32; size: 14; sign: "undo-2"; text: "Back to " + P.before; hint: "The profile that showed before you chose ambient light"; onClicked: P.back() }
        Btn { height: 32; size: 14; sign: "copy"; text: "Make it your own"; enabled: P.isAmbient; hint: "A copy that you can change and name, in this list. The ready-made one stays as it is"; onClicked: { P.own(); window.go("studio") } }
        Btn { height: 32; size: 14; sign: "layers"; text: "Show it with an app"; enabled: P.isAmbient; hint: "Such as Game while a game is in front, in the settings under Apps"; onClicked: { O.openSection("apps"); window.go("settings") } }
    }
    Flow {
        id: kinds
        visible: !root.ambient
        x: 24; y: 126; width: side.x - 58; spacing: 8
        Repeater {
            model: root.shelf === "mine" ? P.sources.length ? [""].concat(P.sources) : [] : [""].concat(root.groups.filter(c => c !== "Ambient"))   // which has a list of its own
            Btn {
                required property string modelData
                height: 32; size: 14; text: modelData || "All"
                checked: (root.shelf === "mine" ? root.filter : root.shelf) === modelData
                onClicked: { if (root.shelf === "mine") root.source = modelData; else root.shelf = modelData }
            }
        }
        Btn { visible: root.shelf === "mine"; height: 32; size: 14; sign: "plus"; iconSize: 16; text: "New, with one color"; onClicked: { root.source = ""; P.new() } }
        Btn { visible: root.shelf === "mine"; height: 32; size: 14; flat: true; sign: "arrow-down"; iconSize: 16; text: "Load from a file"; onClicked: loading.open() }
        Btn { visible: root.shelf === "mine"; height: 32; size: 14; flat: true; sign: "refresh-cw"; iconSize: 16; text: "Bring in those of other programs"; hint: "Reads again what Razer and SteelSeries programs keep on this computer"; onClicked: P.refreshVendors() }
    }
    GridView {
        id: grid
        readonly property int across: Math.max(2, Math.floor(width / 250))
        x: 24; y: ways.visible ? ways.y + ways.height + 14 : kinds.y + kinds.height + 14; width: side.x - 44; height: root.height - y - 20
        clip: true; boundsBehavior: Flickable.StopAtBounds; cellWidth: Math.floor(width / across); cellHeight: Math.min(cellWidth * .53, (height - topMargin) / 2 - below) + below   // two whole rows, however many lines the kinds take
        readonly property int below: root.wordy ? 80 : 34   // for the words
        model: root.shown.length; cacheBuffer: 0; topMargin: 4
        // Each picture of an ambient light takes a tenth of a second to make: one after the other, so that the window answers in between
        property int drawn: 0
        Timer { running: root.shelf !== "mine" && grid.drawn < grid.count; repeat: true; interval: 1; onTriggered: grid.drawn++ }
        // One stop for Tab, and the arrows go from one to the next
        readonly property int lit: Math.max(0, root.shown.findIndex(p => p.on))
        onCountChanged: currentIndex = lit
        onCellHeightChanged: Qt.callLater(find)
        function find() { const at = currentIndex; currentIndex = -1; forceLayout(); currentIndex = at }   // the chosen card stays where the old height had it, as when the kinds take one more line, and the view looked past all of them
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
                x: 4; y: 2; width: parent.width - 14; height: parent.height - 12; number: P.number; whole: root.lit.length > 1 ? setup : null; quiet: false
                what: cell.profile.what || ""; picture: cell.profile.picture || ""; waits: cell.index >= grid.drawn; name: cell.profile.name; says: root.wordy && cell.profile.about || ""; note: (root.wordy ? cell.profile.about : cell.profile.note) || ""; about: root.wordy ? "" : cell.profile.about || ""; on: cell.profile.on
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
    Panel { x: side.x - 12; y: side.y - 14; width: side.width + 24; height: root.height - y - 20 }
    Scroll {
        id: side
        x: root.width - width - 36; y: 90; width: 288; height: root.height - y - 34; contentHeight: about.height
        Column {
            id: about
            x: 4; width: side.width - 8; spacing: 11   // else the frame around what has the keyboard is cut off
            Txt { text: D.instead ? "Chosen" : "Showing now"; size: 14; color: T.muted; height: 20 }
            Field { width: parent.width; say: "Name of the profile"; value: root.one.name || ""; onEntered: t => P.rename(t) }
            Strip { width: parent.width; height: 6; colors: D.currentColors }
            Item { width: parent.width; height: Math.max(52, told.implicitHeight)   // as high for a short answer as for none, or the buttons would move away under the pointer
                Txt { id: told; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: D.message ? D.messageIsTrouble ? T.warn : T.text : T.muted
                    text: D.message || (root.one.layers === 1 ? "One effect. " : root.one.layers + " effects on top of each other. ") + root.one.used; Accessible.role: Accessible.StaticText; Accessible.name: text } }
            WonderWaits { width: parent.width }
            DayLeft { width: parent.width; bottomPadding: 6 }
            Dials { width: parent.width; bottomPadding: 6 }
            Btn { width: parent.width; primary: U.now.shows !== true; sign: "layers"; size: 14; text: "Change its effects"; hint: "In the Studio, for all devices"; onClicked: window.go("studio") }
            Row { spacing: 8
                Btn { sign: "star"; size: 14; text: "Favorite"; checked: root.one.favorite === true; hint: "Favorites come first in every list"; onClicked: P.star(!root.one.favorite) }
                Btn { sign: "chevron-left"; hint: "Earlier in the list"; enabled: root.one.first === false; onClicked: P.move(-1) }
                Btn { sign: "chevron-right"; hint: "Later in the list"; enabled: root.one.last === false; onClicked: P.move(1) }
            }
            Txt { visible: tempo.visible; text: "Tempo of all its effects"; size: 14; color: T.muted; height: 24; verticalAlignment: Text.AlignBottom }
            Row { id: tempo; visible: P.ambient_dials.shows !== true || P.ambient_dials.timed === true; spacing: 8   // the light of a screen has none
                Fader { width: about.width - 64; from: 25; to: 400; stepSize: 5; value: root.one.tempo || 100; say: "Tempo of all its effects"; onChanged: (v, drag) => P.setTempo(v, drag) }
                Txt { width: 56; height: 28; strong: true; horizontalAlignment: Text.AlignRight; text: root.one.tempo + " %" }
            }
            Row { spacing: 6
                component Act: Btn { width: (about.width - 18) / 4; height: 54; topPadding: 6; bottomPadding: 6; size: 13; property string label; contentItem: Item { Icon { anchors.horizontalCenter: parent.horizontalCenter; y: 2; name: parent.parent.sign; size: 17 } Txt { y: 23; height: 18; width: parent.width; horizontalAlignment: Text.AlignHCenter; size: 13; text: parent.parent.label } } }
                Act { sign: "copy"; label: "Copy"; hint: "Copy it"; onClicked: { root.source = ""; P.copy() } }
                Act { sign: "save"; label: "To file"; hint: "Save it to a file"; onClicked: { saving.selectedFile = saving.currentFolder + "/" + encodeURIComponent(P.fileName); saving.open() } }
                Act { sign: "rotate-ccw"; label: "Reset"; hint: "Reset to default"; Accessible.description: "Effects and tempo as they were before any change. Undo brings your changes back"; enabled: root.one.changed === true; onClicked: P.reset() }
                Act { sign: "trash-2"; label: "Delete"; hint: "Delete it"; Accessible.description: "Undo brings it back"; enabled: root.one.single === false; onClicked: { if (!pause.running) { pause.restart(); P.remove() } }   // a second click of a double click would take the next one
                    Timer { id: pause; interval: 700 } }
            }
            Rectangle { width: parent.width; height: 1; color: "#2effffff" }
            ByItself { width: parent.width }
        }
    }
}

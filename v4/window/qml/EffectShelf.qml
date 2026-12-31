import QtQuick
// The effects to pick, in groups. It is one stop for Tab: in it the arrows go from one to the next, and a letter goes to the next one that begins with it.
// Not a GridView: that builds what is out of sight bit by bit, and a screen reader met tiles without a name
Scroll {
    id: root
    property string shelf: "moving"  // moving, which has those from the screen too, sound, pointer or keys
    property var lying: null         // of a strip, for its small pictures: see Preview
    property bool keyed: true        // whether the lights are keys: "Key Map" says nothing to others, whose single lights are painted instead
    property bool wide: false        // under "keys" also what moves by itself and answers presses too
    property string chosen           // the name of the one that is marked
    property int number: 0           // in D.shapes, the device that shows them
    property real least: 150
    property real tall: 96
    property int current: 0          // the stop
    signal picked(string name)
    property var pointed: null       // the entry of the tile under the pointer or with the keyboard
    property var tells: null         // a function of an entry: what a screen reader hears after what it does
    property Item finder: search     // where the words are typed: a page with room beside its tabs has its own there, and more of the effects are in sight
    readonly property var wanted: finder.words.toLowerCase().split(" ").filter(w => w)
    onShelfChanged: finder.words = ""
    readonly property int columns: Math.max(1, Math.floor(width / least))
    property string made: ""         // strip or keys: those made for such lights come first
    readonly property var all: D.effectsFor(made)    // held here: Qt reads a list of the app anew for every entry that is taken out of it
    readonly property var entries: {
        if (wanted.length)   // on all shelves, but the page for typing takes only what answers keys
            return all.filter(p => (root.keyed || p.name !== "map") && (wide || (shelf === "keys") === (p.reacts === "keys")) && wanted.every(w => (p.label + " " + p.about + " " + p.group).toLowerCase().indexOf(w) >= 0))
        const own = all.filter(p => shelf === (!p.reacts || p.reacts === "screen" ? "moving" : p.reacts) && (root.keyed || p.name !== "map"))
        return shelf === "keys" && wide ? own.concat(all.filter(p => p.keys && !p.reacts).map(p => Object.assign({}, p, {group: "Move by themselves, and answer your keys"}))) : own
    }
    readonly property var laid: {    // {spots: [{x, y}] of each entry, titles: [{text, x, y, room}], height}
        const spots = [], titles = [], named = new Set(entries.map(e => e.group)).size > 1 || wanted.length > 0, step = width / columns
        const clear = width - 190   // the search is beside the first titles, or above them if one is where it is
        let y = 0
        for (let at = 0; at < entries.length; at += columns) {   // the groups share the rows: one with a single effect would push the others out of sight
            const row = entries.slice(at, at + columns), begun = titles.length
            row.forEach((e, i) => { if (named && e.group !== (entries[at + i - 1] || {}).group) titles.push({text: e.group, x: i * step, y: y}) })
            if (!at && root.finder === search && !(titles.length && titles[titles.length - 1].x + words.advanceWidth(titles[titles.length - 1].text) + 12 < clear)) { y = 32; titles.forEach(t => t.y = y) }
            for (let i = titles.length - 1, end = at || y || root.finder !== search ? width : clear; i >= begun; i--) {   // one that is longer than its place begins further to the left
                const t = titles[i]
                t.x = Math.max(0, Math.min(t.x, end - 12 - Math.ceil(words.advanceWidth(t.text))))
                t.room = end - t.x - 10
                end = t.x
            }
            if (!at && root.finder === search && y === 0) { y = 32; for (const t of titles) t.y = 4 }   // the search is as high as other fields
            else if (titles.length > begun) y += 26
            row.forEach((e, i) => spots.push({x: i * step, y: y}))
            y += tall + 8
        }
        return {spots: spots, titles: titles, height: Math.max(0, y - 8)}
    }
    function stop() { current = Math.max(0, entries.findIndex(e => e.name === chosen)) }
    onEntriesChanged: if (!inner.activeFocus || current >= entries.length) stop()
    onChosenChanged: if (!inner.activeFocus) stop()   // while the keyboard is in here it stays where it is
    function go(e) {
        const spots = laid.spots, here = spots[current], last = spots.length - 1
        const beside = way => {      // the nearest one in the next row
            const rows = spots.map(s => (s.y - here.y) * way).filter(d => d > 0), near = Math.min(...rows)
            let best = current
            spots.forEach((s, i) => { if ((s.y - here.y) * way === near && (best === current || Math.abs(s.x - here.x) < Math.abs(spots[best].x - here.x))) best = i })
            return best
        }
        let to = -1
        if (!here) return
        if (e.key === Qt.Key_Left) to = Math.max(0, current - 1)
        else if (e.key === Qt.Key_Right) to = Math.min(last, current + 1)
        else if (e.key === Qt.Key_Up) to = beside(-1)
        else if (e.key === Qt.Key_Down) to = beside(1)
        else if (e.key === Qt.Key_Home) to = 0
        else if (e.key === Qt.Key_End) to = last
        else if (e.text.trim() && !(e.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)))
            for (let i = 1; i <= entries.length && to < 0; i++)
                if (entries[(current + i) % entries.length].label.toLowerCase().startsWith(e.text.toLowerCase())) to = (current + i) % entries.length
        if (to < 0) return
        e.accepted = true
        tiles.itemAt(to).forceActiveFocus(Qt.TabFocusReason)
    }
    contentHeight: Math.max(laid.height, 70)
    FontMetrics { id: words; font.family: family; font.pixelSize: 14; font.weight: Font.Medium }   // as Txt has them
    Search { id: search; visible: root.finder === search; z: 1; x: root.width - width - 10; width: 170; height: 28; size: 13; say: "Search for an effect" }
    Txt { visible: !root.entries.length; y: 40; width: root.width - 10; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "No effect has these words"; Accessible.role: Accessible.StaticText; Accessible.name: text }
    FocusScope {
        id: inner
        width: root.width; height: root.laid.height
        Keys.onPressed: e => root.go(e)
        Repeater {
            model: root.laid.titles.length
            Txt { required property int index; property var title: root.laid.titles[index] || title; x: title.x; y: title.y; width: title.room; height: 20; size: 14; color: T.muted; text: title.text }
        }
        Repeater {
            id: tiles
            model: root.entries.length
            Tile {
                lying: root.lying
                required property int index
                property var entry: root.entries[index] || entry
                readonly property var spot: root.laid.spots[index] || {x: 0, y: 0}
                x: spot.x; y: spot.y; width: root.width / root.columns - 10; height: root.tall
                near: y + height > root.contentY && y < root.contentY + root.height
                stop: index === root.current; onActiveFocusChanged: if (activeFocus) root.current = index
                what: entry.what; number: root.number; name: entry.label; note: entry.about + (root.tells ? " " + root.tells(entry) : ""); on: root.chosen === entry.name; onPicked: root.picked(entry.name)
                onHotChanged: if (hot) root.pointed = entry; else if (root.pointed && root.pointed.name === entry.name) root.pointed = null
            }
        }
    }
}

import QtQuick
// The page of a device that this app sets no lights of: only what it keeps itself.
Item {
    id: root
    readonly property var page: D.page
    Row {
        x: 16; y: 74; spacing: 12
        Btn { sign: "chevron-left"; hint: window.place === "gear" ? "All gear" : window.place === "adding" ? "Back to Add lights" : "Back to the " + window.place; onClicked: D.open(""); anchors.verticalCenter: parent.verticalCenter }
        Column {
            Name { device: root.page; size: 21; width: 178; wraps: true }
            Txt { text: (root.page.kind || "") + ", settings only"; size: 14; color: T.muted; height: 17 }
        }
    }
    Btn { x: 252; y: 76; width: 32; height: 32; flat: true; sign: "info"; iconSize: 17; hint: "What is known about " + root.page.name; onClicked: facts.show(root.page.id) }
    Scroll {
        x: 16; y: 130; width: 270; height: root.height - y; contentHeight: cards.height + 16
        Column {
            id: cards
            width: 260; spacing: 12
            Item {
                visible: I.now.has !== undefined; width: 260; height: visible ? kept.height : 0
                Panel { anchors.fill: parent }
                Kept { id: kept; x: 14; width: 232; device: root.page }
            }
            Txt { width: 260; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: root.page.note || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
        }
    }
}

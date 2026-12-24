import QtQuick
// Over the net while it is simulated: the node under the pointer or the keys, with its light now, and why there is none to see.
Item {
    id: root
    property var at: n => Qt.point(0, 0)      // where a node is in this item
    property real line: 124                   // where the sentence stands
    readonly property var node: L.node
    visible: L.on
    Rectangle {
        visible: L.why !== ""; x: 8; y: root.line; width: why.implicitWidth + 28; height: 34; radius: 9; color: "#f0101217"; border.width: 1; border.color: T.warn
        Txt { id: why; x: 14; height: parent.height; size: 14; text: L.why; Accessible.role: Accessible.StaticText; Accessible.name: text }
    }
    Rectangle {
        readonly property point place: visible ? root.at(root.node) : Qt.point(0, 0)
        visible: root.node.at >= 0; width: words.width + 24; height: words.height + 14; radius: 9; color: "#f0101217"; border.width: 1; border.color: "#50ffffff"
        x: Math.max(6, Math.min(place.x + 16, root.width - width - 6)); y: place.y - height - 14 < 60 ? place.y + 16 : place.y - height - 14
        Accessible.role: Accessible.StaticText; Accessible.name: visible ? root.node.text + ", " + root.node.lights : ""; Accessible.description: L.light ? "Its color now is " + L.light : ""
        Column {
            id: words
            x: 12; y: 7; width: Math.max(first.width, Math.min(lights.implicitWidth, 260)); spacing: 2
            Row { id: first; spacing: 8
                Txt { height: 20; size: 14; strong: true; text: root.node.text || "" }
                Rectangle { visible: L.light !== ""; anchors.verticalCenter: parent.verticalCenter; width: 14; height: 14; radius: 7; color: L.light || "black"; border.width: 1; border.color: "#80ffffff" }
                Txt { visible: L.light !== ""; height: 20; size: 13; color: T.muted; text: L.light === "#000000" ? "dark now" : L.light + " now" } }
            Txt { id: lights; width: Math.min(implicitWidth, 260); size: 13; color: T.muted; wrapMode: Text.WordWrap; elide: Text.ElideNone; text: root.node.lights || "" }
        }
    }
}

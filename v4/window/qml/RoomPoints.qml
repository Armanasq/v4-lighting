import QtQuick
// "Points and waves" over the picture of the room: which way the strips run, how far each device is from the last press, and when the wave is there.
Item {
    id: root
    required property var page
    visible: N.on
    function seen(p) { return page.seen(Qt.vector3d(p[0], p[1], p[2])) }
    component Way: Rectangle {      // a straight line between two places of the picture
        property point a
        property point b
        readonly property real length: Math.hypot(b.x - a.x, b.y - a.y)
        x: (a.x + b.x - length) / 2; y: (a.y + b.y - height) / 2; width: length; height: 1.5; antialiasing: true
        rotation: Math.atan2(b.y - a.y, b.x - a.x) * 180 / Math.PI
    }
    Repeater {
        model: N.strips
        Item {
            id: strip
            required property var modelData
            Repeater {
                model: strip.modelData.pieces
                Way {
                    required property var modelData
                    a: root.seen(modelData.a); b: root.seen(modelData.b); height: 1; color: "#80ffdf9e"
                    Rectangle {
                        visible: parent.length > 90; anchors.centerIn: parent; width: 18; height: 18; radius: 9; color: "#101217"; border.width: 1; border.color: T.lamp
                        Icon { anchors.centerIn: parent; anchors.horizontalCenterOffset: 1; name: "chevron-right"; size: 13; ink: T.lamp }
                    }
                }
            }
            Repeater {
                model: ["end", "start"]   // the start is on top where both meet
                Rectangle {
                    required property string modelData
                    readonly property bool first: modelData === "start"
                    readonly property point at: root.seen(strip.modelData[modelData])
                    x: at.x - width / 2; y: at.y + (first ? -height - 8 : 8); width: word.implicitWidth + 16; height: 22; radius: 11
                    color: first ? T.lamp : "#f0101217"; border.width: 1; border.color: T.lamp
                    Accessible.role: Accessible.StaticText; Accessible.name: (first ? "Start of " : "End of ") + strip.modelData.name
                    Txt { id: word; anchors.centerIn: parent; size: 13; strong: true; color: parent.first ? T.lampInk : T.lamp; text: parent.first ? "Start" : "End" }
                }
            }
        }
    }
    readonly property point from: N.start.length ? seen(N.start) : Qt.point(0, 0)
    Repeater {
        model: N.labels.length   // a number, so that what is there stays there with every press
        Way {
            required property int index
            property var modelData: N.labels[index] || modelData
            visible: modelData.line; a: root.from; b: root.seen(modelData.at)
            color: modelData.time >= 0 && N.since >= modelData.time ? T.lamp : "#9aa3b5"; opacity: modelData.time < 0 ? .4 : .9
        }
    }
    Rectangle { visible: N.start.length > 0; x: root.from.x - 7; y: root.from.y - 7; width: 14; height: 14; radius: 7; color: "#101217"; border.width: 3; border.color: T.lamp }
    // Where the labels are: at the sides, so that they cover nothing, or beside their devices if there is no room for that.
    // One below the other where they would cover each other.
    readonly property bool roomy: width > 760
    readonly property var spots: {
        const wide = 178, labels = N.labels
        const all = labels.map((l, i) => {
            const p = seen(l.at), left = p.x < width / 2
            return {i: i, x: !roomy ? Math.max(6, Math.min(p.x + 12, width - wide - 6)) : left ? 12 : width - wide - 12, y: roomy ? Math.max(64, p.y - 20) : p.y + 6, h: l.text && l.more ? 62 : 44}
        })
        all.sort((a, b) => a.y - b.y)
        for (let i = 0; i < all.length; i++) for (let j = 0; j < i; j++) if (Math.abs(all[i].x - all[j].x) < wide) all[i].y = Math.max(all[i].y, all[j].y + all[j].h + 6)
        const found = []
        for (const one of all) found[one.i] = Qt.point(one.x, one.y)
        return found
    }
    Repeater {   // from a device to its label
        model: root.roomy ? N.labels.length : 0
        Way {
            required property int index
            property var modelData: N.labels[index] || modelData
            readonly property point place: root.spots[index] || Qt.point(0, 0)
            a: root.seen(modelData.at); b: Qt.point(place.x < root.width / 2 ? place.x + 170 : place.x, place.y + 20); height: 1; color: "#38ffffff"
        }
    }
    Repeater {
        model: N.labels.length
        Rectangle {
            id: label
            required property int index
            property var modelData: N.labels[index] || modelData
            readonly property bool there: modelData.time >= 0 && N.since >= modelData.time
            readonly property point place: root.spots[index] || Qt.point(0, 0)
            x: place.x; y: place.y; width: root.roomy ? 170 : words.width + 20; height: words.height + 8; radius: 8
            color: "#e6101217"; border.width: 1; border.color: there ? T.lamp : "#40ffffff"
            Accessible.role: Accessible.StaticText; Accessible.name: [modelData.name, modelData.text, modelData.more].filter(s => s).join(", ")
            Column {
                id: words
                x: 10; y: 4; width: Math.min(150, Math.max(name.implicitWidth, what.implicitWidth, more.implicitWidth))
                Txt { id: name; width: parent.width; text: label.modelData.name; size: 13; color: T.muted }
                Txt { id: what; visible: text; width: parent.width; text: label.modelData.text; size: 14; strong: true; color: label.there ? T.lamp : T.text }
                Txt { id: more; visible: text; width: parent.width; text: label.modelData.more; size: 13; color: T.muted }
            }
        }
    }
}

import QtQuick
// A strip as it lies around the desk, from above, on its own page: with its start and end to drag, and beside it their numbers.
Item {
    id: root
    property string which                  // its id
    property bool single                   // one light, so one color
    property bool together                 // the pieces are calculated, but its controller shows one color for all
    readonly property var thing: K.one.id === which ? K.things.find(t => t.id === which) || null : null
    readonly property var box: thing ? [Math.max(K.space.width / 2, Math.abs(thing.x) + thing.across), Math.max(K.space.depth / 2, Math.abs(thing.y) + thing.down)] : [1, 1]
    property real kept: 0                  // the scale while a corner is pulled: a strip that grows under the mouse must not shrink its picture
    readonly property real s: kept || Math.max(.001, Math.min((stage.width - 80) / 2 / box[0], (stage.height - 84) / 2 / box[1]))
    onWhichChanged: K.select([which], "only")
    Txt {
        id: note
        readonly property int runs: root.thing && K.one.runs || 0
        visible: root.single || root.together || runs > 0; y: 4; width: stage.width - 8; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter; size: 14; color: T.muted
        text: root.together ? "Every piece as calculated. So far this controller shows one color for the whole strip" : root.single ? "This controller shows one color for the whole strip" : "This controller shows at most " + runs + " runs of color at once along the strip"; Accessible.role: Accessible.StaticText; Accessible.name: text
    }
    Item {
        id: stage
        y: note.visible ? note.height + 6 : 0; width: root.width - (root.wide ? 536 : 268); height: parent.height - y
        Rectangle {
            visible: !root.thing || root.thing.way !== "screen"; objectName: "desk from above"; anchors.centerIn: parent; width: K.space.width * root.s; height: K.space.depth * root.s; radius: 4; border.width: 1; border.color: "#3a3e47"
            gradient: Gradient { GradientStop { position: 0; color: "#1c1e23" } GradientStop { position: 1; color: "#141519" } }
            Txt { visible: parent.width > 200 && parent.height > 120; anchors.centerIn: parent; size: 13; color: T.muted; text: "Your desk from above" }
        }
        Loader {
            active: root.thing !== null; anchors.fill: parent
            sourceComponent: root.thing && root.thing.way === "screen" ? front : above
            Component { id: front; StripFront {} }
            Component { id: above; Item {
                Item { x: stage.width / 2 + root.thing.x * root.s; y: stage.height / 2 + root.thing.y * root.s; rotation: root.thing.angle
                    StripView { thing: root.thing; mm: root.s; body: false }
                    StripView { thing: root.thing; mm: root.s } }
                PartMarks { visible: root.thing.way === "segments"; onPullingChanged: root.kept = pulling ? root.s : 0; Component.onDestruction: root.kept = 0; anchors.fill: parent; s: root.s; origin: Qt.point(stage.width / 2, stage.height / 2) }
                EndMarks { visible: root.thing.way === ""; anchors.fill: parent; thing: root.thing; s: root.s; origin: Qt.point(stage.width / 2, stage.height / 2); bounds: Qt.rect(0, 0, stage.width, stage.height) }
            } }
        }
    }
    readonly property bool wide: width > 780
    Component { id: way; StripWay {} }
    Component { id: parts; StripParts {} }
    Component { id: monitor; StripScreen { picture: false } }
    Scroll {
        x: stage.width + 12; width: 256; height: parent.height; contentHeight: numbers.height
        Column {
            id: numbers; width: parent.width - 10; spacing: 16
            StripStart { picture: false; numbers: !root.wide; width: parent.width }
            Loader { active: !root.wide && Y.now.way !== "screen"; visible: active; width: parent.width; sourceComponent: Y.now.way ? parts : way }
        }
    }
    Scroll {
        visible: root.wide; x: stage.width + 280; width: 256; height: parent.height; contentHeight: list.height
        Loader { id: list; active: parent.visible; width: parent.width - 10; sourceComponent: Y.now.way === "screen" ? monitor : Y.now.way ? parts : way }
    }
}

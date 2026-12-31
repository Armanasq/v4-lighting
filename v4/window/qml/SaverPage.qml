import QtQuick
import QtQuick.Controls.Basic as C
// Screen savers that play over the monitor, the keys and the wall: a large moving preview of the whole place, all of them below it, and at the right when they come and what they are like.
Item {
    id: root
    readonly property var all: X.all
    readonly property var one: X.one
    readonly property real side: Math.min(380, Math.max(330, width * .27))
    // Each picture has a shader of its own, and making one takes a moment: one after the other, so that the window answers in between
    property int drawn: 0
    Timer { running: X.world !== null && root.drawn < shelf.count + 3; repeat: true; interval: 1; onTriggered: root.drawn++ }
    Component.onCompleted: X.open()
    Component.onDestruction: X.close()

    Row {
        x: 24; y: 74; spacing: 14; height: 40
        Txt { height: parent.height; text: "Screen saver"; size: 25; strong: true }
        Txt { height: parent.height; width: tried.x - x - 40; size: 14; wrapMode: Text.WordWrap; maximumLineCount: 2; color: D.messageIsTrouble ? T.warn : T.muted
            text: D.message || "Moves through your keys, your monitor and your wall as if they were one place"; Accessible.role: Accessible.StaticText; Accessible.name: text }
    }
    Btn { id: tried; anchors.right: room.right; y: 76; height: 38; primary: true; sign: "maximize"; text: "Try it now"; hint: "Plays on your monitors and lights until you press a key or move the mouse"; onClicked: X.tryIt() }

    SaverRoom {
        id: room
        drawn: root.drawn
        x: 24; y: 126; width: root.width - 48 - root.side - 20; height: root.height - y - 24 - shelf.height - words.height - 26
        Accessible.role: Accessible.Graphic; Accessible.name: "Preview of " + root.one.label + " in your place"
        Rectangle { anchors.fill: parent; color: "transparent"; border.width: 1; border.color: "#22ffffff" }
    }
    Column {
        id: words
        x: 24; y: room.y + room.height + 12; width: room.width; spacing: 2
        Txt { width: parent.width; size: 16; wrapMode: Text.WordWrap; text: root.one.about }
        Txt { width: parent.width; size: 14; wrapMode: Text.WordWrap; color: T.muted; text: root.one.how }
    }
    GridView {      // as many as fit whole, in two rows where there is room, and arrows to the others
        id: shelf
        readonly property int rows: root.height > 740 ? 2 : 1
        readonly property bool more: X.worlds.length > fit * rows
        readonly property int fit: Math.max(2, Math.round(room.width / 164))
        x: 24 + (more ? 30 : 0); width: room.width - (more ? 60 : 0); height: rows * cellHeight; y: root.height - height - 12
        cellWidth: Math.floor(width / fit); cellHeight: rows > 1 ? 104 : 116
        flow: GridView.FlowTopToBottom; clip: true; boundsBehavior: Flickable.StopAtBounds; snapMode: GridView.SnapToRow
        model: X.worlds; cacheBuffer: 4000
        function show() {      // the chosen one, once the size is settled: asked earlier the view would begin with it and leave out those before
            const at = Math.max(0, model.findIndex(one => one.name === root.all.saver)), columns = Math.ceil(count / rows)
            contentX = Math.max(0, Math.min(columns - fit, Math.floor(at / rows) - fit + 1)) * cellWidth
        }
        Component.onCompleted: Qt.callLater(show)
        onRowsChanged: Qt.callLater(show)
        onFitChanged: Qt.callLater(show)
        function go(by) { contentX = Math.max(0, Math.min(contentWidth - width, Math.round(contentX / cellWidth + by * (fit - 1)) * cellWidth)) }
        Behavior on contentX { enabled: !shelf.moving; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        WheelHandler { acceptedDevices: PointerDevice.Mouse; onWheel: e => shelf.contentX = Math.max(0, Math.min(shelf.contentWidth - shelf.width, shelf.contentX - e.angleDelta.y)) }
        delegate: C.AbstractButton {
            id: card
            required property var modelData
            required property int index
            readonly property bool on: root.all.saver === modelData.name
            readonly property bool hot: over.hovered || visualFocus
            property var world: null
            function look() { world = modelData.name === "any" ? null : X.still(modelData.name) }
            function go(by) { const next = shelf.itemAtIndex(index + by); if (next) next.forceActiveFocus(Qt.TabFocusReason) }
            width: shelf.cellWidth; height: shelf.cellHeight; focusPolicy: Qt.StrongFocus
            Accessible.role: Accessible.RadioButton; Accessible.name: modelData.label; Accessible.description: modelData.about; Accessible.checked: on
            onClicked: X.choose(modelData.name)
            Keys.onReturnPressed: clicked(); Keys.onEnterPressed: clicked(); Keys.onLeftPressed: go(-shelf.rows); Keys.onRightPressed: go(shelf.rows); Keys.onUpPressed: go(-1); Keys.onDownPressed: go(1)
            onActiveFocusChanged: if (activeFocus) shelf.positionViewAtIndex(index, GridView.Contain)
            Component.onCompleted: look()
            Connections { target: X; function onPlayed() { card.look() } }
            FrameAnimation { running: card.hot && card.world !== null; onTriggered: if (card.world) card.world.tick() }
            HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
            background: Item {
                Rectangle { id: glass; x: 4; y: 4; width: parent.width - 8; height: parent.height - 30; radius: 8; color: "#050608"; clip: true
                    SaverPicture {      // the middle of the picture, as high as there is room for
                        anchors.fill: parent; visible: card.world !== null; world: root.drawn > card.index + 2 ? card.world : null
                        readonly property var at: X.screens[0] || [0, 0, 16, 9]
                        readonly property real high: Math.min(at[3], at[2] * height / width)
                        rect: Qt.vector4d(at[0], at[1] + (at[3] - high) / 2, at[2], high)
                    }
                    Icon { visible: card.world === null; anchors.centerIn: parent; name: "refresh-cw"; size: 28; ink: T.muted }
                }
                Rectangle { anchors.fill: glass; anchors.margins: -2; radius: 10; color: "transparent"; border.width: card.visualFocus || card.on ? 2 : 1; border.color: card.visualFocus ? T.text : card.on ? T.lamp : card.hot ? "#80ffffff" : "#22ffffff" }
            }
            contentItem: Txt { topPadding: card.height - 26; verticalAlignment: Text.AlignTop; horizontalAlignment: Text.AlignHCenter; size: 14; text: card.modelData.label; strong: card.on; color: card.on ? T.lamp : T.text }
        }
    }

    Repeater {
        model: shelf.more ? 2 : 0
        Btn { required property int index; x: index ? 24 + room.width - width : 24; y: shelf.y + 4; width: 26; height: shelf.cellHeight - 30; flat: true; sign: index ? "chevron-right" : "chevron-left"; hint: index ? "More screen savers" : "Screen savers before these"
            enabled: index ? shelf.contentX < shelf.contentWidth - shelf.width - 2 : shelf.contentX > 2; onClicked: shelf.go(index ? 1 : -1) }
    }
    Scroll {
        id: scroll
        x: root.width - root.side - 24; y: 74; width: root.side + 14; height: root.height - y - 16; contentHeight: page.implicitHeight + 16
        Column {
            id: page
            width: root.side; spacing: 14
            Group {
                Setting {
                    label: "Comes by itself"; trouble: root.all.trouble !== "" || root.all.when !== ""
                    about: root.all.trouble || root.all.when || "When nobody has touched the computer for a while. Never during films, calls or games."
                    Toggle { say: "Screen saver comes by itself"; checked: root.all.on; onToggled: X.set("on", checked) }
                }
                Amount { visible: root.all.on; label: "After"; low: 1; high: 60; value: root.all.minutes; shown: root.all.minutes + " min"; onMoved: (v, drag) => X.set("minutes", v, drag) }
                Setting { visible: root.all.on; label: "Also on battery"; Toggle { say: "Also on battery"; checked: root.all.battery; onToggled: X.set("battery", checked) } }
                Txt { visible: root.all.wayland; width: parent.width; bottomPadding: 10; wrapMode: Text.WordWrap; size: 14; color: T.muted
                    text: "On Wayland the app can't see whether a window fills the screen. Films and calls that ask the system to stay awake are still respected." }
            }
            Group {
                visible: root.one.name !== "any"
                title: root.one.label
                Repeater {
                    model: root.one.asks
                    Column {
                        id: ask
                        required property var modelData
                        width: parent.width; bottomPadding: 12; spacing: 4
                        Txt { text: ask.modelData.label; size: 14; color: T.muted; height: 22 }
                        Choice { width: parent.width; say: ask.modelData.label; value: ask.modelData.options.find(o => o.name === ask.modelData.value).label
                            options: ask.modelData.options.map(o => o.label); onPicked: name => X.setOne(ask.modelData.key, ask.modelData.options.find(o => o.label === name).name) }
                    }
                }
                Txt { text: "Colors"; size: 14; color: T.muted; height: 24 }
                Flow {
                    width: parent.width; spacing: 8; bottomPadding: 10
                    Repeater { model: root.one.sets
                        C.AbstractButton {
                            id: set
                            required property var modelData
                            width: (parent.width - 8 * (root.one.sets.length - 1)) / Math.max(1, root.one.sets.length); height: 46; focusPolicy: Qt.StrongFocus
                            Accessible.role: Accessible.RadioButton; Accessible.name: "Colors " + modelData.label; Accessible.checked: modelData.on
                            onClicked: X.setOne("colors", modelData.colors)
                            Keys.onReturnPressed: clicked(); Keys.onEnterPressed: clicked()
                            HoverHandler { id: aim; cursorShape: Qt.PointingHandCursor }
                            background: Rectangle { radius: 8; color: T.well; border.width: set.visualFocus || set.modelData.on ? 2 : 1; border.color: set.visualFocus ? T.text : set.modelData.on ? T.lamp : aim.hovered ? T.line : "#33ffffff"
                                Row { x: 8; y: 8; Repeater { model: set.modelData.colors; Rectangle { required property string modelData; width: (set.width - 16) / set.modelData.colors.length; height: 8; color: modelData } } } }
                            contentItem: Txt { topPadding: 14; horizontalAlignment: Text.AlignHCenter; size: 13; text: set.modelData.label; color: set.modelData.on ? T.lamp : T.text }
                        }
                    }
                }
                Row {
                    height: 44; spacing: 10
                    Repeater { model: root.one.colors.length; Swatch { required property int index; color: root.one.colors[index] || "black"; say: "Color " + (index + 1); onPicked: (c, drag) => X.setColor(index, c, drag) } }
                }
                Amount { visible: root.one.much.low !== undefined; label: root.one.much.label || ""; low: root.one.much.low || 0; high: root.one.much.high || 1; value: root.one.much.value || 0; shown: "" + root.one.much.value; onMoved: (v, drag) => X.setOne("much", v, drag) }
                Amount { label: "Pace"; low: 40; high: 200; step: 5; value: root.one.pace; shown: root.one.pace + " %"; onMoved: (v, drag) => X.setOne("pace", v, drag) }
                Btn { visible: !root.one.usual; sign: "rotate-ccw"; text: "As it was"; hint: "The usual colors and settings of " + root.one.label; onClicked: X.usual() }   // itself in the column, not in something that hides: so it hands the keyboard on
            }
            Group {
                title: "Monitors and lights"
                Setting { visible: root.all.monitors > 1; label: "Plays on"
                    Segment { size: 14; pad: 10; value: root.all.screens; options: [{name: "all", label: "All monitors"}, {name: "main", label: "The main one"}]; onPicked: n => X.set("screens", n) } }
                Setting { label: "Lights go on when the screen goes off"; about: "The picture ends then, the light does not."
                    Toggle { say: "Lights go on when the screen goes off"; checked: root.all.after; onToggled: X.set("after", checked) } }
                Setting { label: "Wake me softly"; about: "The first touch sends a wave of light through the place, and then it ends. A second touch ends it at once."
                    Toggle { say: "Wake me softly"; checked: root.all.softly; onToggled: X.set("softly", checked) } }
                Amount { label: "Lights early or late"; low: -150; high: 150; step: 5; value: root.all.late; shown: !root.all.late ? "as measured" : Math.abs(root.all.late) + (root.all.late < 0 ? " ms earlier" : " ms later"); onMoved: (v, drag) => X.set("late", v, drag) }
                Txt { width: parent.width; bottomPadding: 12; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "Only if your eye sees the wall before or after the picture." }
            }
            Group {
                Row {
                    width: parent.width; spacing: 12; topPadding: 6; bottomPadding: 10
                    Icon { name: "info"; size: 18; ink: T.muted; y: 9 }
                    Txt { width: parent.width - 30; wrapMode: Text.WordWrap; size: 14; color: T.muted
                        text: "This is not a lock. Anybody can end it with a key. Your system's own lock, screen off and sleep stay as they are and come first." }
                }
            }
        }
    }
}

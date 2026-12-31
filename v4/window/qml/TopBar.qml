import QtQuick
import QtQuick.Controls.Basic as C
// Always in reach: the profile, undo, brightness, and all lights on or off.
Item {
    id: root
    height: 60; z: 10
    function ask(id) { window.asked = id; D.open(id) }
    readonly property real notice: D.apart.length || D.instead ? 30 : 0    // the room that the notice needs below the bar
    readonly property string among: { const all = D.profiles; return all.filter(p => p.favorite).length > 1 ? ", among your favorites" : "" }
    readonly property var offered: { const all = D.profiles; return all.filter(p => !p.single) }   // those made for one device are on the page of all profiles
    function pick(name) { list.close(); D.show(name) }      // not in the entry itself, which is gone once the list is closed
    Rectangle { anchors.fill: parent; gradient: Gradient { GradientStop { position: 0; color: "#f01a1d23" } GradientStop { position: 1; color: "#e60d0f13" } } }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: "#2effffff" }
    Row {
        x: 24; height: parent.height; spacing: 10
        Segment { anchors.verticalCenter: parent.verticalCenter; height: 38; size: 15; value: D.page.id ? "" : window.place; pad: root.width < 1300 ? 9 : 14; options: [{name: "gear", label: "Gear"}, {name: "desk", label: "Desk"}].concat(R.able ? [{name: "room", label: "Room"}] : [], [{name: "saver", label: root.width < 1300 ? "Saver" : "Screen saver"}]); onPicked: n => window.go(n) }
        Rectangle { id: lamp; Accessible.role: Accessible.StaticText; Accessible.name: D.status.text; width: 9; height: 9; radius: 5; anchors.verticalCenter: parent.verticalCenter; color: D.status.good ? D.status.busy || D.status.dark === true ? T.muted : T.lamp : T.warn
            HoverHandler { id: lampOver; margin: 10 }
            Tip { text: words.visible && !words.truncated && words.text === D.status.text ? "" : D.status.text; hovered: lampOver.hovered || wordsOver.hovered }
        }
        Txt { id: words   // whole, or its most important part, or as much as there is room for
            readonly property real room: middle.x - 24 - lamp.x - 19 - 14
            visible: room > 60; width: Math.min(implicitWidth, room); height: parent.height; text: whole.advanceWidth < room ? D.status.text : D.status.short || D.status.text; color: D.status.good ? T.muted : T.warn; size: 15
            TextMetrics { id: whole; font: words.font; text: D.status.text }
            HoverHandler { id: wordsOver } }
    }
    Row {
        id: middle
        x: Math.min((root.width - width) / 2, always.x - width - 14); height: parent.height; spacing: 6
        Btn { flat: true; sign: "chevron-left"; hint: "Previous profile" + root.among; anchors.verticalCenter: parent.verticalCenter; onClicked: D.step(-1) }
        C.AbstractButton {
            id: profile
            width: root.width < 1200 ? 256 : 300; height: 42; anchors.verticalCenter: parent.verticalCenter
            Accessible.name: "Profile " + D.current; Accessible.description: "Opens the list of profiles"
            onClicked: list.visible ? list.close() : list.open()
            Keys.onReturnPressed: clicked()
            Keys.onEnterPressed: clicked()
            HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
            background: Rectangle { radius: 10; color: T.well; border.width: profile.visualFocus ? 2 : 1; border.color: over.hovered || profile.visualFocus || list.visible ? T.lamp : "#3affffff" }
            contentItem: Item {
                Txt { y: 3; anchors.horizontalCenter: parent.horizontalCenter; width: Math.min(implicitWidth, profile.width - 70); text: D.current; size: 17; strong: true; height: 22 }
                Strip { y: 28; x: 16; width: profile.width - 32; height: 5; colors: D.currentColors }
                Icon { name: "chevron-down"; size: 16; ink: T.muted; x: parent.width - 28; y: 7 }
            }
            C.Popup {
                id: list
                y: 48; width: 300; height: Math.min(Math.min(names.count * 46 + 16, 520) + (heeds.visible ? heeds.height + 8 : 0), most); padding: 8
                readonly property real most: window.height - 72   // it stays in the window, where it is as large as ever while the page is drawn smaller. Both of its parts scroll
                focus: true; onOpened: { names.currentIndex = names.model.findIndex(p => p.name === D.current); names.forceActiveFocus(Qt.TabFocusReason) }
                closePolicy: C.Popup.CloseOnEscape | C.Popup.CloseOnPressOutsideParent
                enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: T.quick } }
                background: Panel { Rectangle { z: -1; anchors.fill: parent; radius: 12; color: "#14161b" } }
                contentItem: Item {
                  function on(forward) { list.contentItem.Window.activeFocusItem.nextItemInFocusChain(forward).forceActiveFocus(forward ? Qt.TabFocusReason : Qt.BacktabFocusReason) }
                  Keys.onTabPressed: on(true)   // Qt stops in a popup at what is scrolled out of sight
                  Keys.onBacktabPressed: on(false)
                  Scroll {   // the devices that will not show what is picked here
                    id: heeds
                    visible: D.apart.length > 0; width: parent.width; anchors.bottom: parent.bottom
                    height: Math.min(contentHeight, Math.max(list.most / 2, list.most - 24 - names.count * 46)); contentHeight: told.height
                   Column {
                    id: told
                    width: parent.width
                    Rectangle { width: parent.width; height: 1; color: "#2effffff" }
                    Repeater {
                        model: D.apart.length
                        Item {
                            id: heed
                            required property int index
                            property var one: D.apart[index] || one
                            width: heeds.width - 10; height: 26 + why.height + (one.waits ? 12 : 42)
                            Accessible.role: Accessible.StaticText; Accessible.name: one.name + ": " + one.text
                            Icon { x: 12; y: 9; size: 16; name: heed.one.waits ? "triangle-alert" : "unlink"; ink: heed.one.waits ? T.warn : T.lamp }
                            Txt { x: 36; y: 6; height: 20; width: parent.width - (tell.visible ? 44 + tell.width : 44); size: 14; strong: true; text: heed.one.name }
                            Txt { id: why; x: 36; y: 26; width: parent.width - 44; size: 13; wrapMode: Text.WordWrap; color: heed.one.waits ? T.warn : T.muted; text: heed.one.text }
                            Btn { id: tell; visible: heed.one.asks === true; anchors.right: parent.right; y: 4; height: 24; size: 13; text: "Tell it"; Accessible.name: "Tell what feeds " + heed.one.name; onClicked: { const id = heed.one.id; list.close(); root.ask(id) } }
                            Btn { visible: !heed.one.waits; x: 36; y: 30 + why.height; height: 30; size: 13; sign: "link"; iconSize: 15; text: "With the others again"; Accessible.name: heed.one.name + ", with the others again"; hint: heed.one.name + " shows the chosen profile again"; onClicked: D.setMode(heed.one.id, "flow") }
                        }
                    }
                   }
                  }
                  ListView {
                    id: names
                    focus: true
                    width: parent.width; height: parent.height - (heeds.visible ? heeds.height + 8 : 0)
                    clip: true; model: list.visible ? root.offered : []; boundsBehavior: Flickable.StopAtBounds
                    delegate: C.AbstractButton {
                        id: entry
                        required property var modelData
                        width: ListView.view.width; height: 46
                        Accessible.name: modelData.name
                        onClicked: root.pick(modelData.name)
                        Keys.onReturnPressed: root.pick(modelData.name); Keys.onEnterPressed: root.pick(modelData.name)
                        HoverHandler { id: hot; cursorShape: Qt.PointingHandCursor }
                        background: Rectangle { radius: 8; color: modelData.name === D.current ? "#26ffdf9e" : hot.hovered ? "#16ffffff" : "transparent"; border.width: entry.activeFocus ? 2 : 0; border.color: T.lamp }
                        contentItem: Item {
                            Txt { x: 12; y: 6; width: parent.width - 48; height: 20; text: modelData.name; strong: modelData.name === D.current; color: modelData.name === D.current ? T.lamp : T.text }
                            Strip { x: 12; y: 31; width: parent.width - 24; height: 4; colors: modelData.colors }
                            Icon { visible: modelData.favorite; name: "star"; size: 14; ink: T.lamp; x: parent.width - 28; y: 9 }
                        }
                    }
                  }
                }
            }
        }
        C.AbstractButton {   // under the profile, where the page leaves room for it
            id: tab
            readonly property var first: D.apart[0] || {name: "", text: "", waits: false}
            readonly property int alike: { const all = D.apart; return all.filter(d => d.waits === first.waits).length }
            readonly property bool several: alike > 1
            parent: root; visible: (D.apart.length > 0 || D.instead !== "") && !list.visible; z: 1
            x: Math.max(24, Math.min(middle.x + profile.x + (profile.width - width) / 2, root.width - width - 24)); y: 63; height: 24; width: Math.min(said.implicitWidth + 44, root.width - 48)
            Accessible.name: said.text; Accessible.description: first.asks && !several && !D.instead ? "Opens the questions about it" : "Opens the list of profiles"
            onClicked: first.asks && !several && !D.instead ? root.ask(first.id) : list.visible ? list.close() : list.open()
            Keys.onReturnPressed: clicked()
            Keys.onEnterPressed: clicked()
            HoverHandler { cursorShape: Qt.PointingHandCursor }
            Tip { text: said.truncated ? said.text : "" }   // a long one is cut off in a small window
            background: Rectangle { radius: 11; color: "#f0101217"; border.width: tab.visualFocus ? 2 : 1; border.color: tab.visualFocus ? T.text : tab.first.waits ? T.warn : "#8cffdf9e" }
            contentItem: Item {
                Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; size: 13; name: tab.first.waits ? "triangle-alert" : "unlink"; ink: tab.first.waits ? T.warn : T.lamp }
                Txt { id: said; x: 29; height: parent.height; width: parent.width - 39; size: 13; color: tab.first.waits ? T.warn : T.text
                    text: D.instead ? D.instead : tab.several ? tab.alike + (tab.first.waits ? " devices wait" : " devices have a profile of their own") : tab.first.name + (tab.first.waits ? ": " + tab.first.text : " has a profile of its own") }
            }
        }
        Btn { flat: true; sign: "chevron-right"; hint: "Next profile" + root.among; anchors.verticalCenter: parent.verticalCenter; onClicked: D.step(1) }
        Btn { flat: true; sign: "layout-grid"; hint: "All profiles, and ready-made ones"; checked: (window.place === "profiles" || window.place === "studio") && !D.page.id; anchors.verticalCenter: parent.verticalCenter; onClicked: window.go("profiles") }
    }
    Row {
        id: always
        anchors.right: parent.right; anchors.rightMargin: 24; anchors.verticalCenter: parent.verticalCenter; spacing: 6
        Btn { flat: true; sign: "undo-2"; hint: D.undoText ? "Undo: " + D.undoText : "Nothing to undo"; keys: O.ownKeys[0][1]; enabled: D.undoText !== ""; onClicked: D.undo() }
        Btn { flat: true; sign: "redo-2"; hint: D.redoText ? "Do again: " + D.redoText : "Nothing to do again"; keys: O.ownKeys[1][1]; enabled: D.redoText !== ""; onClicked: D.redo() }
        Item { width: 8; height: 1 }
        Icon { name: "sun"; ink: T.lamp; size: 19; anchors.verticalCenter: parent.verticalCenter }
        Fader { width: 150; from: 0; to: 100; stepSize: 1; value: D.brightness; say: "Brightness of all lights"; tip: say; keys: O.ownKeys[3][1]; anchors.verticalCenter: parent.verticalCenter; onChanged: (v, drag) => D.setBrightness(v, drag) }
        Txt { text: D.brightness + " %"; width: 42; strong: true; horizontalAlignment: Text.AlignRight; anchors.verticalCenter: parent.verticalCenter }
        Item { width: 8; height: 1 }
        Btn { flat: true; sign: "settings"; hint: "Settings"; keys: O.ownKeys[4][1]; checked: window.place === "settings" && !D.page.id; onClicked: window.go("settings") }
        Btn { sign: "power"; hint: D.off ? "Turn the lights on" : "Turn the lights off"; checked: !D.off; onClicked: D.togglePower() }
    }
}

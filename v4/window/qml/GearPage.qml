import QtQuick
// Every device found: all that is lit in one picture as it stands, and a list to set each. A click in either opens the device.
Item {
    id: root
    readonly property var found: D.devicesFound     // held: each question for it is answered anew
    readonly property var lit: found.filter(d => d.lit)
    readonly property var waiting: [...found.filter(d => !d.lit && d.trying), ...found.filter(d => !d.lit && !d.trying)]     // what was just switched on and stays dark is looked for first
    property string pointed                          // the device under the mouse, in the picture or in the list
    Item {   // what the app can fix by itself
        id: help
        property string read: ""   // the offer that was opened
        property string whole: ""  // and the one whose whole text is shown
        readonly property bool brief: D.status.brief !== "" && whole !== D.status.action
        readonly property bool more: !D.status.offer || read === D.status.action   // an offer is one line, and what it means is read before its button is there
        visible: D.status.action !== ""; x: 24; y: 76; z: 2; width: side.x - 48; height: Math.max(64, asks.implicitHeight + 28)
        Panel { anchors.fill: parent; lit: !D.status.offer }
        Icon { x: 20; anchors.verticalCenter: parent.verticalCenter; name: D.status.offer ? "info" : "triangle-alert"; ink: D.status.offer ? T.muted : T.warn; size: 22 }
        Txt { id: asks; x: 56; height: parent.height; width: parent.width - x - buttons.width - 28; wrapMode: Text.WordWrap; text: (D.status.offer ? D.status.says : D.status.text) + ". " + (help.more ? help.brief ? D.status.brief : D.status.about : "") }
        Row { id: buttons; anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter; spacing: 8
            Btn { visible: help.more && D.status.brief !== ""; flat: true; text: help.brief ? "Details" : "Less"; onClicked: help.whole = help.brief ? D.status.action : "" }
            Btn { primary: !D.status.offer; text: help.more ? D.status.action : "What changes"; onClicked: { if (help.more) D.fix(); else help.read = D.status.action } } }
    }
    Stage {
        id: picture; ids: root.lit.map(d => d.id); away: root.lit.filter(d => d.away).map(d => d.id)
        x: 0; y: help.visible ? help.y + help.height + 8 : 60; width: parent.width; aside: parent.width - side.x; height: parent.height - y; visible: root.lit.length > 0
        onOpened: id => D.open(id)
        onPointedChanged: root.pointed = pointed
        Binding on pointed { value: root.pointed }
    }
    Plate {   // the name of what is pointed at, on a plate, as light may be below it
        readonly property var one: root.lit.find(d => d.id === root.pointed) || null
        visible: picture.visible && one !== null; x: (side.x - width) / 2; y: root.height - 46; size: 15; height: 30; text: one ? one.name + ", " + one.kind.toLowerCase() : ""
    }
    NothingHere { visible: !root.found.length; x: (side.x - width) / 2; y: 60 + (root.height - 60 - height) / 2 }
    Column { visible: root.found.length > 0 && !root.lit.length; width: side.x - 96; x: 48; y: root.height / 2; spacing: 6
        Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; size: 20; strong: true; text: "None of your lights is lit yet" }
        Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; color: T.muted; text: "The list says why, and what helps" } }
    Rectangle {   // what was done or did not work
        visible: said.text !== ""; x: 24; y: root.height - height - 16; width: Math.min(said.implicitWidth + 28, side.x - 48); height: said.height + 14; radius: 9; color: "#f0101217"; border.width: 1; border.color: D.messageIsTrouble ? T.warn : T.line
        Txt { id: said; x: 14; y: 7; width: Math.min(implicitWidth, side.x - 76); size: 14; wrapMode: Text.WordWrap; maximumLineCount: 3; color: D.messageIsTrouble ? T.warn : T.text; text: D.message; Accessible.role: Accessible.StaticText; Accessible.name: text } }
    Item {
        id: side
        anchors.right: parent.right; anchors.rightMargin: 24; y: 76; width: 400; height: parent.height - y - 24
        Panel { anchors.fill: parent }
        Txt { x: 20; y: 12; height: 28; width: add.x - 28; text: "Your gear"; size: 21; strong: true; Accessible.role: Accessible.Heading; Accessible.name: text }
        Txt { x: 20; y: 40; height: 20; width: add.x - 28; size: 14; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text
            text: D.searchBusy && !root.found.length ? "Searching" : root.found.length + (root.found.length === 1 ? " device found, " : " devices found, ") + (D.off ? "all off" : D.brightness === 0 ? "all at 0 %" : root.lit.filter(d => d.state === "Lit" && !d.waits || d.own).length + " lit") }
        Btn { id: add; anchors.right: parent.right; anchors.rightMargin: 14; y: 18; sign: "plus"; text: "Add lights"; hint: "What is connected but not lit, and lights on the network, over Bluetooth or on a serial port"; onClicked: window.go("adding") }
        Scroll {
            x: 8; y: 74; width: parent.width - 12; height: parent.height - y - 56; contentHeight: list.height
            Column {
                id: list
                width: parent.width - 8
                Repeater { model: root.lit.length   // a number: with the list itself every edit would make new rows and end a drag
                    LitCard { required property int index; device: root.lit[index] || device; page: root; width: list.width } }
                Txt { visible: root.waiting.length > 0; x: 12; height: 36; size: 14; color: T.muted; verticalAlignment: Text.AlignBottom; bottomPadding: 6; text: root.waiting.some(d => !d.unlit && !d.controller) ? "Not lit" : "Also connected"; Accessible.role: Accessible.Heading; Accessible.name: text }
                Repeater { model: root.waiting.length; WaitingCard { required property int index; device: root.waiting[index] || device; width: list.width } }
            }
        }
        Rectangle { x: 12; width: parent.width - 24; height: 1; y: parent.height - 53; color: "#1effffff" }
        Row {
            x: 10; y: parent.height - 45; spacing: 2
            Btn { flat: true; size: 14; iconSize: 16; sign: "activity"; text: "Cooling"; hint: "Temperatures, and speeds of fans and pumps"; onClicked: window.go("cooling") }
            Btn { flat: true; size: 14; iconSize: 16; sign: "sliders-horizontal"; text: "Calibration"; hint: M.due ? "Something is due" : "What was measured on your devices"; onClicked: window.go("calibration")
                Rectangle { visible: M.due; x: parent.width - 11; y: 1; width: 12; height: 12; radius: 6; color: T.lamp; border.width: 2; border.color: "#101217" } }
            Btn { visible: root.found.length > 0; flat: true; size: 14; iconSize: 16; sign: "refresh-cw"; text: D.searchBusy ? "Searching" : "Search again"; hint: D.searchText; enabled: !D.searchBusy; onClicked: D.search() }
        }
    }
}

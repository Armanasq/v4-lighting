import QtQuick
import QtQuick.Controls.Basic as C
// Every device found, with its light as it is now. Point at one and open it.
C.ScrollView {
    id: root
    readonly property var lit: D.devicesFound.filter(d => d.lit)
    readonly property var waiting: D.devicesFound.filter(d => !d.lit)
    // Few devices get larger pictures instead of an empty lower half, and four fit without scrolling.
    readonly property real rest: height - 60 - 58 - 24 - (help.visible ? help.height + 16 : 0) - (waiting.length ? Math.ceil(waiting.length / 3) * 212 : 0)
    readonly property real tall: Math.max(330, Math.min(620, rest / Math.ceil(lit.length / 2) - 16))
    contentWidth: availableWidth
    topPadding: 60
    Column {
        x: 24; width: root.availableWidth - 48; spacing: 16; bottomPadding: 24
        Item {
            width: parent.width; height: 58
            Txt { id: title; y: 12; text: "Your gear"; size: 25; strong: true; height: 40 }
            Txt { id: count; x: title.width + 16; y: 15; height: 40; size: 15; color: T.muted
                text: D.searchBusy && !D.devicesFound.length ? "Searching" : D.devicesFound.length + (D.devicesFound.length === 1 ? " device found, " : " devices found, ") + (D.off ? "all off" : root.lit.filter(d => d.state === "Lit" || d.own).length + " lit") }
            Btn { id: again; anchors.right: parent.right; y: 14; sign: "refresh-cw"; text: D.searchBusy ? "Searching" : "Search again"; enabled: !D.searchBusy; onClicked: D.search() }
            Btn { id: add; anchors.right: again.left; anchors.rightMargin: 8; y: 14; sign: "plus"; text: "Add lights"; hint: "What is connected but not lit"; onClicked: window.go("adding") }
            Btn { id: measure; anchors.right: add.left; anchors.rightMargin: 8; y: 14; sign: "sliders-horizontal"; text: "Calibration"; hint: M.due ? "Something is due" : "What was measured on your devices"; onClicked: window.go("calibration")
                Rectangle { visible: M.due; x: parent.width - 7; y: -3; width: 12; height: 12; radius: 6; color: T.lamp; border.width: 2; border.color: "#101217" } }
            Btn { id: more; anchors.right: measure.left; anchors.rightMargin: 8; y: 14; sign: "settings"; text: "Settings"; hint: "When the lights go off, profiles for apps, start at login"; onClicked: window.go("settings") }
            Btn { id: cooling; anchors.right: more.left; anchors.rightMargin: 8; y: 14; sign: "activity"; text: "Cooling"; hint: "Temperatures, and speeds of fans and pumps"; onClicked: window.go("cooling") }
            Txt { x: count.x + count.width + 16; width: cooling.x - 14 - x; horizontalAlignment: Text.AlignRight; y: 14; height: 36; size: 14; color: D.messageIsTrouble && D.message ? T.warn : T.muted; text: D.message || D.searchText }
        }
        Item {   // what the app can fix by itself
            id: help
            property string read: ""   // the offer that was opened
            property string whole: ""  // and the one whose whole text is shown
            readonly property bool brief: D.status.brief !== "" && whole !== D.status.action
            readonly property bool more: !D.status.offer || read === D.status.action   // an offer is one line, and what it means is read before its button is there
            visible: D.status.action !== ""; width: parent.width; height: Math.max(64, asks.implicitHeight + 28)
            Panel { anchors.fill: parent; lit: !D.status.offer }
            Icon { x: 20; anchors.verticalCenter: parent.verticalCenter; name: D.status.offer ? "info" : "triangle-alert"; ink: D.status.offer ? T.muted : T.warn; size: 22 }
            Txt { id: asks; x: 56; height: parent.height; width: parent.width - (details.visible ? 360 : 260); wrapMode: Text.WordWrap; text: (D.status.offer ? D.status.says : D.status.text) + ". " + (help.more ? help.brief ? D.status.brief : D.status.about : "") }
            Btn { id: details; visible: help.more && D.status.brief !== ""; anchors.right: go.left; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; flat: true; text: help.brief ? "Details" : "Less"; onClicked: help.whole = help.brief ? D.status.action : "" }
            Btn { id: go; anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter; primary: !D.status.offer; text: help.more ? D.status.action : "What changes"; onClicked: { if (help.more) D.fix(); else help.read = D.status.action } }
        }
        Grid {
            id: big
            columns: root.lit.length === 1 ? 1 : 2; spacing: 16
            Repeater { model: root.lit.length   // a number: with the list itself every edit would make new cards and end a drag
                LitCard { required property int index; device: root.lit[index] || device; width: (root.availableWidth - 48 - 16 * (big.columns - 1)) / big.columns; height: root.tall } }
        }
        Grid {
            id: small
            columns: 3; spacing: 16
            Repeater { model: root.waiting.length; WaitingCard { required property int index; device: root.waiting[index] || device; width: (root.availableWidth - 48 - 32) / 3 } }
        }
        Item { visible: !D.devicesFound.length; width: parent.width; height: 120 + first.height
            NothingHere { id: first; y: 100; anchors.horizontalCenter: parent.horizontalCenter } }
    }
}

import QtQuick
import QtQuick.Controls.Basic as C
// Lights on the local network and over Bluetooth. Nothing is asked before the user presses a button.
Scroll {
    id: root
    property bool wide
    readonly property var net: A.net
    readonly property var form: net.form
    readonly property var gear: D.devicesFound     // held: each question for it is answered anew
    readonly property bool open: !!form.family
    readonly property real half: wide ? (width - 10 - 16) / 2 : width - 10
    function start() { seek.forceActiveFocus(Qt.TabFocusReason) }
    function needs(what) { return open && form.needs.indexOf(what) >= 0 }
    readonly property string asks: (form.number || "") + (net.offers.length ? "" : " open")   // a token stays only until it was taken, and never for another light
    onAsksChanged: token.text = ""
    readonly property bool first: !wide && open   // one below the other, what is being entered comes first
    onFirstChanged: contentY = 0
    contentHeight: Math.max(left.y + left.height, right.y + right.height) + 8
    Column {
        id: left
        y: root.first ? right.height + 12 : 0; width: root.half; spacing: 12
        Item {
            width: parent.width; height: search.height + 28
            Panel { anchors.fill: parent }
            Column {
                id: search
                x: 18; y: 14; width: parent.width - 36; spacing: 8
                Item { width: parent.width; height: Math.max(64, what.height)
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 56; height: 56; radius: 28; color: "#1fffdf9e"; border.width: 1; border.color: "#66ffdf9e"
                        Rectangle { anchors.centerIn: parent; width: 56; height: 56; radius: width / 2; color: "transparent"; border.width: 2; border.color: T.lamp; opacity: 0
                            SequentialAnimation on width { running: root.net.busy === "search" && root.visible; loops: Animation.Infinite; alwaysRunToEnd: true; NumberAnimation { from: 40; to: 84; duration: 1200 } }
                            SequentialAnimation on opacity { running: root.net.busy === "search" && root.visible; loops: Animation.Infinite; alwaysRunToEnd: true; NumberAnimation { from: .8; to: 0; duration: 1200 } } }
                        Icon { anchors.centerIn: parent; name: "search"; size: 24; ink: T.lamp } }
                    Column { id: what; x: 76; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - seek.width - 16; spacing: 2
                        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 19; strong: true; text: "Look for lights near you"; Accessible.role: Accessible.Heading; Accessible.name: text }
                        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "In your network and over Bluetooth, for some seconds. Nothing goes to the internet." } }
                    Btn { id: seek; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; height: 44; primary: !root.net.searched; sign: "search"; enabled: !root.net.busy; text: root.net.busy === "search" ? "Searching" : "Search now"; onClicked: A.search() } }
                Txt { visible: root.net.problem !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.net.problem; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Txt { visible: root.net.searched && !root.net.found.length; width: parent.width; wrapMode: Text.WordWrap; size: 14; text: "Nothing was found. Is it switched on and in the same network? You can also enter its address." }
                Repeater { model: root.net.found
                    Item { required property var modelData; width: search.width; height: 44
                        Txt { width: parent.width - 120; height: 24; strong: true; text: parent.modelData.name }
                        Txt { y: 22; width: parent.width - 120; height: 20; size: 13; color: T.muted; text: parent.modelData.kind + (parent.modelData.port ? "  ·  " + parent.modelData.address : "  ·  Bluetooth") }
                        Txt { visible: parent.modelData.added; anchors.right: parent.right; height: 44; size: 14; color: T.muted; text: "Added" }
                        Btn { visible: !parent.modelData.added; anchors.right: parent.right; y: 4; text: "Add"; Accessible.name: "Add " + parent.modelData.name; enabled: !root.net.busy; onClicked: A.fill(parent.modelData.family, parent.modelData.address, parent.modelData.port) } } }
            }
        }
        Item {
            visible: root.net.added.length > 0 || root.net.removed !== ""; width: parent.width; height: added.height + 28
            Panel { anchors.fill: parent }
            Column {
                id: added
                x: 18; y: 14; width: parent.width - 36; spacing: 8
                Txt { height: 26; size: 17; strong: true; text: "Added" }
                Item { visible: root.net.removed !== ""; width: parent.width; height: 40
                    Txt { height: 36; width: parent.width - back.width - 12; size: 14; color: T.muted; text: root.net.removed + " is removed"; Accessible.role: Accessible.StaticText; Accessible.name: text }
                    Btn { id: back; anchors.right: parent.right; sign: "undo-2"; text: "Put it back"; hint: root.net.removed + " comes back as it was, with its length and its supply"; enabled: !root.net.busy; onClicked: A.putBack() } }
                Repeater { model: root.net.added.length
                    Item { id: lamp; required property int index; property var one: root.net.added[index] || one; property bool sure: false; width: added.width; height: Math.max(62, called.height + 12)
                        readonly property var lit: root.gear.find(d => d.id === one.id && d.number >= 0) || null
                        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 86; height: 56; radius: 8; color: "#07080a"; border.width: 1; border.color: "#24ffffff"; clip: true     // as it is lit now
                            Loader { active: lamp.lit !== null; anchors.fill: parent; sourceComponent: Portrait { number: lamp.lit ? lamp.lit.number : 0; aside: 9; most: .5; glow: lamp.lit && !lamp.lit.away ? .5 : 0
                                lying: { const now = Y.now, how = lamp.lit && lamp.lit.kind === "Strip" ? Y.lying(lamp.one.id) : {}; return how.thing ? how : null } } }
                            Icon { visible: !lamp.lit; anchors.centerIn: parent; name: "lightbulb"; size: 22; ink: T.muted } }
                        Column { id: called; x: 100; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - acts.width - 12
                            Txt { width: parent.width; wrapMode: Text.Wrap; strong: true; text: lamp.one.name }
                            Txt { width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: lamp.one.kind } }
                        Row { id: acts; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                            Btn { visible: !lamp.sure && lamp.one.strip; text: "Set up"; Accessible.name: "Set up " + lamp.one.name; hint: "Its length, LEDs, supply and place"; enabled: !root.net.busy; onClicked: A.change(lamp.one.id) }
                            Btn { visible: !lamp.sure; text: "Show"; Accessible.name: "Show " + lamp.one.name; hint: "It shows red, green and blue"; enabled: !root.net.busy; onClicked: A.show(lamp.one.id) }
                            Btn { visible: !lamp.sure; sign: "trash-2"; hint: "Remove " + lamp.one.name; enabled: !root.net.busy; onClicked: lamp.sure = true }
                            Btn { visible: lamp.sure; text: "Remove it"; hint: "Remove " + lamp.one.name + " now"; enabled: !root.net.busy; onClicked: { seek.forceActiveFocus(visualFocus ? Qt.TabFocusReason : Qt.MouseFocusReason); lamp.sure = false; A.remove(lamp.one.id) } }
                            Btn { visible: lamp.sure; text: "Keep it"; onClicked: lamp.sure = false } } } }
            }
        }
    }
    Column {
        id: right
        x: root.wide ? root.half + 16 : 0; y: root.wide || root.first ? 0 : left.height + 12; width: root.half; spacing: 12
        Item {
            width: parent.width; height: enter.height + 28
            Panel { anchors.fill: parent; lit: root.open }
            Column {
                id: enter
                x: 18; y: 14; width: parent.width - 36; spacing: 8
                Txt { height: 26; size: 17; strong: true; text: root.open ? "Add " + root.form.name : "Add by its address" }
                Txt { visible: !root.open; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "For a light that the search does not find. Which kind is it?" }
                Flow { visible: !root.open; width: parent.width; spacing: 6
                    Repeater { model: root.net.families.length
                        Btn { required property int index; readonly property var kind: root.net.families[index] || {name: "", id: ""}; height: 32; size: 14; text: kind.name; hint: "Add one of this kind by its address"; tip: false; onClicked: A.fill(kind.id, "", 0) } } }
                Choice { visible: root.open && root.form.address === "" && root.needs("address"); width: parent.width; say: "Kind of light"; options: root.net.families.map(f => f.name); value: root.open ? root.form.name : "Choose the kind"
                    onPicked: name => A.fill(root.net.families.find(f => f.name === name).id, "", 0) }
                Txt { visible: root.open; width: parent.width; wrapMode: Text.WordWrap; size: 14; text: root.open ? root.form.hint : "" }
                Txt { visible: root.open && root.form.warning !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.open ? root.form.warning : "" }
                Txt { visible: root.open && root.form.warn !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.open ? root.form.warn : ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Txt { visible: root.open; width: parent.width; size: 13; color: T.muted; height: 20; text: root.open ? "How well it is known: " + root.form.proof : "" }
                Entered { id: address; visible: root.needs("address"); label: "Address"; from: root.open ? root.form.address : "" }
                Entered { id: token; visible: root.needs("token"); label: "Token"; secret: true; from: "" }
                Column {   // only what the user can know about such a controller
                    id: pixels
                    visible: root.needs("mode"); width: parent.width; spacing: 8
                    property string mode: "ddp"
                    Segment { value: pixels.mode; options: [{name: "ddp", label: "DDP"}, {name: "sacn", label: "E1.31"}, {name: "artnet", label: "Art-Net"}]; onPicked: name => pixels.mode = name }
                    Entered { id: count; label: "LEDs"; from: "60" }
                    Entered { id: rows; label: "Rows"; from: "1" }
                    Entered { id: universe; visible: pixels.mode !== "ddp"; label: "First universe"; from: "1" }
                    Item { width: parent.width; height: 28; visible: rows.text !== "1"
                        Txt { height: parent.height; size: 14; color: T.muted; text: "Every second row runs backwards" }
                        Toggle { id: zigzag; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; say: "Every second row runs backwards" } }
                }
                Row { visible: root.open && !root.net.offers.length; spacing: 8
                    Btn { primary: true; enabled: !root.net.busy; text: root.net.busy === "add" ? "Asking it" : root.needs("button") ? "I have pressed the button" : root.needs("token") || root.needs("button") ? "Show its lights" : root.form.strip ? "Set it up" : "Add it"
                        onClicked: {
                            const more = {}
                            if (root.needs("token")) more.token = token.text
                            if (root.needs("mode")) { more.mode = pixels.mode; more.count = count.text; more.rows = rows.text; more.zigzag = zigzag.checked; if (pixels.mode !== "ddp") more.universe = universe.text }
                            A.add(root.needs("address") ? address.text : root.form.address, more)
                        } }
                    Btn { text: "Cancel"; onClicked: A.fillNothing() } }
            }
        }
        Item {
            visible: root.net.offers.length > 0; width: parent.width; height: offers.height + 28
            Panel { anchors.fill: parent; lit: true }
            Column {
                id: offers
                property var chosen: []
                x: 18; y: 14; width: parent.width - 36; spacing: 6
                Txt { height: 26; size: 17; strong: true; text: "Which of its lights?" }
                Repeater { model: root.net.offers
                    Item { id: offer; required property var modelData; width: offers.width; height: 34
                        Txt { width: parent.width - 60; height: 34; text: offer.modelData.name + (offer.modelData.added ? ", added" : "") }
                        Toggle { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; say: "Add " + offer.modelData.name; enabled: !offer.modelData.added; checked: offer.modelData.added || offers.chosen.indexOf(offer.modelData.id) >= 0
                            onToggled: offers.chosen = checked ? [...offers.chosen, offer.modelData.id] : offers.chosen.filter(id => id !== offer.modelData.id) } } }
                Row { spacing: 8
                    Btn { primary: true; enabled: offers.chosen.length > 0 && !root.net.busy; text: root.net.busy === "choose" ? "Adding" : "Add the chosen ones"; onClicked: { A.choose(offers.chosen); offers.chosen = [] } }
                    Btn { text: "Cancel"; onClicked: { offers.chosen = []; A.fillNothing() } } }
            }
        }
    }
}

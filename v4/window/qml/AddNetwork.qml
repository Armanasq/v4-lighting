import QtQuick
import QtQuick.Controls.Basic as C
// Lights on the local network and over Bluetooth. Nothing is asked before the user presses a button.
Scroll {
    id: root
    property bool wide
    readonly property var net: A.net
    readonly property var form: net.form
    readonly property bool open: !!form.family
    readonly property real half: wide ? (width - 10 - 16) / 2 : width - 10
    function needs(what) { return open && form.needs.indexOf(what) >= 0 }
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
                Item { width: parent.width; height: 36
                    Txt { height: 36; size: 17; strong: true; text: "Search" }
                    Btn { anchors.right: parent.right; primary: !root.net.searched; sign: "search"; enabled: !root.net.busy; text: root.net.busy === "search" ? "Searching" : "Search now"; onClicked: A.search() } }
                Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "Asks the local network and listens on Bluetooth for some seconds. Nothing goes to the internet." }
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
            visible: root.net.added.length > 0; width: parent.width; height: added.height + 28
            Panel { anchors.fill: parent }
            Column {
                id: added
                x: 18; y: 14; width: parent.width - 36; spacing: 8
                Txt { height: 26; size: 17; strong: true; text: "Added" }
                Repeater { model: root.net.added.length
                    Item { id: lamp; required property int index; property var one: root.net.added[index] || one; property bool sure: false; width: added.width; height: 44
                        Txt { width: parent.width - acts.width - 12; height: 24; strong: true; text: lamp.one.name }
                        Txt { y: 22; width: parent.width - acts.width - 12; height: 20; size: 13; color: T.muted; text: lamp.one.kind }
                        Row { id: acts; anchors.right: parent.right; y: 4; spacing: 8
                            Btn { visible: !lamp.sure; text: "Show"; Accessible.name: "Show " + lamp.one.name; hint: "It shows red, green and blue"; enabled: !root.net.busy; onClicked: A.show(lamp.one.id) }
                            Btn { visible: !lamp.sure; sign: "trash-2"; hint: "Remove " + lamp.one.name; enabled: !root.net.busy; onClicked: lamp.sure = true }
                            Btn { visible: lamp.sure; text: "Remove it"; hint: "Remove " + lamp.one.name + " now"; enabled: !root.net.busy; onClicked: { lamp.sure = false; A.remove(lamp.one.id) } }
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
                Choice { visible: !root.open || root.form.address === "" && root.needs("address"); width: parent.width; say: "Kind of light"; options: root.net.families.map(f => f.name); value: root.open ? root.form.name : "Choose the kind"
                    onPicked: name => A.fill(root.net.families.find(f => f.name === name).id, "", 0) }
                Txt { visible: root.open; width: parent.width; wrapMode: Text.WordWrap; size: 14; text: root.open ? root.form.hint : "" }
                Txt { visible: root.open && root.form.warning !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.open ? root.form.warning : "" }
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
                    Btn { primary: true; enabled: !root.net.busy; text: root.net.busy === "add" ? "Asking it" : root.needs("button") ? "I have pressed the button" : root.needs("token") || root.needs("button") ? "Show its lights" : "Add it"
                        onClicked: {
                            const more = {}
                            if (root.needs("token")) more.token = token.text
                            if (root.needs("mode")) { more.mode = pixels.mode; more.count = count.text; more.rows = rows.text; more.zigzag = zigzag.checked; if (pixels.mode !== "ddp") more.universe = universe.text }
                            A.add(root.needs("address") ? address.text : root.form.address, more)
                            token.text = ""
                        } }
                    Btn { text: "Cancel"; onClicked: { token.text = ""; A.fillNothing() } } }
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
    component Entered: Item {   // text that is only used when a button below it is pressed
        id: entered
        property string label
        property string from
        property bool secret
        property alias text: box.text
        width: parent ? parent.width : 0; height: 34
        onFromChanged: box.text = from
        Txt { width: 110; height: 34; size: 14; color: T.muted; text: entered.label }
        C.TextField {
            id: box
            x: 114; width: parent.width - x; height: 34; text: entered.from; leftPadding: 10
            font.family: family; font.pixelSize: 15; font.weight: Font.Medium; color: T.text; selectByMouse: true
            echoMode: entered.secret ? TextInput.Password : TextInput.Normal; inputMethodHints: entered.secret ? Qt.ImhSensitiveData | Qt.ImhHiddenText : Qt.ImhNone
            Accessible.name: entered.label   // no passwordEdit: with it Qt keeps the name from screen readers. The value is dots without it too
            background: Rectangle { radius: 8; color: T.well; border.width: box.activeFocus ? 2 : 1; border.color: box.activeFocus ? T.lamp : T.line }
        }
    }
}

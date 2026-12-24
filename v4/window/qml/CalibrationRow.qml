import QtQuick
// One thing that can be measured: what for, whether it is still right, and what was found.
Item {
    id: root
    property var item
    readonly property bool wants: item.state === "due" || item.state === "invalid"
    height: Math.max(words.height, buttons.height)
    Rectangle { y: 7; width: 10; height: 10; radius: 5; color: root.wants ? T.warn : root.item.state === "good" ? T.lamp : "transparent"; border.width: root.item.state === "never" || root.item.state === "" ? 2 : 0; border.color: T.line }
    Column {
        id: words
        x: 24; width: parent.width - 24 - buttons.width - 16; spacing: 3
        Row { spacing: 10
            Txt { text: root.item.title; size: 16; strong: true; height: 24 }
            Txt { text: root.item.said; size: 14; height: 24; color: root.wants ? T.warn : T.muted }
        }
        Txt { visible: root.item.reason !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: root.wants ? T.warn : T.muted; text: root.item.reason + "." }
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: root.item.does + "." }
        Repeater {
            model: root.item.constants.length
            Row {
                id: line
                required property int index
                readonly property var constant: root.item.constants[index] || {name: "", value: "", how: "", when: ""}
                spacing: 10
                Txt { width: 118; size: 14; height: 20; text: line.constant.name }
                Txt { width: 150; size: 14; height: 20; strong: true; text: line.constant.value }
                Txt { size: 13; height: 20; width: Math.min(implicitWidth, words.width - 288); elide: Text.ElideRight; color: T.muted; text: line.constant.when + (words.width > 600 ? ", " + line.constant.how : "") }
            }
        }
        Row {
            visible: root.item.kind === "eye"; spacing: 10; height: 34
            Toggle { checked: root.item.leads === true; say: "The other lights keep to " + root.item.name; anchors.verticalCenter: parent.verticalCenter; onToggled: M.lead(root.item.device, checked) }
            Txt { height: 34; size: 14; text: "The other lights keep to it" }
        }
    }
    Column {
        id: buttons
        anchors.right: parent.right; spacing: 6; width: 128
        Btn {
            visible: root.item.kind !== "link"; width: 128; height: 34; size: 14; primary: root.wants && !M.session.id
            text: root.item.state === "never" ? "Start" : root.item.state === "good" ? "Do it again" : "Start"; hint: root.item.title + " of " + root.item.name + ", about " + root.item.minutes + (root.item.minutes === 1 ? " minute" : " minutes")
            onClicked: M.start(root.item.id)
        }
        Txt { visible: root.item.kind !== "link"; width: 128; horizontalAlignment: Text.AlignHCenter; size: 13; height: 18; color: T.muted; text: "About " + root.item.minutes + (root.item.minutes === 1 ? " minute" : " minutes") }
        Btn { visible: root.item.kind === "link"; width: 128; height: 34; size: 14; text: "On the desk"; hint: root.item.title + " of " + root.item.name; onClicked: { const id = root.item.device; window.go("desk"); K.select([id], "only") } }
        Btn { visible: root.item.constants.length > 0; width: 128; height: 30; size: 13; flat: true; text: "Forget"; hint: root.item.title + " of " + root.item.name; onClicked: M.forget(root.item.id) }
    }
}

import QtQuick
// One moment of the device: always, when you type, when idle. It lists what is shown then, the top one first.
Item {
    id: root
    property string role
    property string title
    property string about
    property string icon
    readonly property var layers: (D.page.roles || {})[role] || []
    readonly property bool on: D.page.role === role
    property bool after: false
    property var lying: null                // of a strip: see Preview
    readonly property bool small: !layers.length && !on   // one line for what is not used and not chosen
    height: small ? 48 : 52 + Math.max(1, layers.length) * 50 + 8 + (after && layers.length ? 38 : 0)
    Behavior on height { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
    activeFocusOnTab: true
    Keys.onReturnPressed: D.chooseRole(role); Keys.onEnterPressed: D.chooseRole(role); Keys.onSpacePressed: D.chooseRole(role)
    Accessible.role: Accessible.RadioButton; Accessible.name: title; Accessible.description: about; Accessible.checked: on; Accessible.focusable: true; Accessible.onPressAction: D.chooseRole(role)
    Panel { anchors.fill: parent; lit: root.on }
    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 15; color: "transparent"; border.width: 2; border.color: T.lamp; visible: root.activeFocus }
    Icon { x: 14; y: 14; name: root.icon; size: 20; ink: root.on ? T.lamp : T.muted }
    Txt { x: 44; y: root.small ? 14 : 7; height: 20; text: root.title; size: 17; strong: true; color: root.on ? T.lamp : T.text }
    Txt { visible: root.small; anchors.right: parent.right; anchors.rightMargin: 14; y: 14; height: 20; text: "Nothing yet"; size: 13; color: T.muted }
    Txt { visible: !root.small; x: 44; y: 27; height: 16; width: parent.width - 54; text: root.about; size: 13; color: T.muted }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: D.chooseRole(root.role) }
    Column {
        visible: !root.small; y: 50; x: 8; width: parent.width - 16
        Repeater {
            model: root.layers.length
            Item {
                id: one
                required property int index
                property var modelData: root.layers[index] || modelData
                readonly property bool chosen: D.chosen.id === modelData.id
                width: parent.width; height: 50
                activeFocusOnTab: true
                Keys.onReturnPressed: D.chooseLayer(modelData.id); Keys.onEnterPressed: D.chooseLayer(modelData.id); Keys.onDeletePressed: D.removeLayer(modelData.id)
                Accessible.role: Accessible.Button; Accessible.name: modelData.label + ", " + modelData.where; Accessible.checked: chosen; Accessible.focusable: true; Accessible.onPressAction: D.chooseLayer(modelData.id)
                Rectangle { anchors.fill: parent; anchors.bottomMargin: 3; radius: 8; color: one.chosen ? "#26ffdf9e" : over.hovered ? "#14ffffff" : "transparent"; border.width: one.activeFocus ? 2 : one.chosen ? 1 : 0; border.color: one.activeFocus ? T.lamp : "#8cffdf9e" }
                Preview { lying: root.lying; x: 7; y: 7; width: 66; height: 33; what: one.modelData.what; number: D.page.number; opacity: one.modelData.on ? 1 : .35 }
                Rectangle { x: 7; y: 7; width: 66; height: 33; radius: 5; color: "transparent"; border.width: 1; border.color: "#33ffffff" }
                Txt { x: 81; y: 5; height: 20; width: parent.width - 81 - (bin.visible ? 66 : 36); text: one.modelData.label; size: 15; strong: true }
                Txt { x: 81; y: 24; height: 16; width: parent.width - 81 - (bin.visible ? 66 : 36); text: one.modelData.where; size: 13; color: T.muted }
                HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: D.chooseLayer(one.modelData.id) }
                Btn { id: bin; visible: over.hovered || one.activeFocus || activeFocus; anchors.right: eye.left; y: 8; width: 30; height: 30; flat: true; iconSize: 16; sign: "trash-2"; hint: "Remove " + one.modelData.label; onClicked: D.removeLayer(one.modelData.id) }
                Btn { id: eye; anchors.right: parent.right; anchors.rightMargin: 4; y: 8; width: 30; height: 30; flat: true; iconSize: 17; sign: one.modelData.on ? "eye" : "eye-off"; hint: (one.modelData.on ? "Hide " : "Show ") + one.modelData.label; onClicked: D.toggleLayer(one.modelData.id) }
            }
        }
        Txt { visible: !root.layers.length; x: 8; height: 44; text: "Nothing yet. Pick an effect below."; size: 14; color: T.muted }
    }
    Item {
        visible: root.after && root.layers.length > 0; x: 14; width: parent.width - 28; height: 30; anchors.bottom: parent.bottom; anchors.bottomMargin: 10
        Txt { text: "After"; size: 14; color: T.muted; height: 30 }
        Segment { anchors.right: parent.right; height: 30; size: 13; pad: 9; value: root.on ? "" + D.chosen.after : ""; options: [{name: "1", label: "1"}, {name: "5", label: "5"}, {name: "15", label: "15"}, {name: "30", label: "30 min"}]
            onPicked: n => { if (!root.on) D.chooseRole(root.role); D.setAfter(Number(n)) } }
    }
}

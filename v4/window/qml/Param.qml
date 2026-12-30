import QtQuick
import QtQuick.Controls.Basic as C
// One setting of an effect, drawn as what it is: a direction, a switch, a choice, a color or an amount.
Item {
    id: root
    property var info
    readonly property bool pace: info.pace === true          // shown as a speed: to the right is faster
    readonly property bool turn: info.unit === "degrees"
    readonly property bool amount: (info.kind === "number" || info.kind === "whole") && !turn
    function shown() {
        const v = info.value
        if (pace) return "every " + v.toFixed(v < 10 ? 2 : 1) + " s"
        if (info.kind === "whole") return Math.round(v) + (info.unit ? " " + info.unit : "")
        if (turn) return Math.round(v) + "°"
        if (!info.unit && info.high <= 1) return Math.round(v * 100) + " %"
        return v.toFixed(info.high > 100 ? 0 : info.high > 5 ? 1 : 2) + (info.unit ? " " + info.unit : "")
    }
    height: info.kind === "switch" ? 34 : turn ? 92 : info.kind === "choice" ? 24 + choice.height : info.kind === "color" ? 36 : 50
    Txt { text: root.info.label; size: 14; color: T.muted; height: info.kind === "switch" || info.kind === "color" ? 34 : 22; width: parent.width - 80 }
    Txt { visible: root.amount || root.turn; text: root.shown(); size: 14; strong: true; anchors.right: parent.right; height: 22 }
    Fader {
        visible: root.amount; y: 22; width: parent.width
        readonly property real range: Math.log(root.info.high / root.info.low)
        from: root.pace ? 0 : root.info.low; to: root.pace ? 1 : root.info.high; say: root.info.label
        value: root.pace ? 1 - Math.log(root.info.value / root.info.low) / range : root.info.value
        stepSize: root.info.kind === "whole" ? 1 : (to - from) / 200
        onChanged: (v, drag) => D.setParameter(root.info.name, root.pace ? root.info.low * Math.exp((1 - v) * range) : v, drag)
    }
    Toggle { visible: root.info.kind === "switch"; y: 5; anchors.right: parent.right; checked: root.info.value > 0; say: root.info.label; onToggled: D.setParameter(root.info.name, checked ? 1 : 0, "") }
    Swatch { visible: root.info.kind === "color"; anchors.right: parent.right; width: 48; height: 28; y: 3; say: root.info.label; color: root.info.color || "black"
        onPicked: (c, drag) => D.setParameter(root.info.name, parseInt(c.slice(-6), 16), drag) }
    Flow {
        id: choice
        visible: root.info.kind === "choice"; y: 24; width: parent.width; spacing: 6
        Repeater { model: root.info.choices
            Btn { required property string modelData; required property int index; height: 32; size: 14; text: modelData; checked: Math.round(root.info.value) === index; hint: root.info.label; tip: false; onClicked: D.setParameter(root.info.name, index, "") } }
    }
    Row {
        visible: root.turn; y: 24; spacing: 14
        C.Dial {
            id: dial
            width: 64; height: 64; from: 0; to: 355; stepSize: 5; wrap: true; startAngle: 90; endAngle: 445; value: root.info.value
            Accessible.name: root.info.label
            property int grip: 0
            Component.onCompleted: grip = T.grip()
            onPressedChanged: if (pressed) grip = T.grip()
            onActiveFocusChanged: if (activeFocus) grip = T.grip()
            onMoved: D.setParameter(root.info.name, value % 360, "turn" + grip)
            HoverHandler { cursorShape: Qt.PointingHandCursor }
            handle: Item {}
            background: Rectangle {
                radius: 32; border.width: dial.visualFocus ? 2 : 1; border.color: dial.visualFocus ? T.lamp : T.line
                gradient: Gradient { GradientStop { position: 0; color: "#0a0b0d" } GradientStop { position: 1; color: "#23262e" } }
                Repeater { model: 24; Rectangle { required property int index; x: 31.5; y: 4; width: 1; height: index % 6 ? 3 : 6; color: index % 6 ? "#5a5f6a" : T.muted; transform: Rotation { origin.x: .5; origin.y: 28; angle: index * 15 } } }
                Item { anchors.fill: parent; rotation: root.info.value + 90
                    Rectangle { x: 30; y: 14; width: 4; height: 22; radius: 2; color: T.lamp }
                    Icon { name: "arrow-up"; size: 22; ink: T.lamp; x: 21; y: 7 } }
            }
        }
        Row {
            spacing: 5; anchors.verticalCenter: parent.verticalCenter
            Repeater { model: [[180, "left"], [0, "right"], [270, "away from you"], [90, "toward you"]]
                Btn { required property var modelData; hint: "To the " + modelData[1]; checked: Math.abs(root.info.value - modelData[0]) < 1; onClicked: D.setParameter(root.info.name, modelData[0], "")
                    Icon { anchors.centerIn: parent; name: "arrow-up"; rotation: modelData[0] + 90; ink: parent.ink } } }
        }
    }
}

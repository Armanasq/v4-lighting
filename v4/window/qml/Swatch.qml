import QtQuick
import QtQuick.Controls.Basic as C
// One color. A click opens the picker beside it; every change shows on the lights at once.
C.AbstractButton {
    id: root
    property color color
    property string say: "Color"
    property bool removable: false
    property bool above: false       // the picker opens upward, for a swatch low on the page
    signal picked(string color, string drag)
    signal settled(string color)     // once the mouse lets go, for what takes a while
    signal removed()
    width: 30; height: 30
    Accessible.name: say + ", " + color
    onClicked: { picker.start(color); picker.open() }
    Keys.onReturnPressed: clicked()
    Keys.onEnterPressed: clicked()
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    Tip { text: root.say; hovered: root.hovered && !picker.visible }
    background: Rectangle {
        radius: 7; color: root.color; border.width: root.visualFocus || picker.visible ? 2 : 1; border.color: root.visualFocus || picker.visible ? T.text : "#66ffffff"
        Rectangle { x: 2; y: 1; width: parent.width - 4; height: parent.height / 2; radius: 6; opacity: .22; gradient: Gradient { GradientStop { position: 0; color: "white" } GradientStop { position: 1; color: "transparent" } } }
    }
    C.Popup {
        id: picker
        property real hue: 0
        property real sat: 1
        property real val: 1
        property int grip: 0
        function start(c) { hue = Math.max(0, c.hsvHue); sat = c.hsvSaturation; val = c.hsvValue; grip = T.grip() }
        function done() { root.settled("" + Qt.hsva(hue, sat, val, 1)) }
        function use() { root.picked("" + Qt.hsva(hue, sat, val, 1), "color" + grip) }
        x: root.width - width; y: root.above ? -height - 8 : root.height + 8; width: 236; padding: 12
        focus: true; onOpened: hex.forceActiveFocus(Qt.TabFocusReason)
        closePolicy: C.Popup.CloseOnEscape | C.Popup.CloseOnPressOutsideParent
        enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: T.quick } }
        background: Panel {}
        contentItem: Column {
            spacing: 10
            Rectangle {   // paler to the left, darker to the bottom
                width: 212; height: 140; radius: 8; color: Qt.hsva(picker.hue, 1, 1, 1)
                Rectangle { anchors.fill: parent; radius: 8; gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: "white" } GradientStop { position: 1; color: "#00ffffff" } } }
                Rectangle { anchors.fill: parent; radius: 8; border.width: 1; border.color: "#55ffffff"; gradient: Gradient { GradientStop { position: 0; color: "#00000000" } GradientStop { position: 1; color: "black" } } }
                Rectangle { width: 16; height: 16; radius: 8; x: picker.sat * parent.width - 8; y: (1 - picker.val) * parent.height - 8; color: Qt.hsva(picker.hue, picker.sat, picker.val, 1); border.width: 2; border.color: "white"
                    Rectangle { anchors.fill: parent; anchors.margins: -1; radius: 9; color: "transparent"; border.width: 1; border.color: "black" } }
                MouseArea { anchors.fill: parent; preventStealing: true; cursorShape: Qt.CrossCursor
                    function take(e) { picker.sat = Math.min(1, Math.max(0, e.x / width)); picker.val = Math.min(1, Math.max(0, 1 - e.y / height)); picker.use() }
                    onPressed: e => { hex.done(); picker.grip = T.grip(); take(e) } onPositionChanged: e => take(e); onReleased: picker.done() }
            }
            Rectangle {
                width: 212; height: 18; radius: 9; border.width: 1; border.color: "#55ffffff"
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "#ff0000" } GradientStop { position: .167; color: "#ffff00" } GradientStop { position: .333; color: "#00ff00" } GradientStop { position: .5; color: "#00ffff" }
                    GradientStop { position: .667; color: "#0000ff" } GradientStop { position: .833; color: "#ff00ff" } GradientStop { position: 1; color: "#ff0000" } }
                Rectangle { width: 10; height: 24; radius: 5; y: -3; x: picker.hue * (parent.width - 10); color: Qt.hsva(picker.hue, 1, 1, 1); border.width: 2; border.color: "white" }
                MouseArea { anchors.fill: parent; preventStealing: true; cursorShape: Qt.PointingHandCursor
                    function take(e) { picker.hue = Math.min(.999, Math.max(0, e.x / width)); if (picker.sat < .05) picker.sat = 1; if (picker.val < .05) picker.val = 1; picker.use() }
                    onPressed: e => { hex.done(); picker.grip = T.grip(); take(e) } onPositionChanged: e => take(e); onReleased: picker.done() }
            }
            Row {
                spacing: 8
                C.TextField {
                    id: hex
                    width: 212; height: 34; text: ("" + root.color).toUpperCase(); font.family: family; font.pixelSize: 15; font.weight: Font.Medium; color: T.text; selectByMouse: true
                    Accessible.name: "Color as a number"
                    validator: RegularExpressionValidator { regularExpression: /#?([0-9A-Fa-f]{3}){1,2}/ }
                    background: Rectangle { radius: 8; color: T.well; border.width: hex.activeFocus ? 2 : 1; border.color: hex.activeFocus ? T.lamp : T.line }
                    function back() { text = Qt.binding(() => ("" + root.color).toUpperCase()) }
                    function done() {
                        const said = "#" + text.replace("#", "").toUpperCase().replace(/^(.)(.)(.)$/, "$1$1$2$2$3$3"), fresh = acceptableInput && said !== ("" + root.color).toUpperCase()
                        back()
                        if (fresh) { root.picked(said, ""); root.settled(said); picker.start(Qt.color(said)) }
                    }
                    property bool wrong: false       // Return was pressed on what is no color
                    onTextChanged: wrong = false
                    onAccepted: done()
                    Keys.onReturnPressed: e => { wrong = !acceptableInput; e.accepted = wrong }
                    Keys.onEnterPressed: e => { wrong = !acceptableInput; e.accepted = wrong }
                    onActiveFocusChanged: if (!activeFocus) done()
                    Keys.onShortcutOverride: e => { if (e.key === Qt.Key_Escape) back() }   // Escape also closes the picker, and then nothing typed counts
                }
            }
            Txt { visible: hex.wrong; width: 212; wrapMode: Text.WordWrap; size: 13; color: T.warn; text: "Three or six digits, from 0 to 9 and A to F, such as FF8800"; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
            Row {
                spacing: 8
                Btn { width: root.removable ? 104 : 212; height: 34; size: 14; text: root.removable ? "Take" : "Take from the window"; sign: "pipette"; iconSize: 15; hint: root.removable ? "Take a color that the window shows" : ""
                    onClicked: { const to = root; picker.close(); window.takeColor(to, c => { to.picked(c, ""); to.settled(c) }) } }
                Btn { visible: root.removable; width: 100; height: 34; size: 14; text: "Remove"; sign: "trash-2"; iconSize: 15; onClicked: { picker.close(); root.removed() } }
            }
        }
    }
}

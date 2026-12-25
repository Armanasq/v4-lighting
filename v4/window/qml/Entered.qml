import QtQuick
import QtQuick.Controls.Basic as C
// Text that is only used when a button below it is pressed.
Item {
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

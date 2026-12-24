import QtQuick
Text {
    property int size: 15
    property bool strong: false
    font.family: family; font.pixelSize: size; font.weight: strong ? Font.DemiBold : Font.Medium
    font.letterSpacing: size < 14 ? .2 : 0
    color: T.text; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter
}

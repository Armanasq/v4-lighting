import QtQuick
// Settings that belong together, on one plate, under a name of their own where the section has more than one.
Item {
    id: root
    property string title
    default property alias rows: list.data
    width: parent ? parent.width : 0
    implicitHeight: list.implicitHeight + 12
    Panel { anchors.fill: parent }
    Column {
        id: list
        x: 18; y: 6; width: parent.width - 36
        Txt { visible: root.title !== ""; text: root.title; size: 17; strong: true; height: 40 }
    }
}

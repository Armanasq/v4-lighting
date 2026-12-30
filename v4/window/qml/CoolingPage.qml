import QtQuick
// The temperatures and the speeds of fans and pumps, by device. Read once a second, only while this is seen. Nothing here changes a speed.
Item {
    id: root
    Timer { interval: 1000; repeat: true; triggeredOnStart: true; onTriggered: H.look()
        running: H.able && root.visible && root.Window.visibility !== Window.Minimized && root.Window.visibility !== Window.Hidden }
    Row {
        x: 24; y: 74; spacing: 14; height: 40
        Btn { anchors.verticalCenter: parent.verticalCenter; sign: "chevron-left"; hint: "All gear"; onClicked: window.go("gear") }
        Txt { height: parent.height; text: "Cooling"; size: 25; strong: true }
    }
    Txt {
        x: 24; y: 122; width: Math.min(root.width - 48, 760); wrapMode: Text.WordWrap; size: 14; color: T.muted
        text: !H.able ? "Temperatures and speeds of fans and pumps aren't available on Windows yet."
            : H.read && !H.devices.length ? "This computer gives no temperatures or speeds of fans and pumps."
            : "Speeds are only read here, never set. To let an effect follow one of these, choose it under Follows in the effect's settings."
    }
    Scroll {
        visible: H.able
        x: 24; y: 156; width: Math.min(root.width - 34, 1214); height: root.height - y - 24
        contentHeight: page.implicitHeight + 16
        Column {
            id: page
            width: parent.width - 14; spacing: 16
            Repeater {
                model: H.devices.length   // a number: with the list itself every reading would make everything anew, and lose the place
                Group {
                    id: group
                    required property int index
                    readonly property var one: H.devices[index] || {title: "", rows: []}
                    title: one.title
                    Grid {
                      id: table
                      width: parent.width; columns: width > 700 ? 2 : 1; columnSpacing: 48; bottomPadding: 6
                      Repeater {
                        model: group.one.rows.length
                        Item {
                            id: line
                            required property int index
                            readonly property var said: group.one.rows[index] || {label: "", value: "", known: false}
                            width: (table.width - table.columnSpacing * (table.columns - 1)) / table.columns; height: 30
                            Accessible.role: Accessible.StaticText; Accessible.name: said.label + ": " + said.value
                            Txt { width: parent.width - 150; height: parent.height; text: line.said.label }
                            Txt { anchors.right: parent.right; width: 140; height: parent.height; horizontalAlignment: Text.AlignRight; text: line.said.value; strong: line.said.known; color: line.said.known ? T.text : T.muted }
                        }
                      }
                    }
                }
            }
        }
    }
}

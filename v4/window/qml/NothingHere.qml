import QtQuick
// What to do as long as there is no device. The first picture for someone who has just installed the app.
Item {
    id: root
    property string later    // what can be done here without one
    property bool brief      // where it would cover the picture
    readonly property int count: D.devicesFound.length
    readonly property bool busy: D.searchBusy || D.status.busy
    width: 460; height: says.height + 40
    Panel { anchors.fill: parent }
    Column {
        id: says
        x: 24; y: 20; width: parent.width - 48; spacing: 10
        Row { spacing: 12; Icon { name: "lightbulb"; size: 24; ink: T.lamp; anchors.verticalCenter: parent.verticalCenter }
            Txt { size: 20; strong: true; text: root.busy ? "Looking for your lights" : root.count ? "None of your lights is lit yet" : "No lights found yet" } }
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 15; Accessible.role: Accessible.StaticText; Accessible.name: text
            text: root.busy ? "This takes a few seconds." : root.count ? "Gear shows what is connected, and why it is dark." : brief ? "Plug a device with lights in and search again, or add others." : "Plug in a keyboard, a mouse or another device with lights, then search again. Lights on the network, over Bluetooth or on a serial port are not found by themselves: add them." }
        Row { visible: !root.busy; spacing: 8
            Btn { visible: root.count > 0; primary: true; text: "Show the gear"; onClicked: window.go("gear") }
            Btn { visible: !root.count; primary: true; sign: "refresh-cw"; text: "Search again"; onClicked: D.search() }
            Btn { visible: !root.count; sign: "plus"; text: "Add lights"; hint: "On the network, over Bluetooth or on a serial port"; onClicked: window.go("adding") } }
        Txt { visible: root.later !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: root.later }
    }
}

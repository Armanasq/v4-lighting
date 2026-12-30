import QtQuick
// The settings of the chosen effect: its colors, what it can be told, how strong it is, how it mixes with what is below, what it follows and how it changes by itself.
Item {
    id: how
    readonly property var shown: D.chosen
    readonly property bool used: shown.blend !== "normal" && shown.blend !== undefined || F.chosen.name !== "Nothing" || F.chosen.only !== "Always" || W.chosen.kind !== "No"   // then it must be seen
    property bool full                 // where there is nothing else to do, all of it is shown at once
    readonly property bool deep: used || full || window.deep
    Column {
        visible: how.shown.id < 0; width: parent.width; spacing: 8
        Txt { text: "Nothing here yet"; size: 21; strong: true }
        Txt { width: parent.width; wrapMode: Text.WordWrap; color: T.muted; size: 15; text: "Pick an effect, and its settings appear here." }
    }
    Txt { text: how.shown.label; size: 23; strong: true; height: 28; width: parent.width }
    Txt { id: about; y: 30; width: parent.width; height: Math.max(38, implicitHeight); wrapMode: Text.WordWrap; verticalAlignment: Text.AlignTop; text: how.shown.about; size: 14; color: T.muted }
    Scroll {
        visible: how.shown.id >= 0; y: about.y + about.height + 8; width: parent.width + 12; height: parent.height - y; contentHeight: settings.height   // 12: for its bar
        Column {
            id: settings
            width: how.width; spacing: 9
            Txt { visible: !!how.shown.note; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: how.shown.trouble ? T.warn : T.muted; text: how.shown.note || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
            Txt { visible: how.shown.usesColors; text: "Colors"; size: 14; color: T.muted; height: 20 }
            Colors { visible: how.shown.usesColors; width: parent.width; colors: how.shown.colors }
            Row {
                visible: how.shown.pattern === "picture"; spacing: 8
                Btn { height: 34; size: 14; primary: J.one.sample || J.one.missing || false; sign: "image"; iconSize: 15; enabled: !J.busy; text: J.busy ? "Reading" : "Choose a picture"; hint: "PNG, JPEG, SVG or an animated GIF"; onClicked: window.choosePicture("other") }
                Btn { visible: J.onDesk; height: 34; size: 14; sign: "move"; iconSize: 15; text: "Place it"; hint: "Move, size and turn it on the desk"; onClicked: { window.go("desk"); G.setTab("pictures") } }
            }
            Btn { visible: how.shown.pattern === "unsent"; height: 34; size: 14; primary: true; text: "Begin the minute"; hint: "Opens a dark page on your largest screen"; onClicked: minute.active = true
                Loader { id: minute; active: false; sourceComponent: Minute { onDone: minute.active = false } } }
            Item { width: 1; height: 2 }
            Wonder { width: parent.width; pattern: how.shown.pattern || "" }
            Repeater { model: how.shown.parameters.length; Param { required property int index; info: how.shown.parameters[index] || info; width: settings.width } }
            Item { width: parent.width; height: 50
                Txt { text: "Strength"; size: 14; color: T.muted; height: 22 }
                Txt { anchors.right: parent.right; height: 22; size: 14; strong: true; text: Math.round(how.shown.opacity * 100) + " %" }
                Fader { y: 22; width: parent.width; from: 0; to: 1; value: how.shown.opacity; say: "Strength"; onChanged: (v, drag) => D.setOpacity(v, drag) } }
            Btn { visible: !how.used && !how.full; height: 32; size: 14; flat: true; sign: window.deep ? "chevron-up" : "chevron-down"; iconSize: 15; text: window.deep ? "Fewer settings" : "More settings"; hint: "How it mixes with what is below, what it follows, and how it changes by itself"; onClicked: window.deep = !window.deep }
            Txt { visible: how.deep; text: "Over what is below"; size: 14; color: T.muted; height: 20 }
            Flow { visible: how.deep; width: parent.width; spacing: 6; bottomPadding: 8
                Repeater { model: ["normal", "lighten", "add", "screen", "multiply"]
                    Btn { required property string modelData; height: 32; size: 14; text: D.blends[modelData]; checked: how.shown.blend === modelData; onClicked: D.setBlend(modelData) } } }
            Following { visible: how.deep; width: parent.width; bottomPadding: 8 }
            Timing { visible: how.deep; width: parent.width; bottomPadding: 8 }
        }
    }
}

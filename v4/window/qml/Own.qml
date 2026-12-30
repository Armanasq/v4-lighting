import QtQuick
// Where a light with effects of its own takes its light from: the profile, or one of its own effects.
Column {
    id: root
    property var device                       // with own, null while it follows the profile, and ownEffects, the names
    readonly property var own: device.own || null
    visible: (device.ownEffects || []).length > 0
    spacing: 9
    Txt { text: "Effects built into its controller"; size: 14; color: T.muted; height: 24; verticalAlignment: Text.AlignBottom }
    Segment { size: 13; pad: 9; value: root.own ? "own" : "profile"; options: [{name: "profile", label: "Follows the profile"}, {name: "own", label: "Built-in effect"}]
        onPicked: n => D.setOwn(root.device.id, n === "own" ? root.own ? root.own.name : root.device.ownEffects[0] : "") }
    Column {
        visible: root.own !== null; width: parent.width; spacing: 9
        Choice { width: parent.width; say: "Built-in effect"; value: root.own ? root.own.name : ""; options: root.device.ownEffects || []; onPicked: n => D.setOwn(root.device.id, n) }
        Row { spacing: 8; visible: root.own !== null && root.own.speed > 0
            Txt { width: 76; height: 28; size: 14; text: "Speed" }
            Fader { width: root.width - 134; from: 1; to: root.own ? root.own.fastest : 10; stepSize: 1; snapMode: Fader.SnapAlways; value: root.own ? root.own.speed : 1; say: "Speed of the own effect"; onChanged: (v, drag) => D.setOwnNumber(root.device.id, "speed", v, drag) }
            Txt { width: 42; height: 28; strong: true; horizontalAlignment: Text.AlignRight; text: root.own ? root.own.speed : "" }
        }
        Row { spacing: 8; visible: root.own !== null && root.own.brightness >= 0
            Txt { width: 76; height: 28; size: 14; text: "Brightness" }
            Fader { width: root.width - 134; from: 0; to: 100; stepSize: 1; value: root.own ? root.own.brightness : 0; say: "Brightness of the own effect"; onChanged: (v, drag) => D.setOwnNumber(root.device.id, "brightness", v, drag) }
            Txt { width: 42; height: 28; strong: true; horizontalAlignment: Text.AlignRight; text: (root.own ? root.own.brightness : 0) + " %" }
        }
        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.own ? root.own.about : ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    }
}

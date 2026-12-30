import QtQuick
// What is set once for a strip: where it lies, how long it is, what feeds it and what its controller can do. In two parts, so that nothing has to be searched for.
Item {
    id: root
    property var page: ({})
    property string part: "place"        // or "strip"
    readonly property var one: K.one         // held, as each question to the desk is answered anew
    readonly property var feeds: page.feeds || ({})
    readonly property bool measured: one.strip === true || feeds.strip === true
    readonly property real metres: (feeds.length || 0) / 1000   // as typed, for behind a monitor less of it may lie
    component Words: Txt { width: parent ? parent.width : 0; wrapMode: Text.WordWrap; size: 14; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text }
    component Head: Txt { size: 16; strong: true; height: 26; Accessible.role: Accessible.Heading; Accessible.name: text }
    Segment { id: parts; size: 13; pad: 10; value: root.part; options: [{name: "place", label: "Where it lies"}, {name: "strip", label: "Strip and supply"}]; onPicked: n => root.part = n }
    Scroll {
        visible: root.part === "place"; y: 48; width: parent.width + 12; height: parent.height - y; contentHeight: place.height
        Column {
            id: place
            width: root.width; spacing: 16
            StripStart { picture: false; width: parent.width }
            Loader { active: Y.now.way === ""; visible: active; width: parent.width; sourceComponent: StripWay {} }
            Loader { active: Y.now.way === "segments"; visible: active; width: parent.width; sourceComponent: StripParts {} }
        }
    }
    Scroll {
        visible: root.part === "strip"; y: 48; width: parent.width + 12; height: parent.height - y; contentHeight: strip.height
        Column {
            id: strip
            width: root.width; spacing: 10
            Head { visible: root.measured; text: "Length" }
            Field { visible: root.measured; width: parent.width; label: "Lit part"; say: "Length of the strip"; unit: K.unit; value: (one.texts || {}).length || ""; onEntered: t => { K.select([root.page.id], "only"); K.setNumber("length", t) } }
            Doubt { width: parent.width; doubt: root.feeds.doubt || ({}); onUse: length => { K.select([root.page.id], "only"); K.setNumber("length", length) } }
            Words { visible: root.measured && root.metres > 0 && !(root.feeds.doubt || {}).text; text: "That is " + root.metres.toFixed(2) + " m" + (root.page.lights > 1 ? " with " + root.page.lights + " lights, " + Math.round(root.page.lights / root.metres) + " on each metre." : ".") }
            Words { visible: root.measured && !root.metres; text: "Nobody has typed it yet, so this is a guess. Measure the part that shines." }
            Field { visible: one.lamp === true && root.measured; width: parent.width; label: "LEDs per metre"; labelWidth: 112; value: (one.texts || {}).density || ""; onEntered: t => { K.select([root.page.id], "only"); K.setNumber("density", t) } }
            Field { visible: one.lamp === true && root.measured; width: parent.width; label: "Between chips"; labelWidth: 112; say: "Distance between chips"; value: (one.texts || {}).spacing || ""; unit: K.unit; onEntered: t => { K.select([root.page.id], "only"); K.setNumber("spacing", t) } }
            Feeds { visible: root.feeds.plug !== undefined; sized: false; width: parent.width; topPadding: 6; device: root.page }
            Head { visible: built.visible || risk.visible || runs.visible; text: "Controller" }
            Words { id: runs; visible: one.runs > 0; text: "It can show " + one.runs + " stretches of different color at the same time, so fine patterns come out coarser." }
            Own { id: built; width: parent.width; device: root.page }
            StillOnly { id: risk; visible: root.page.keeps === "unknown"; width: parent.width; device: root.page }
        }
    }
}

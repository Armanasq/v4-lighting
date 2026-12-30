import QtQuick
// What the effects of Wonders have beside their settings: the songs that were kept, and the sealed letter. Nothing for all others.
Column {
    id: root
    property string pattern
    readonly property var letter: Q.letter
    visible: pattern === "sealed" || pattern === "silence" && Q.songs.length > 0
    spacing: 8
    component Says: Txt { size: 14; Accessible.role: Accessible.StaticText; Accessible.name: text }   // a plain Text is not told to a screen reader

    Column {
        visible: root.pattern === "silence" && Q.songs.length > 0; width: parent.width; spacing: 5
        Says { text: "The last songs"; size: 14; color: T.muted; height: 20 }
        Repeater {
            model: root.pattern === "silence" ? Q.songs.length : 0
            Btn {
                id: song
                required property int index
                property var one: Q.songs[index] || one
                width: parent.width; height: 26; flat: true; hint: "Show it on the wall again"
                Accessible.name: one ? one.name : ""; Accessible.description: hint
                onClicked: Q.again(one.number)
                Row { anchors.fill: parent; anchors.margins: 4
                    Repeater { model: song.one ? song.one.colors : []; Rectangle { required property string modelData; width: (song.width - 8) / 11; height: 18; color: modelData } } }
            }
        }
        Btn { height: 32; size: 14; text: "Forget them all"; onClicked: Q.forget() }
    }

    Column {
        visible: root.pattern === "sealed"; width: parent.width; spacing: 8
        Says { visible: !root.letter.sign; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "The letter is sealed when this effect shows on your lights." }
        Says { visible: !!root.letter.sign; width: parent.width; wrapMode: Text.WordWrap; size: 17; strong: true
            text: root.letter.opened ? root.letter.truth : "Sealed: " + root.letter.sign }
        Says { visible: !!root.letter.sign && !root.letter.opened; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted
            text: root.letter.ready ? "Before it opens: what does the light follow?" : "It opens on " + root.letter.day + ". " + (root.letter.calls ? "Calls answered so far: " + root.letter.calls + "." : "No call was answered yet.") }
        Item { visible: !!root.letter.sign && !root.letter.opened && !root.letter.ready; width: parent.width; height: 50
            Says { text: "Opens in"; size: 14; color: T.muted; height: 22 }
            Says { anchors.right: parent.right; height: 22; size: 14; strong: true; text: root.letter.left + (root.letter.left === 1 ? " day" : " days") }
            Fader { y: 22; width: parent.width; from: 1; to: 60; whole: true; stepSize: 1; value: root.letter.left || 1; say: "Days until the letter opens"; onChanged: (v, drag) => Q.setDays(Math.round(v)) } }
        Btn { visible: !!root.letter.sign && !root.letter.opened && !root.letter.ready; height: 32; size: 14; text: "Tell me now"; hint: "Open the letter before its day"; onClicked: Q.now() }
        Repeater {
            model: root.pattern === "sealed" && root.letter.ready && !root.letter.opened ? root.letter.choices : []
            Btn { required property var modelData; width: parent.width; height: 32; size: 14; text: modelData.label; onClicked: Q.open(modelData.name) }
        }
        Btn { visible: !!root.letter.ready && !root.letter.opened; width: parent.width; height: 32; size: 14; text: "I don't know"; onClicked: Q.open("") }
        Says { visible: !!root.letter.opened; width: parent.width; wrapMode: Text.WordWrap; size: 14; text: (root.letter.said || "") + " " + (root.letter.score || "") }
        Says { visible: !!root.letter.opened; width: parent.width; wrapMode: Text.WrapAnywhere; size: 12; color: T.muted; text: root.letter.salt || "" }
        Btn { visible: !!root.letter.opened; height: 32; size: 14; primary: true; text: "Seal a new letter"; onClicked: Q.another() }
    }
}

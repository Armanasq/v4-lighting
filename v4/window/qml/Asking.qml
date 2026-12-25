import QtQuick
// What it means that a strip has to say first that it is one. The switch stands beside it.
Column {
    readonly property string say: "Wait until it says that it is a light strip"
    spacing: 2
    Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; text: parent.say }
    Txt { width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "Nothing is sent before the board itself has said so. If something else is on this port by mistake, it gets nothing. Many boards say it, but not all: if yours stays dark, switch this off." }
}

pragma Singleton
import QtQuick
// Dark machined metal. Whatever is on looks lit, like a warm lamp; every other color on the screen is the user's light.
QtObject {
    readonly property color ground: "#08090b"
    readonly property color text: "#f3f1ec"
    readonly property color muted: "#aeb1ba"
    readonly property color line: "#7d828e"      // edges of controls, 3:1 on every panel
    readonly property color hair: "#24ffffff"    // decoration only
    readonly property color lamp: "#ffdf9e"
    readonly property color lampInk: "#1c1506"
    readonly property color warn: "#ffc46b"
    readonly property color panelTop: "#ec1d2027"
    readonly property color panelBottom: "#ec121419"
    readonly property color well: "#cc07080a"    // grooves and fields, below the surface
    readonly property color raised: "#2a2e37"
    readonly property color raisedTop: "#373c47"
    readonly property int quick: 120
    property int grips: 0
    function grip() { return ++grips }           // each time that something is taken hold of is one step to undo, whatever it is and wherever
}

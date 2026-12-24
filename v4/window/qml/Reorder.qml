import QtQuick
// Lies over a list of layers: a click chooses a row, a drag moves it. Not in the rows, which are made anew when one is dropped.
MouseArea {
    id: root
    property int count
    property real step              // from one row to the next
    property int row: -1            // the one that is dragged, and where to
    property int to: -1
    property real first
    signal picked(int row)
    signal moved(int row, int to)
    preventStealing: true; cursorShape: row >= 0 ? Qt.ClosedHandCursor : Qt.PointingHandCursor
    function at(y) { return Math.max(0, Math.min(count - 1, Math.floor(y / step))) }
    onPressed: e => first = e.y
    onPositionChanged: e => { if (row < 0 && Math.abs(e.y - first) > 5) row = at(first); if (row >= 0) to = at(e.y) }
    onReleased: e => { const from = row, goal = to; row = to = -1; if (from < 0) picked(at(e.y)); else if (goal !== from) moved(from, goal) }
    onCanceled: row = to = -1
    Rectangle { visible: root.row >= 0 && root.to !== root.row; y: Math.max(0, (root.to + (root.to > root.row ? 1 : 0)) * root.step - 4); width: parent.width; height: 3; radius: 1.5; color: T.lamp }
}

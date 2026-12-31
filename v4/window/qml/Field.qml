import QtQuick
import QtQuick.Controls.Basic as C
// A number to type. Up and down change it by one, with Shift by ten, unless only what is typed counts.
Item {
    id: root
    property string label
    property string value
    property string unit
    property string say: label
    property real labelWidth: 96
    property bool typed: false   // no steps by the arrows, for what must not be sent at each step
    property bool shuts: false   // Enter and Escape are done with it, for a field that is only there for one value
    signal entered(string text)
    signal shut()
    signal gone()                    // the keyboard: by the keyboard or a click elsewhere, whatever is in it
    function take() { box.forceActiveFocus() }
    height: 34
    Txt { width: root.labelWidth; height: parent.height; text: root.label; size: 14; color: T.muted }
    C.TextField {
        id: box
        x: root.label ? root.labelWidth : 0; width: parent.width - x; height: parent.height
        text: root.value; font.family: family; font.pixelSize: 15; font.weight: Font.Medium; color: T.text; selectByMouse: true
        rightPadding: tail.implicitWidth + 14; leftPadding: 10
        Accessible.name: root.say + (root.unit ? " in " + (root.unit === "°" ? "degrees" : root.unit) : "")
        background: Rectangle { radius: 8; color: T.well; border.width: box.activeFocus ? 2 : 1; border.color: box.activeFocus ? T.lamp : T.line }
        function done() { if (text !== root.value) root.entered(text); text = Qt.binding(() => root.value) }
        function step(by) { const n = parseFloat(text.replace(",", ".")); if (!isNaN(n)) { root.entered("" + Math.round((n + by) * 100) / 100); text = Qt.binding(() => root.value) } }
        onActiveFocusChanged: if (activeFocus) selectAll(); else { done(); root.gone() }
        onAccepted: { done(); selectAll(); if (root.shuts) root.shut() }
        Keys.onShortcutOverride: e => e.accepted = e.key === Qt.Key_Escape && (root.shuts || text !== root.value)   // else the page takes it
        Keys.onPressed: e => {
            const undo = e.matches(StandardKey.Undo), redo = e.matches(StandardKey.Redo)
            if (e.key === Qt.Key_Escape && (root.shuts || text !== root.value)) { text = Qt.binding(() => root.value); e.accepted = true; if (root.shuts) root.shut() }
            else if ((undo || redo) && text === root.value) { if (undo) D.undo(); else D.redo(); e.accepted = true }   // else the field brings an older value back
            else if (!root.typed && (e.key === Qt.Key_Up || e.key === Qt.Key_Down)) { step((e.key === Qt.Key_Up ? 1 : -1) * (e.modifiers & Qt.ShiftModifier ? 10 : 1)); e.accepted = true }
        }
        Txt { id: tail; anchors.right: parent.right; anchors.rightMargin: 10; height: parent.height; text: root.unit; size: 13; color: T.muted }
    }
}

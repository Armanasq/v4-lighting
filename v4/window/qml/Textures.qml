import QtQuick
// The pictures that every device is drawn from. One in the window, under the id `textures`.
Item {
    id: root
    property alias colors: colors
    readonly property var sets: list.count >= 0 ? Array.from({length: list.count}, (_, i) => list.itemAt(i)) : []
    property bool around: true         // whether a page shows the light around devices, which costs the most
    visible: false
    Image { id: colors; source: "image://v4/colors/" + D.frameNumber; cache: false; smooth: false }
    Repeater {
        id: list
        model: D.shapes.length
        Item {
            required property int index
            property alias glow: glow
            property alias mask: mask
            property alias shade: shade
            property alias lights: lights
            property alias surface: surface
            Image { id: glow; source: root.around ? "image://v4/glow" + index + "/" + D.frameNumber : ""; cache: false }
            Image { id: mask; source: "image://v4/mask" + index + "/" + D.scene_version; mipmap: true; cache: false }
            Image { id: shade; source: "image://v4/shade" + index + "/" + D.scene_version; mipmap: true; cache: false }
            Image { id: lights; source: "image://v4/lights" + index + "/" + D.scene_version; smooth: false; cache: false }
            Image { id: surface; source: "image://v4/body" + index + "/" + D.scene_version; mipmap: true; cache: false }
        }
    }
}

import QtQuick
// The net over the desk with the light of its nodes, below the devices.
ShaderEffect {
    id: root
    required property var page
    readonly property var mesh: G.mesh
    property real edge: 14
    property vector2d nodes: Qt.vector2d(Math.max(1, mesh.xs.length), Math.max(1, mesh.ys.length))
    property vector2d size: Qt.vector2d(Math.max(1, width), Math.max(1, height))
    property real dots: Math.max(1.6, Math.min(7, mesh.apart * page.s * .2))
    property variant colors: Image { source: L.shown ? "image://v4/net/" + L.number : ""; cache: false; smooth: false }
    visible: L.shown && mesh.xs.length > 0
    x: page.px(mesh.xs[0]) - edge; y: page.py(mesh.ys[0]) - edge
    width: (mesh.xs[mesh.xs.length - 1] - mesh.xs[0]) * page.s + 2 * edge; height: (mesh.ys[mesh.ys.length - 1] - mesh.ys[0]) * page.s + 2 * edge
    blending: true
    fragmentShader: Qt.resolvedUrl("../shaders/net.frag.qsb")
}

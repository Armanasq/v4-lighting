import QtQuick
import QtQuick3D

// The trial of the room in 3D: a box room, 30 things, one texture that holds the light of all their faces.
Item {
    id: root
    width: 1440; height: 900
    property alias view: view
    property alias stats: view.renderStats
    property real yaw: 35
    property real tilt: -30
    property real away: 7500
    property vector3d middle: Qt.vector3d(0, 700, 0)
    property var things: []
    property int chosen: -1
    function spot(i) { return things[i].position }
    function pick(x, y) { const hit = view.pick(x, y); return hit.objectHit ? hit.objectHit.number : -1 }

    component Lit: CustomMaterial {
        property real number
        property color color: "white"
        property real film: glowing ? 1 : 0
        property TextureInput light: TextureInput { texture: Texture { textureData: lightData; minFilter: Texture.Linear; magFilter: Texture.Linear } }
        shadingMode: CustomMaterial.Unshaded
        vertexShader: "lit.vert"; fragmentShader: "lit.frag"
    }
    component Box: Model {
        property int number
        property vector3d size: Qt.vector3d(1, 1, 1)
        property color color: "white"
        source: "#Cube"
        pickable: true
        scale: size.times(.01)
        materials: Lit { number: parent.number; color: parent.color }
    }

    component Halo: Model {
        property color color: "white"
        source: "#Rectangle"
        materials: CustomMaterial {
            property real size: 400
            property color color: parent.color
            shadingMode: CustomMaterial.Unshaded; cullMode: CustomMaterial.NoCulling; depthDrawMode: Material.NeverDepthDraw
            sourceBlend: CustomMaterial.One; destinationBlend: CustomMaterial.One
            vertexShader: "halo.vert"; fragmentShader: "halo.frag"
        }
    }

    View3D {
        id: view
        anchors.fill: parent
        camera: camera
        environment: SceneEnvironment {  // tone mapping and glow of our own: Qt's cost twice the time of the picture
            backgroundMode: SceneEnvironment.Color; clearColor: "#08080a"
            antialiasingMode: SceneEnvironment.MSAA; antialiasingQuality: SceneEnvironment.High
            tonemapMode: SceneEnvironment.TonemapModeNone
        }
        Node {
            position: root.middle; eulerRotation: Qt.vector3d(root.tilt, root.yaw, 0)
            PerspectiveCamera { id: camera; z: root.away; fieldOfView: 40; clipNear: 50; clipFar: 40000 }
        }
        Box { number: 30; size: Qt.vector3d(4000, 40, 3500); y: -20 }
        Box { number: 31; size: Qt.vector3d(4000, 2500, 40); position: Qt.vector3d(0, 1250, -1770) }
        Box { number: 32; size: Qt.vector3d(40, 2500, 3500); position: Qt.vector3d(-2020, 1250, 0) }
        Repeater3D {
            model: 30
            Box {
                required property int index
                number: index
                size: Qt.vector3d(250 + index % 3 * 50, 200 + index % 5 * 100, 250)
                position: Qt.vector3d(-1500 + index % 6 * 600, size.y / 2, -1200 + Math.floor(index / 6) * 600)
                color: Qt.hsla(index / 30, .3, .7, 1)
                Component.onCompleted: { const all = root.things.slice(); all[index] = this; root.things = all }
            }
        }
        Repeater3D {
            model: glowing ? 30 : 0
            Halo { required property int index; color: Qt.hsla(index / 30, 1, .5, 1); position: Qt.vector3d(-1500 + index % 6 * 600, 700, -1200 + Math.floor(index / 6) * 600) }
        }
    }
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        property point last
        property vector3d grip
        property vector3d from
        // Where the line through the pointer meets the plane at this height
        function meet(x, y, height) {
            const a = view.mapTo3DScene(Qt.vector3d(x, y, 0)), b = view.mapTo3DScene(Qt.vector3d(x, y, 1000))
            return a.plus(b.minus(a).times((height - a.y) / (b.y - a.y)))
        }
        onPressed: mouse => {
            last = Qt.point(mouse.x, mouse.y)
            const hit = view.pick(mouse.x, mouse.y)
            root.chosen = mouse.button === Qt.LeftButton && hit.objectHit && hit.objectHit.number < 30 ? hit.objectHit.number : -1
            if (root.chosen >= 0) { grip = hit.scenePosition; from = root.things[root.chosen].position }
        }
        onPositionChanged: mouse => {
            const dx = mouse.x - last.x, dy = mouse.y - last.y
            last = Qt.point(mouse.x, mouse.y)
            if (root.chosen >= 0) {
                const move = meet(mouse.x, mouse.y, grip.y).minus(grip)
                root.things[root.chosen].position = Qt.vector3d(Math.round((from.x + move.x) / 50) * 50, from.y, Math.round((from.z + move.z) / 50) * 50)
            } else if (mouse.buttons & (Qt.MiddleButton | Qt.RightButton))
                root.middle = root.middle.plus(camera.right.times(-dx * root.away / height * .73)).plus(camera.up.times(dy * root.away / height * .73))
            else { root.yaw -= dx * .3; root.tilt = Math.max(-89, Math.min(-3, root.tilt - dy * .3)) }
        }
        onWheel: wheel => root.away = Math.max(800, Math.min(20000, root.away * Math.pow(.999, wheel.angleDelta.y)))
    }
}

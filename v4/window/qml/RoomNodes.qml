import QtQuick
import QtQuick3D
// "Points and waves" inside the picture of the room: a node for every light, and what the room is drawn with meanwhile. And "Simulate":
// the nodes of the mesh and the lines between them in the light they have now.
Node {
    id: root
    property vector2d screen: Qt.vector2d(1, 1)   // pixels of the picture
    property alias walls: walls
    property alias things: things
    component Skin: CustomMaterial {
        property TextureInput glowing: TextureInput { texture: Texture { textureData: R.glowing; minFilter: Texture.Nearest; magFilter: Texture.Nearest; mipFilter: Texture.None } }
        property vector3d mesh: Qt.vector3d(100, 100, 100)   // mm between the lines, in the scene
        property vector3d origin: Qt.vector3d(0, 0, 0)       // and where one is
        property real rim: 1                       // how much of the edges is seen, and of the lines
        property real faint: .5
        property vector3d ground: Qt.vector3d(.105, .115, .14)
        property vector4d wave0: N.waves[0]        // where each began, in the scene, and how far it is
        property vector4d wave1: N.waves[1]
        property vector4d wave2: N.waves[2]
        property vector4d wave3: N.waves[3]
        shadingMode: CustomMaterial.Unshaded
        vertexShader: "../shaders/room.vert"; fragmentShader: "../shaders/room_skin.frag"
    }
    readonly property bool net: V.tab === "mesh" || V.tab === "regions"
    readonly property var apart: net ? V.mesh.steps : [500, 500, 500]
    Skin { id: walls; mesh: Qt.vector3d(root.apart[0], root.apart[2], root.apart[1]); origin: root.net ? Qt.vector3d(V.mesh.xs[0], 0, V.mesh.ys[0]) : Qt.vector3d(0, 0, 0); rim: 0; faint: .3; ground: Qt.vector3d(.045, .05, .062) }
    Skin { id: things }
    Repeater3D {   // the front in the air
        model: 4
        Model {
            required property int index
            readonly property vector4d wave: N.waves[index]
            source: "#Sphere"; visible: N.on && wave.w > 0; position: Qt.vector3d(wave.x, wave.y, wave.z); scale: Qt.vector3d(1, 1, 1).times(Math.max(.01, wave.w / 50))
            materials: CustomMaterial {
                shadingMode: CustomMaterial.Unshaded; cullMode: Material.NoCulling
                sourceBlend: CustomMaterial.SrcAlpha; destinationBlend: CustomMaterial.One
                vertexShader: "../shaders/room.vert"; fragmentShader: "../shaders/wave.frag"
            }
        }
    }
    component Dots: Model {
        id: dots
        property var light: R.glowing
        materials: CustomMaterial {
            property TextureInput glowing: TextureInput { texture: Texture { textureData: dots.light; minFilter: Texture.Nearest; magFilter: Texture.Nearest; mipFilter: Texture.None } }
            property vector2d screen: root.screen
            shadingMode: CustomMaterial.Unshaded; cullMode: Material.NoCulling
            sourceBlend: CustomMaterial.SrcAlpha; destinationBlend: CustomMaterial.OneMinusSrcAlpha
            vertexShader: "../shaders/nodes.vert"; fragmentShader: "../shaders/nodes.frag"
        }
    }
    Dots { visible: N.on; geometry: N.dots }
    readonly property bool live: L.shown && L.place === "room"
    Model {   // the net between its nodes, with their light
        visible: root.live; depthBias: -10000; geometry: V.wires
        materials: CustomMaterial {
            property TextureInput glowing: TextureInput { texture: Texture { textureData: L.colors; minFilter: Texture.Nearest; magFilter: Texture.Nearest; mipFilter: Texture.None } }
            shadingMode: CustomMaterial.Unshaded; cullMode: Material.NoCulling
            sourceBlend: CustomMaterial.SrcAlpha; destinationBlend: CustomMaterial.OneMinusSrcAlpha
            vertexShader: "../shaders/wires.vert"; fragmentShader: "../shaders/wires.frag"
        }
    }
    Model {   // the edges of the room and of what stands in it, or nobody could tell where a node is
        visible: root.live; geometry: V.edges
        materials: CustomMaterial {
            shadingMode: CustomMaterial.Unshaded; cullMode: Material.NoCulling
            sourceBlend: CustomMaterial.SrcAlpha; destinationBlend: CustomMaterial.OneMinusSrcAlpha
            vertexShader: "../shaders/wires.vert"; fragmentShader: "../shaders/edges.frag"
        }
    }
    Dots { visible: root.live || root.net && (V.mesh.shown || V.tab === "mesh"); depthBias: -20000; geometry: V.cloud; light: L.colors }
}

import QtQuick
// What is about neither one profile nor one device.
Item {
    id: root
    readonly property var all: O.all
    readonly property var apps: O.apps
    readonly property var names: D.profiles.map(p => p.name)
    Component.onCompleted: O.look()
    Row {
        x: 24; y: 74; spacing: 14; height: 40
        Btn { anchors.verticalCenter: parent.verticalCenter; sign: "chevron-left"; hint: "All gear"; onClicked: window.go("gear") }
        Txt { height: parent.height; text: "Settings"; size: 25; strong: true }
        Txt { height: parent.height; size: 14; color: D.messageIsTrouble ? T.warn : T.muted; text: D.message }
    }
    Scroll {
        x: 24; y: 128; width: root.width - 38; height: root.height - y - 24; contentHeight: Math.max(left.height, right.height)
        Column {
            id: left
            width: (root.width - 64) / 2; spacing: 16
            Item {
                width: parent.width; height: lights.height + 32
                Panel { anchors.fill: parent }
                Column {
                    id: lights
                    x: 18; y: 14; width: parent.width - 36; spacing: 10
                    Txt { text: "Lights"; size: 19; strong: true; height: 26 }
                    Column {
                        visible: root.all.windows && root.all.razer
                        width: parent.width; spacing: 8
                        Txt { width: parent.width; text: "Razer lighting control"; size: 15; strong: true }
                        Segment {
                            size: 14; value: root.all.chroma ? (root.all.chromaProblem ? "" : "v4") : "razer"
                            options: [{name: "v4", label: "V4 Lighting"}, {name: "razer", label: "Synapse / Chroma Studio"}]
                            onPicked: n => O.setChromaControl(n === "v4")
                        }
                        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted
                            text: "Synapse / Chroma Studio releases the Razer keyboard and mousepad so they use the effects set in the Razer apps." }
                        Txt { visible: root.all.chroma && !!root.all.chromaProblem
                            width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.all.chromaProblem }
                        Item {
                            visible: root.all.chroma && root.all.goliathus; width: parent.width; height: 32
                            Txt { height: parent.height; size: 15; text: "Light the Goliathus through Chroma Link" }
                            Toggle { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; checked: root.all.chromaLink
                                say: "Light the Goliathus through Chroma Link"; onToggled: O.setChromaLink(checked) }
                        }
                        Txt { visible: root.all.chroma && root.all.goliathus; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted
                            text: "Other Chroma Link devices show its color too." }
                    }
                    Column {
                        visible: root.all.windows && root.all.titan
                        width: parent.width; spacing: 8
                        Item {
                            width: parent.width; height: 34
                            Txt { width: parent.width - 64; height: parent.height; text: "Use SteelSeries GG for the laptop during Aurora"; size: 15; wrapMode: Text.WordWrap }
                            Toggle { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; checked: root.all.auroraGG
                                say: "Use SteelSeries GG for the laptop during Aurora"; onToggled: O.setAuroraGG(checked) }
                        }
                        Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted
                            text: "The laptop uses its active GG profiles, including native Aurora. V4 Lighting continues to run the other devices." }
                    }
                    Txt { width: parent.width; wrapMode: Text.WordWrap; size: 15; text: "Go off when nobody has used the computer for" }
                    Segment { size: 14; pad: 11; value: "" + root.all.idle; onPicked: n => O.setIdle(Number(n)); options: [{name: "0", label: "Never"}, {name: "5", label: "5 min"}, {name: "15", label: "15 min"}, {name: "30", label: "30 min"}, {name: "60", label: "1 hour"}] }
                    Txt { visible: root.all.noIdle !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.all.noIdle }
                    Txt { width: parent.width; wrapMode: Text.WordWrap; size: 15; text: "Devices that run on a battery already after" }
                    Segment { size: 14; pad: 11; value: "" + root.all.rest; onPicked: n => O.setRest(Number(n)); options: [{name: "0", label: "Not sooner"}, {name: "5", label: "5 min"}, {name: "10", label: "10 min"}, {name: "30", label: "30 min"}] }
                    Txt { visible: root.all.hasBattery; width: parent.width; wrapMode: Text.WordWrap; size: 15; text: "Brightness while this computer runs on its battery" }
                    Segment { visible: root.all.hasBattery; size: 14; pad: 11; value: "" + root.all.battery; onPicked: n => O.setBattery(Number(n)); options: [{name: "100", label: "Full"}, {name: "75", label: "75 %"}, {name: "50", label: "50 %"}, {name: "25", label: "25 %"}, {name: "0", label: "Off"}] }
                    Txt { visible: root.all.hasBattery; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "Only what this computer feeds. Strips, monitors and lights on the network stay as they are" }
                    Item { width: 1; height: 4 }
                    Item { width: parent.width; height: 40
                        Txt { width: parent.width - 60; height: parent.height; wrapMode: Text.WordWrap; size: 15; text: "Another profile spreads over the desk from the keyboard" }
                        Toggle { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; checked: root.all.spread; say: "Another profile spreads over the desk"; onToggled: O.setSpread(checked) } }
                    Item { visible: root.all.spread; width: parent.width; height: 30
                        Txt { text: "Speed"; size: 14; color: T.muted; height: parent.height }
                        Fader { x: 64; width: parent.width - 150; from: .1; to: 10; stepSize: .1; value: root.all.speed; say: "Speed over the desk"; anchors.verticalCenter: parent.verticalCenter; onChanged: (v, drag) => O.setSpeed(v, drag) }
                        Txt { anchors.right: parent.right; height: parent.height; strong: true; size: 14; text: root.all.speed.toFixed(1) + " m/s" } }
                }
            }
            Item {
                width: parent.width; height: computer.height + 32
                Panel { anchors.fill: parent }
                Column {
                    id: computer
                    x: 18; y: 14; width: parent.width - 36; spacing: 10
                    Txt { text: "This computer"; size: 19; strong: true; height: 26 }
                    Item { width: parent.width; height: 32
                        Txt { height: parent.height; size: 15; text: "Light everything when I sign in" }
                        Toggle { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; checked: root.all.login; say: "Light everything when I sign in"; onToggled: O.setLogin(checked) } }
                    Item { visible: root.all.windows; width: parent.width; height: 32
                        Txt { height: parent.height; size: 15; text: "Keyboard shortcuts in every app" }
                        Toggle { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; checked: root.all.shortcuts; say: "Keyboard shortcuts in every app"; onToggled: O.setShortcuts(checked) } }
                    Txt { visible: root.all.windows && root.all.shortcuts; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted
                        text: "Ctrl+Alt+Shift with 1 to 8 chooses a profile and with 0 turns the lights off. Ctrl+Menu goes to the next one." }
                    Txt { visible: root.all.taken !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: "Another app holds the shortcut for: " + root.all.taken }
                    Txt { width: parent.width; wrapMode: Text.WrapAnywhere; size: 14; color: T.muted; text: "Profiles and settings are in " + root.all.folder }
                    Choice { visible: root.all.backups.length > 0; width: parent.width; say: "Bring back profiles from a backup"; value: "Bring back profiles from a backup"; options: root.all.backups; onPicked: n => O.restore(root.all.backups.indexOf(n)) }
                    Btn { sign: "power"; text: "Quit V4 Lighting"; onClicked: O.quit() }
                    Txt { width: parent.width; size: 13; color: T.muted; text: "V4 Lighting " + root.all.version }
                }
            }
        }
        Item {
            id: right
            x: left.width + 16; width: left.width; height: rules.height + 32
            Panel { anchors.fill: parent }
            Column {
                id: rules
                x: 18; y: 14; width: parent.width - 36; spacing: 10
                Txt { text: "A profile for an app"; size: 19; strong: true; height: 26 }
                Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "While the app is in front, its profile shows. After that the one you chose is back." }
                Repeater {
                    model: root.apps.rules.length
                    Item {
                        id: rule
                        required property int index
                        property var one: root.apps.rules[index] || one
                        width: rules.width; height: 40
                        Txt { height: 36; width: parent.width * .42 - 10; text: rule.one.app; size: 15; strong: true }
                        Choice { x: parent.width * .42; width: parent.width * .58 - 46; say: "Profile for " + rule.one.app; options: root.names; value: rule.one.gone ? rule.one.look + ", deleted" : rule.one.look || "Only for some devices"; onPicked: n => O.setRule(rule.one.app, n) }
                        Btn { anchors.right: parent.right; flat: true; sign: "trash-2"; hint: "No rule for " + rule.one.app; onClicked: O.removeRule(rule.one.app) }
                    }
                }
                Rectangle { width: parent.width; height: 1; color: "#2effffff" }
                Txt { visible: root.apps.trouble !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.apps.trouble; Accessible.role: Accessible.StaticText; Accessible.name: text }
                Row {
                    visible: root.apps.trouble === ""; spacing: 8
                    Choice { width: rules.width - 44; say: "Add an app that is open"; value: root.apps.open.length ? "Choose an app that is open" : "No other app has a window"; enabled: root.apps.open.length > 0; options: root.apps.open; onPicked: n => O.setRule(n, D.current) }
                    Btn { sign: "refresh-cw"; hint: "Look again which apps are open"; onClicked: O.look() }
                }
                Txt { visible: root.apps.trouble === ""; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "It starts with the profile that shows now, " + D.current + ". Change it in its row." }
            }
        }
    }
}

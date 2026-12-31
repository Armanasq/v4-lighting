import QtQuick
import QtQuick.Dialogs
import QtQuick.Controls.Basic as C
// What is about neither one profile nor one device, in sections: the list at the left, one section at a time beside it.
Item {
    id: root
    readonly property var all: O.all
    readonly property var apps: O.apps
    readonly property var names: { const all = D.profiles; return all.map(p => p.name) }
    readonly property string section: O.section
    readonly property var sections: [{name: "general", label: "General"}, {name: "lights", label: "Lights"}, {name: "apps", label: "Apps"},
        {name: "shortcuts", label: "Shortcuts"}, {name: "backup", label: "Backup"}, {name: "about", label: "About"}]
    onSectionChanged: scroll.contentY = 0
    Component.onCompleted: O.look()

    FileDialog {
        id: saving; title: "Export all profiles and settings"; fileMode: FileDialog.SaveFile; defaultSuffix: "json"; nameFilters: ["Settings (*.json)"]
        onAccepted: O.exportTo(selectedFile)
    }
    FileDialog {
        id: loading; title: "Import all profiles and settings"; nameFilters: ["Settings (*.json)", "All files (*)"]
        onAccepted: { const question = O.readFile(selectedFile); if (question) { replace.text = question; replace.open() } }
    }
    Confirm { id: replace; title: "Import these settings?"; action: "Replace"; onAgreed: O.takeFile() }
    Confirm { id: usual; title: "Restore the default settings?"; action: "Restore"
        text: "The settings go back to how they were at first. Profiles, desk, room, devices, app rules and starting at sign-in stay. A backup is made first, and Undo brings it back."
        onAgreed: O.restoreDefaults() }
    Confirm { id: older; property string when; title: "Restore this backup?"; action: "Restore"
        text: "All profiles and settings go back to " + when + ". A backup of what you have now is made first, and Undo brings it back."
        onAgreed: O.restore(root.all.backups.indexOf(when)) }   // looked up now: a new backup may have come meanwhile
    Reading { id: reading }

    Row {
        x: 24; y: 74; spacing: 14; height: 40
        Btn { anchors.verticalCenter: parent.verticalCenter; sign: "chevron-left"; hint: window.before[0] === "gear" && !window.before[1] ? "All gear" : "Back"; onClicked: window.back() }
        Txt { height: parent.height; text: "Settings"; size: 25; strong: true }
        Txt { height: parent.height; width: Math.min(implicitWidth, root.width - 260); size: 14; color: D.messageIsTrouble ? T.warn : T.muted; text: D.message
            Accessible.role: Accessible.StaticText; Accessible.name: text; Accessible.ignored: !text }
    }

    Column {
        id: side
        x: 24; y: 128; width: 170; spacing: 4
        Repeater {
            id: list
            model: root.sections
            C.AbstractButton {
                id: one
                required property var modelData
                required property int index
                readonly property bool on: root.section === modelData.name
                function go(by) { const next = list.itemAt(index + by); if (next) { next.forceActiveFocus(Qt.TabFocusReason); next.clicked() } }
                width: side.width; height: 38; focusPolicy: Qt.StrongFocus
                Accessible.role: Accessible.RadioButton; Accessible.name: modelData.label; Accessible.checked: on
                onClicked: O.openSection(modelData.name)
                Keys.onReturnPressed: clicked()
                Keys.onEnterPressed: clicked()
                Keys.onUpPressed: go(-1)
                Keys.onDownPressed: go(1)
                HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                background: Rectangle { radius: 8; color: one.on ? "#26ffdf9e" : over.hovered ? "#16ffffff" : "transparent"; border.width: one.visualFocus ? 2 : 0; border.color: T.lamp }
                contentItem: Txt { leftPadding: 14; text: one.modelData.label; strong: one.on; color: one.on ? T.lamp : T.text }
            }
        }
    }

    Scroll {
        id: scroll
        x: side.x + side.width + 14; y: 128; width: Math.min(root.width - x - 10, 774); height: root.height - y - 24
        contentHeight: page.implicitHeight + 16
        Column {
            id: page
            width: scroll.width - 14

            // General
            Column {
                visible: root.section === "general"
                width: parent.width; spacing: 16
                Group {
                    Setting {
                        label: "Light everything when I sign in"
                        Toggle { say: "Light everything when I sign in"; checked: root.all.login; onToggled: O.setLogin(checked) }
                    }
                    Setting {
                        label: "Show an icon in the notification area"
                        Toggle { say: "Show an icon in the notification area"; checked: root.all.tray; onToggled: O.setTray(checked) }
                    }
                    Setting {
                        label: "Lengths on the desk and in the room"
                        Segment { size: 14; value: root.all.unit; onPicked: n => K.setUnit(n); options: [{name: "cm", label: "cm"}, {name: "mm", label: "mm"}, {name: "in", label: "in"}] }
                    }
                    Setting {
                        label: "Close the window and the lights"
                        about: "Closing only the window leaves the lights on."
                        Btn { sign: "power"; text: "Quit V4 Lighting"; onClicked: O.quit() }
                    }
                }
            }

            // Lights
            Column {
                visible: root.section === "lights"
                width: parent.width; spacing: 16
                Group {
                    title: "When the lights go off"
                    Setting {
                        label: "When nobody has used the computer for"
                        about: root.all.noIdle; trouble: true
                        Segment { size: 14; pad: 11; value: "" + root.all.idle; onPicked: n => O.setIdle(Number(n)); options: [{name: "0", label: "Never"}, {name: "5", label: "5 min"}, {name: "15", label: "15 min"}, {name: "30", label: "30 min"}, {name: "60", label: "1 hour"}] }
                    }
                    Setting {
                        label: "Devices that run on a battery already after"
                        Segment { size: 14; pad: 11; value: "" + root.all.rest; onPicked: n => O.setRest(Number(n)); options: [{name: "0", label: "Not sooner"}, {name: "5", label: "5 min"}, {name: "10", label: "10 min"}, {name: "30", label: "30 min"}] }
                    }
                }
                Group {
                    title: "While this computer runs on its battery"
                    visible: root.all.hasBattery
                    Setting {
                        label: "Brightness"
                        about: "Strips, monitors and lights on the network stay as they are."
                        Segment { size: 14; pad: 11; value: "" + root.all.battery; onPicked: n => O.setBattery(Number(n)); options: [{name: "100", label: "Full"}, {name: "75", label: "75 %"}, {name: "50", label: "50 %"}, {name: "25", label: "25 %"}, {name: "0", label: "Off"}] }
                    }
                }
                Group {
                    title: "Changing the profile"
                    Setting {
                        label: "Another profile spreads over the desk from the keyboard"
                        Toggle { say: "Another profile spreads over the desk"; checked: root.all.spread; onToggled: O.setSpread(checked) }
                    }
                    Setting {
                        visible: root.all.spread
                        label: "Speed"
                        Row {
                            spacing: 10
                            Fader { width: 260; from: .1; to: 10; stepSize: .1; value: root.all.speed; say: "Speed over the desk"; onChanged: (v, drag) => O.setSpeed(v, drag) }
                            Txt { width: 60; height: 28; strong: true; size: 14; horizontalAlignment: Text.AlignRight; text: root.all.speed.toFixed(1) + " m/s" }
                        }
                    }
                }
                Group {
                    title: "Other lighting software"
                    visible: root.all.windows && (root.all.razer || root.all.titan)
                    Setting {
                        visible: root.all.razer
                        label: "Razer lighting control"
                        about: root.all.chroma && root.all.chromaProblem ? root.all.chromaProblem : "With Synapse, the Razer keyboard and mousepad use the effects set in the Razer apps."
                        trouble: root.all.chroma && !!root.all.chromaProblem
                        Segment {
                            size: 14; value: root.all.chroma ? (root.all.chromaProblem ? "" : "v4") : "razer"
                            options: [{name: "v4", label: "V4 Lighting"}, {name: "razer", label: "Synapse / Chroma Studio"}]
                            onPicked: n => O.setChromaControl(n === "v4")
                        }
                    }
                    Setting {
                        visible: root.all.razer && root.all.chroma && root.all.goliathus
                        label: "Light the Goliathus through Chroma Link"
                        about: "Other Chroma Link devices show its color too."
                        Toggle { say: "Light the Goliathus through Chroma Link"; checked: root.all.chromaLink; onToggled: O.setChromaLink(checked) }
                    }
                    Setting {
                        visible: root.all.titan
                        label: "Use SteelSeries GG for the laptop during Aurora"
                        about: "The laptop then shows its active GG profile. The other devices go on as usual."
                        Toggle { say: "Use SteelSeries GG for the laptop during Aurora"; checked: root.all.auroraGG; onToggled: O.setAuroraGG(checked) }
                    }
                }
            }

            // Apps
            Column {
                visible: root.section === "apps"
                width: parent.width; spacing: 16
                Group {
                    title: "A profile for an app"
                    Column {
                        id: rules
                        width: parent.width; spacing: 10; bottomPadding: 8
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
                        Rectangle { width: parent.width; height: 1; color: "#1affffff" }
                        Txt { visible: root.apps.trouble !== ""; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.apps.trouble; Accessible.role: Accessible.StaticText; Accessible.name: text }
                        Row {
                            visible: root.apps.trouble === ""; spacing: 8
                            Choice { width: rules.width - 44; say: "Add an app that is open"; value: root.apps.open.length ? "Choose an app that is open" : "No other app has a window"; enabled: root.apps.open.length > 0; options: root.apps.open; onPicked: n => O.setRule(n, D.current) }
                            Btn { sign: "refresh-cw"; hint: "Look again which apps are open"; onClicked: O.look() }
                        }
                        Txt { visible: root.apps.trouble === ""; width: parent.width; wrapMode: Text.WordWrap; size: 13; color: T.muted; text: "A new rule starts with the profile that shows now, " + D.current + "." }
                    }
                }
                Group {
                    title: "Other programs"
                    Setting {
                        label: "Let programs on this computer use the lights"
                        about: root.all.programsTrouble || "Those that you run yourself. They can set signals for effects to follow, color lights for some seconds and choose a profile. Nobody on the network can."
                        trouble: root.all.programsTrouble !== ""
                        Toggle { say: "Let programs on this computer use the lights"; checked: root.all.programs; onToggled: O.setPrograms(checked) }
                    }
                }
                Group {
                    title: "What the lights remember"
                    Setting {
                        label: "Let the lights remember your days"
                        about: "For the effects Dream and Someone Small. Once a minute they keep 13 colors of the screen, how many keys you pressed and whether music played, for 14 days, and what the small being lived through. No text, no picture and no name, and it never leaves this computer."
                        Toggle { say: "Let the lights remember your days"; checked: root.all.remember; onToggled: O.setRemember(checked) }
                    }
                    Btn { visible: root.all.kept; sign: "trash-2"; text: "Forget all of it"; hint: "Delete everything that the lights remember"; onClicked: O.forgetDays() }
                }
                Group {
                    title: "Games"
                    Setting {
                        label: "Effects can follow Counter-Strike 2 and Dota 2"
                        about: root.all.gamesTrouble || "Health, ammunition, the bomb, mana and more. The game sends them itself, through Valve’s Game State Integration, once a small file in its folder asks for it. Nothing is read from the game."
                        trouble: root.all.gamesTrouble !== ""
                        Toggle { say: "Effects can follow Counter-Strike 2 and Dota 2"; checked: root.all.games; onToggled: O.setGames(checked) }
                    }
                    Repeater {
                        model: O.gameFiles
                        Column {
                            id: game
                            required property var modelData
                            property bool open: modelData.path === ""
                            width: parent.width; spacing: 6; bottomPadding: 8
                            Rectangle { width: parent.width; height: 1; color: "#1affffff" }
                            Txt { width: parent.width; text: game.modelData.name; size: 15; strong: true; topPadding: 6 }
                            Txt { width: parent.width; wrapMode: Text.WrapAnywhere; size: 13; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text
                                text: game.modelData.path === "" ? "Not found. Save the text below in the game’s folder as " + game.modelData.below
                                    : (game.modelData.file === "written" ? "The file is there: " : game.modelData.file === "old" ? "The file there is out of date: "
                                    : game.modelData.file === "foreign" ? "Another file has this name and stays as it is: " : "The file would be: ") + game.modelData.path }
                            Row {
                                spacing: 8
                                Btn { visible: game.modelData.path !== "" && (game.modelData.file === "none" || game.modelData.file === "old"); text: "Write the file"; hint: "Write the file for " + game.modelData.name; onClicked: O.writeGameFile(game.modelData.key) }
                                Btn { visible: game.modelData.file === "written" || game.modelData.file === "old"; text: "Remove the file"; hint: "Remove the file for " + game.modelData.name; onClicked: O.removeGameFile(game.modelData.key) }
                                Btn { flat: true; text: game.open ? "Hide the text" : "Show the text"; hint: "The text of the file for " + game.modelData.name; onClicked: game.open = !game.open }
                                Btn { visible: game.open; flat: true; text: "Copy"; hint: "Copy the text for " + game.modelData.name; onClicked: O.copyGameText(game.modelData.key) }
                            }
                            Txt { visible: game.open; width: parent.width; wrapMode: Text.WrapAnywhere; size: 13; text: game.modelData.text; Accessible.role: Accessible.StaticText; Accessible.name: text }
                        }
                    }
                    Btn { visible: root.all.games; flat: true; sign: "refresh-cw"; text: "Look again"; hint: "Look for the games again"; onClicked: O.lookForGames() }
                }
            }

            // Shortcuts
            Column {
                visible: root.section === "shortcuts"
                width: parent.width; spacing: 16
                Group {
                    visible: root.all.windows
                    Setting {
                        label: "Keyboard shortcuts in every app"
                        about: root.all.taken !== "" ? "Another app holds the shortcut for: " + root.all.taken : ""
                        trouble: true
                        Toggle { say: "Keyboard shortcuts in every app"; checked: root.all.shortcuts; onToggled: O.setShortcuts(checked) }
                    }
                }
                Group {
                    title: "In every app"
                    Txt { visible: !root.all.windows; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; bottomPadding: 8
                        text: "On GNOME, “python3 v4lighting.py --install” adds these. On another desktop, give “v4lighting.py --select NAME” a shortcut of its own." }
                    Repeater {
                        model: O.shortcuts
                        Keyed { required property var modelData; what: modelData[0]; keys: modelData[1]; opacity: root.all.windows && !root.all.shortcuts ? .45 : 1 }
                    }
                }
                Group {
                    title: "In this window"
                    Repeater {
                        model: O.ownKeys
                        Keyed { required property var modelData; what: modelData[0]; keys: modelData[1] }
                    }
                }
            }

            // Backup
            Column {
                visible: root.section === "backup"
                width: parent.width; spacing: 16
                Group {
                    Setting {
                        label: "All profiles and settings in one file"
                        about: "Keys of network lights are not in it."
                        Row {
                            spacing: 8
                            Btn { sign: "save"; text: "Export"; hint: "Save them to a file"; onClicked: { saving.selectedFile = saving.currentFolder + "/" + O.exportName; saving.open() } }
                            Btn { sign: "arrow-down"; text: "Import"; hint: "Replace them with those of a file"; onClicked: loading.open() }
                        }
                    }
                    Setting {
                        visible: root.all.backups.length > 0
                        label: "Backups made by the app"
                        Choice { width: 260; say: "Bring back profiles from a backup"; value: "Restore a backup"; options: root.all.backups
                            onPicked: n => { older.when = n; older.open() } }
                    }
                    Setting {
                        label: "Default settings"
                        about: "Profiles, desk, room and app rules stay."
                        Btn { sign: "rotate-ccw"; text: "Restore defaults"; onClicked: usual.open() }
                    }
                }
                Group {
                    Setting {
                        label: "Data folder"
                        Btn { text: "Open folder"; onClicked: O.openFolder() }
                    }
                    Txt { width: parent.width; wrapMode: Text.WrapAnywhere; size: 14; color: T.muted; bottomPadding: 10; text: root.all.folder }
                }
            }

            // About
            Column {
                visible: root.section === "about"
                width: parent.width; spacing: 16
                Group {
                    Item {
                        width: parent.width; height: 76
                        Image { id: mark; anchors.verticalCenter: parent.verticalCenter; width: 48; height: 48; sourceSize: Qt.size(96, 96); source: Qt.resolvedUrl("../../assets/icon.png") }
                        Column {
                            x: mark.width + 16; anchors.verticalCenter: parent.verticalCenter
                            Txt { text: "V4 Lighting"; size: 22; strong: true }
                            Txt { text: "Version " + root.all.version; size: 14; color: T.muted; Accessible.role: Accessible.StaticText; Accessible.name: text }
                        }
                    }
                    Setting {
                        label: "License"
                        about: "GPL-3.0-or-later"
                        Row {
                            spacing: 8
                            Btn { text: "Read the license"; onClicked: reading.show("License", O.document("license")) }
                            Btn { text: "Third-party notices"; onClicked: reading.show("Third-party notices", O.document("notices")) }
                        }
                    }
                }
                Group {
                    title: "Use at your own risk"
                    Txt {
                        width: parent.width; topPadding: 6; bottomPadding: 10; wrapMode: Text.WordWrap; size: 14; color: T.muted
                        text: "This app sends messages to your devices that their makers have not checked. A wrong one can damage a device, and a maker may refuse warranty for it. It comes without any warranty and has no connection to the makers. If flashing light is a danger to you or somebody near you, use a still color."
                        Accessible.role: Accessible.StaticText; Accessible.name: text
                    }
                }
                Group {
                    title: "Help"
                    Setting {
                        label: "Problem report"
                        about: "Version, system, USB lights and the log, without serial numbers or addresses."
                        Btn { sign: "copy"; text: "Copy report"; onClicked: O.copyReport() }
                    }
                    Flow {
                        width: parent.width; spacing: 8; topPadding: 10; bottomPadding: 10
                        Repeater {
                            model: [["problem", "Report a problem"], ["device", "Report a device"], ["documentation", "Documentation"], ["releases", "Releases"], ["project", "Project page"]]
                            Btn { required property var modelData; text: modelData[1]; hint: "Opens in the browser"; onClicked: O.visit(modelData[0]) }
                        }
                    }
                }
            }
        }
    }
}

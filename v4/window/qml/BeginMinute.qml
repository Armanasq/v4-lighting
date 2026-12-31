import QtQuick
// Opens the page of "The Color Nobody Sent", from its settings and from Profiles.
Btn {
    height: 34; size: 14; primary: true; text: "Begin the minute"; hint: "Opens a dark page on your largest screen"; onClicked: minute.active = true
    Loader { id: minute; active: false; sourceComponent: Minute { onDone: minute.active = false } }
}

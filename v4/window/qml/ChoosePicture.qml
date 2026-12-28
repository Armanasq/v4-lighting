import QtCore
import QtQuick.Dialogs
FileDialog {
    signal chosen(url file)
    title: "Choose a picture"; nameFilters: ["Pictures (*.png *.jpg *.jpeg *.gif *.svg)"]
    currentFolder: StandardPaths.writableLocation(StandardPaths.PicturesLocation)
    onAccepted: chosen(selectedFile)
}

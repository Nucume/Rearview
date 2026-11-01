// SPDX-License-Identifier: GPL-3.0-or-later
// The desktop's share menu (KDE Connect, Bluetooth, email, Nextcloud...).
// It needs KDE's Purpose framework, so ClipsPage loads this file with a Loader
// and hides its Share button when the import fails.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.purpose as Purpose

Dialog {
    id: dialog
    property string fileUrl: ""

    function openFor(url) {
        fileUrl = url
        view.reset()
        open()
    }

    title: qsTr("Share")
    modal: true
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(parent.width - 48, 460)
    height: Math.min(parent.height - 48, 480)
    standardButtons: Dialog.Close

    Purpose.AlternativesView {
        id: view
        anchors.fill: parent
        clip: true
        pluginType: "Export"
        inputData: {
            "urls": [dialog.fileUrl],
            "mimeType": "video/mp4"
        }
        onFinished: function (output, error, message) {
            if (error !== 0 && message.length > 0)
                backend.showMessage("error", message)
            else if (error === 0 && output && output.url)
                backend.showMessage("positive", qsTr("Shared: %1").arg(output.url))
            else if (error === 0)
                backend.showMessage("positive", qsTr("Shared."))
            dialog.close()
        }
    }
}

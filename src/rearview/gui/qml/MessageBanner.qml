// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Pane {
    id: root
    property string kind: "info"
    property string message: ""
    property string actionText: ""
    signal actionTriggered()

    function show(newKind, newMessage, newActionText) {
        kind = newKind
        message = newMessage
        actionText = newActionText || ""
        hideTimer.restart()
    }

    visible: message.length > 0
    padding: 8

    readonly property color accent: kind === "error" ? "#da4453"
                                  : kind === "positive" ? "#27ae60" : "#3daee9"

    background: Rectangle {
        color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.16)
        border.color: root.accent
    }

    Timer {
        id: hideTimer
        interval: root.kind === "error" ? 12000 : root.actionText.length > 0 ? 10000 : 6000
        onTriggered: root.message = ""
    }

    RowLayout {
        anchors.fill: parent
        spacing: 8

        Label {
            Layout.fillWidth: true
            text: root.message
            wrapMode: Text.Wrap
        }
        Button {
            visible: root.actionText.length > 0
            text: root.actionText
            onClicked: {
                root.message = ""
                root.actionTriggered()
            }
        }
        ToolButton {
            icon.name: "window-close"
            text: qsTr("Dismiss")
            display: AbstractButton.IconOnly
            onClicked: root.message = ""
        }
    }
}

// SPDX-License-Identifier: GPL-3.0-or-later
// Centred empty-state message: a large faded icon, a line, an explanation.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    property string iconName: ""
    property string text: ""
    property string explanation: ""

    spacing: 6

    // A disabled flat button is the plain-Controls way to draw a themed,
    // greyed icon at any size.
    ToolButton {
        Layout.alignment: Qt.AlignHCenter
        Layout.bottomMargin: 6
        visible: root.iconName.length > 0
        enabled: false
        flat: true
        focusPolicy: Qt.NoFocus
        display: AbstractButton.IconOnly
        icon.name: root.iconName
        icon.width: 64
        icon.height: 64
    }
    Label {
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        text: root.text
        font.pointSize: Math.round(Qt.application.font.pointSize * 1.2)
        opacity: 0.8
    }
    Label {
        Layout.fillWidth: true
        visible: root.explanation.length > 0
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        text: root.explanation
        opacity: 0.6
    }
}

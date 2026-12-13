// SPDX-License-Identifier: GPL-3.0-or-later
// A bold section title with an optional note on the right, used instead of
// GroupBox frames, which some styles barely draw.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RowLayout {
    id: root
    property alias text: title.text
    property alias note: noteLabel.text
    default property alias actions: actionRow.data

    spacing: 12

    Label {
        id: title
        font.weight: Font.DemiBold
        font.pointSize: Math.round(Qt.application.font.pointSize * 1.1)
    }
    Label {
        id: noteLabel
        Layout.fillWidth: true
        elide: Text.ElideRight
        opacity: 0.65
    }
    RowLayout {
        id: actionRow
        spacing: 4
    }
}

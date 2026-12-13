// SPDX-License-Identifier: GPL-3.0-or-later
// The toolbar at the top of every page: a title and, on the right, its actions.
// Fixed paddings so it looks the same in Breeze and in Qt's own styles.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ToolBar {
    id: root
    property alias title: titleLabel.text
    default property alias actions: actionRow.data

    leftPadding: 20
    rightPadding: 12
    topPadding: 8
    bottomPadding: 8
    // Qt's own styles draw a much lower toolbar than Breeze.
    implicitHeight: Math.max(52, implicitContentHeight + topPadding + bottomPadding)

    RowLayout {
        anchors.fill: parent
        spacing: 12

        Label {
            id: titleLabel
            Layout.fillWidth: true
            elide: Text.ElideRight
            font.pointSize: Math.round(Qt.application.font.pointSize * 1.4)
            font.weight: Font.DemiBold
        }
        RowLayout {
            id: actionRow
            spacing: 8
        }
    }
}

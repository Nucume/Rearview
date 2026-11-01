// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtMultimedia

Page {
    id: page

    readonly property var clip: list.currentIndex >= 0 && list.currentIndex < backend.clips.length
                                ? backend.clips[list.currentIndex] : null

    function selectPath(path) {
        for (let i = 0; i < backend.clips.length; ++i) {
            if (backend.clips[i].path === path) {
                list.currentIndex = i
                return
            }
        }
    }

    function formatTime(ms) {
        const s = Math.floor(ms / 1000)
        return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0")
    }

    header: ToolBar {
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 8

            Label {
                text: qsTr("Clips")
                font.pixelSize: 20
                font.weight: Font.DemiBold
                Layout.fillWidth: true
            }
            Button {
                text: qsTr("Open folder")
                icon.name: "folder-open"
                onClicked: backend.openFolder()
            }
        }
    }

    SplitView {
        anchors.fill: parent

        ListView {
            id: list
            SplitView.preferredWidth: 280
            SplitView.minimumWidth: 200
            clip: true
            currentIndex: -1
            model: backend.clips
            ScrollBar.vertical: ScrollBar {}

            delegate: ItemDelegate {
                required property var modelData
                required property int index
                width: ListView.view.width
                highlighted: ListView.isCurrentItem
                onClicked: list.currentIndex = index

                contentItem: ColumnLayout {
                    spacing: 2
                    Label {
                        visible: index === 0 || backend.clips[index - 1].group !== modelData.group
                        text: modelData.group
                        font.weight: Font.DemiBold
                        opacity: 0.7
                        bottomPadding: 4
                    }
                    Label {
                        Layout.fillWidth: true
                        text: modelData.name
                        elide: Text.ElideMiddle
                    }
                    Label {
                        text: modelData.when + " · " + modelData.sizeMb + " MB"
                        opacity: 0.7
                    }
                }
            }

            Label {
                anchors.centerIn: parent
                width: parent.width - 32
                visible: list.count === 0
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                opacity: 0.7
                text: qsTr("No clips yet.\nPress a save shortcut while you play.")
            }
        }

        ScrollView {
            id: detailScroll
            SplitView.fillWidth: true
            contentWidth: availableWidth

            ColumnLayout {
                width: detailScroll.availableWidth
                spacing: 12

                Label {
                    visible: page.clip === null
                    Layout.margins: 24
                    text: qsTr("Select a clip to preview and share it.")
                    opacity: 0.7
                }

                ColumnLayout {
                    visible: page.clip !== null
                    Layout.fillWidth: true
                    Layout.margins: 16
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        Label {
                            Layout.fillWidth: true
                            text: page.clip ? page.clip.name : ""
                            font.pixelSize: 17
                            font.weight: Font.DemiBold
                            elide: Text.ElideMiddle
                        }
                        ToolButton {
                            icon.name: "document-open-folder"
                            text: qsTr("Show in folder")
                            display: AbstractButton.IconOnly
                            ToolTip.visible: hovered
                            ToolTip.text: text
                            onClicked: backend.showInFolder(page.clip.path)
                        }
                        ToolButton {
                            icon.name: "edit-delete"
                            text: qsTr("Move to trash")
                            display: AbstractButton.IconOnly
                            ToolTip.visible: hovered
                            ToolTip.text: text
                            onClicked: {
                                player.stop()
                                backend.trashClip(page.clip.path)
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.min(width * 9 / 16, 360)
                        color: "black"
                        radius: 4

                        MediaPlayer {
                            id: player
                            source: page.clip ? page.clip.url : ""
                            videoOutput: video
                            audioOutput: AudioOutput {}
                        }
                        VideoOutput {
                            id: video
                            anchors.fill: parent
                        }
                        MouseArea {
                            anchors.fill: parent
                            onClicked: player.playing ? player.pause() : player.play()
                        }
                        RoundButton {
                            anchors.centerIn: parent
                            visible: !player.playing
                            icon.name: "media-playback-start"
                            text: qsTr("Play")
                            display: AbstractButton.IconOnly
                            onClicked: player.play()
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        ToolButton {
                            icon.name: player.playing ? "media-playback-pause" : "media-playback-start"
                            text: player.playing ? qsTr("Pause") : qsTr("Play")
                            display: AbstractButton.IconOnly
                            onClicked: player.playing ? player.pause() : player.play()
                        }
                        Slider {
                            Layout.fillWidth: true
                            from: 0
                            to: Math.max(1, player.duration)
                            value: player.position
                            onMoved: player.position = value
                        }
                        Label {
                            text: page.formatTime(player.position) + " / " + page.formatTime(player.duration)
                            font.family: "monospace"
                        }
                    }

                    GroupBox {
                        title: qsTr("Share to Discord")
                        Layout.fillWidth: true

                        ColumnLayout {
                            anchors.fill: parent
                            spacing: 10

                            GridLayout {
                                columns: 2
                                columnSpacing: 12
                                rowSpacing: 8

                                Label { text: qsTr("Open in:"); Layout.alignment: Qt.AlignRight }
                                ComboBox {
                                    id: channelBox
                                    Layout.preferredWidth: 240
                                    model: [qsTr("Discord app")].concat(backend.channels.map(c => c.name))
                                }

                                Label { text: qsTr("Size:"); Layout.alignment: Qt.AlignRight }
                                RowLayout {
                                    ButtonGroup { id: sizeGroup }
                                    Repeater {
                                        model: [
                                            { label: qsTr("Original"), mb: 0 },
                                            { label: qsTr("50 MB"), mb: 50 },
                                            { label: qsTr("20 MB"), mb: 20 }
                                        ]
                                        delegate: RadioButton {
                                            required property var modelData
                                            readonly property int mb: modelData.mb
                                            text: modelData.label
                                            ButtonGroup.group: sizeGroup
                                            checked: modelData.mb === backend.config.share.default_target_mb
                                        }
                                    }
                                }
                            }

                            Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                opacity: 0.7
                                text: qsTr("Nothing is sent. Paste into the chat and press Enter yourself. "
                                           + "Free accounts can upload 20 MB, Nitro Basic 50 MB.")
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                BusyIndicator {
                                    running: backend.busy
                                    visible: backend.busy
                                    implicitWidth: 28
                                    implicitHeight: 28
                                }
                                Label {
                                    text: backend.busyText
                                    visible: backend.busy
                                }
                                Item { Layout.fillWidth: true }
                                Button {
                                    text: qsTr("Copy file")
                                    icon.name: "edit-copy"
                                    enabled: !backend.busy
                                    onClicked: backend.copyFile(page.clip.path,
                                                                sizeGroup.checkedButton ? sizeGroup.checkedButton.mb : 0)
                                }
                                Button {
                                    text: qsTr("Copy and open Discord")
                                    icon.name: "document-send"
                                    highlighted: true
                                    enabled: !backend.busy
                                    onClicked: backend.copyAndOpenDiscord(
                                        page.clip.path,
                                        sizeGroup.checkedButton ? sizeGroup.checkedButton.mb : 0,
                                        channelBox.currentIndex > 0 ? backend.channels[channelBox.currentIndex - 1].link : "")
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
